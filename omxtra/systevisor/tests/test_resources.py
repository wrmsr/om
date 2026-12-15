# ruff: noqa: PT009 UP006 UP007 UP045
import dataclasses as dc
import os
import socket
import sys
import tempfile
import typing as ta
import unittest

from omcore.io.fdio.manager import FdioManager
from omcore.io.fdio.pollers import SelectFdioPoller

from ..configs.models import CgroupConfig
from ..configs.models import CgroupManagerConfig
from ..configs.models import Config
from ..configs.models import ExecConfig
from ..configs.models import ManagerConfig
from ..configs.models import NamespaceConfig
from ..configs.models import ObservationConfig
from ..configs.models import SignalScope
from ..configs.models import StopConfig
from ..configs.models import UnitConfig
from ..configs.models import UnitResourcesConfig
from ..configs.snapshots import ConfigSnapshot
from ..configs.snapshots import build_config_snapshot
from ..configs.validation import validate_config
from ..core.changes import classify_unit_change
from ..core.states import UnitChangeKind
from ..resources.cgroups import CgroupConfig as CgroupConfigForType
from ..resources.cgroups import CgroupCounters
from ..resources.cgroups import CgroupError
from ..resources.cgroups import CgroupFs
from ..resources.cgroups import CgroupManager
from ..resources.cgroups import CgroupPreparedRun
from ..resources.cgroups import CgroupRunStatus
from ..resources.cgroups import CgroupSweep
from ..resources.cgroups import SystemCgroupFs
from ..resources.namespaces import NamespaceBackend
from ..resources.namespaces import NamespaceChildModifier
from ..resources.runtime import ResourceEvent
from ..resources.runtime import ResourceEventKind
from ..resources.runtime import ResourceObserver
from ..resources.sampling import ProcessResourceCounters
from ..resources.sampling import ProcessResourceSampler
from ..resources.sampling import ResourceSampleSource
from ..resources.sampling import SystemProcessResourceSampler
from ..resources.sampling import parse_linux_proc_stat
from ..resources.sockets import InheritedSocketChildModifier
from ..resources.sockets import InheritedSocketRegistry
from ..resources.sockets import SocketActivationError
from ..runtime.events import EventBus
from ..runtime.processes import ChildContext
from ..runtime.processes import OwnedProcessPurpose
from ..runtime.processes import OwnedProcessState
from ..runtime.processes import OwnedProcessStatus
from ..runtime.processes import ProcessManager
from ..runtime.processes import ResolvedIdentity
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from .fakes import FakeClock
from .utils import true_bin


class StubResourceConfigController:
    def __init__(self) -> None:
        self.participants: ta.List[ta.Any] = []

    def add_participant(self, participant: ta.Any) -> None:
        self.participants.append(participant)


class StubResourceProcessManager:
    def __init__(self, states: ta.Iterable[OwnedProcessState] = ()) -> None:
        self.states = tuple(states)

    def snapshot_states(self) -> ta.Sequence[OwnedProcessState]:
        return self.states


class StubProcessResourceSampler(ProcessResourceSampler):
    def __init__(self, responses: ta.Iterable[ta.Union[ProcessResourceCounters, Exception]]) -> None:
        self.responses = list(responses)

    def sample(self, process: OwnedProcessState) -> ProcessResourceCounters:
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class StubCgroupFs(CgroupFs):
    def __init__(self) -> None:
        self.validated_roots: ta.List[str] = []
        self.created: ta.List[ta.Tuple[str, str, CgroupConfigForType]] = []
        self.read_fds: ta.Dict[str, int] = {}
        self.retire_results: ta.List[ta.Tuple[bool, bool]] = []
        self.sweeps: ta.List[ta.Tuple[str, str]] = []
        self.sweep_result = CgroupSweep()

    def validate_root(self, root: str, configs: ta.Iterable[CgroupConfigForType]) -> None:
        self.validated_roots.append(root)

    def create_run(
            self,
            root: str,
            name: str,
            config: CgroupConfigForType,
    ) -> CgroupPreparedRun:
        read_fd, write_fd = os.pipe()
        path = f'{root}/{name}'
        self.created.append((root, name, config))
        self.read_fds[path] = read_fd
        return CgroupPreparedRun(path=path, procs_fd=write_fd)

    def finish_spawn(self, prepared: CgroupPreparedRun) -> None:
        try:
            os.close(prepared.procs_fd)
        except OSError:
            pass

    def abort_run(self, prepared: CgroupPreparedRun) -> bool:
        self.finish_spawn(prepared)
        return True

    def retire_run(self, path: str) -> ta.Tuple[bool, bool]:
        return self.retire_results.pop(0) if self.retire_results else (True, False)

    def sweep_stale(self, root: str, keep_prefix: str) -> CgroupSweep:
        self.sweeps.append((root, keep_prefix))
        return self.sweep_result

    def sample(self, path: str) -> CgroupCounters:
        return CgroupCounters(memory_current_bytes=123, populated=True)

    def close(self) -> None:
        for read_fd in self.read_fds.values():
            try:
                os.close(read_fd)
            except OSError:
                pass


class StubNamespaceBackend(NamespaceBackend):
    def __init__(self) -> None:
        self.calls: ta.List[ta.Tuple[int, bool, ta.Optional[str]]] = []

    def apply(self, flags: int, *, private_mounts: bool, hostname: ta.Optional[str]) -> None:
        self.calls.append((flags, private_mounts, hostname))


def _test_resource_snapshot(
        *,
        resources: UnitResourcesConfig = UnitResourcesConfig(),
        observation: ObservationConfig = ObservationConfig(interval_secs=1.),
        cgroup_root: ta.Optional[str] = None,
) -> ConfigSnapshot:
    return build_config_snapshot(Config(
        manager=ManagerConfig(
            observation=observation,
            cgroups=CgroupManagerConfig(root=cgroup_root),
        ),
        units={'service': UnitConfig(
            exec=ExecConfig(argv=(true_bin(),)),
            autostart=False,
            resources=resources,
        )},
    ), (), ())


def _test_owned_process(run_id: int = 1) -> OwnedProcessState:
    return OwnedProcessState(
        state_schema_version=3,
        run_id=RunId(run_id),
        instance_id=InstanceId('service:0'),
        pid=4321,
        pidfd=None,
        session_requested=False,
        session_id=None,
        birth_identity='99',
        status=OwnedProcessStatus.RUNNING,
        stdout_fd=None,
        stderr_fd=None,
        exec_error_fd=None,
        return_code=None,
        signal_lease_count=0,
        purpose=OwnedProcessPurpose.SERVICE,
        health_check_id=None,
        observe_resources=True,
    )


def _test_resource_counters(cpu: float, read_bytes: int) -> ProcessResourceCounters:
    return ProcessResourceCounters(
        source=ResourceSampleSource.LINUX_PROCFS,
        birth_identity='99',
        cpu_user_secs=cpu,
        cpu_system_secs=0.,
        memory_rss_bytes=100,
        read_bytes=read_bytes,
        write_bytes=read_bytes * 2,
    )


class TestResourceSampling(unittest.TestCase):
    def test_proc_stat_parser_handles_parentheses_and_field_offsets(self) -> None:
        fields = ['0'] * 50
        fields[0] = 'S'
        fields[7] = '12'
        fields[9] = '3'
        fields[11] = '100'
        fields[12] = '25'
        fields[17] = '4'
        fields[19] = '98765'
        fields[20] = '4096'
        fields[21] = '7'

        parsed = parse_linux_proc_stat(f'123 (a ) name) {" ".join(fields)}', 123)

        self.assertEqual(parsed.birth_identity, '98765')
        self.assertEqual(parsed.cpu_user_ticks, 100)
        self.assertEqual(parsed.cpu_system_ticks, 25)
        self.assertEqual(parsed.rss_pages, 7)
        self.assertEqual(parsed.thread_count, 4)
        self.assertEqual(parsed.minor_faults, 12)
        self.assertEqual(parsed.major_faults, 3)

    def test_observer_computes_rates_and_reports_failure_recovery_without_sleep(self) -> None:
        clock = FakeClock(monotonic=10., wall_time=1000.)
        process_manager = StubResourceProcessManager((_test_owned_process(),))
        sampler = StubProcessResourceSampler((
            _test_resource_counters(1., 100),
            _test_resource_counters(1.5, 300),
            RuntimeError('injected sample failure'),
            _test_resource_counters(2., 500),
        ))
        cgroup_fs = StubCgroupFs()
        cgroup_manager = CgroupManager(cgroup_fs)
        poller = SelectFdioPoller()
        fdio_manager = FdioManager(poller)
        event_bus = EventBus()
        observer = ResourceObserver(
            ta.cast(ProcessManager, process_manager),
            sampler,
            cgroup_manager,
            InheritedSocketRegistry(environment={}, consume_environment=False),
            clock,
            fdio_manager,
            event_bus,
        )
        self.addCleanup(observer.close)
        self.addCleanup(poller.close)
        self.addCleanup(cgroup_fs.close)
        observer.prepare(_test_resource_snapshot()).commit()

        observer.on_timeout()
        clock.advance(1.)
        observer.on_timeout()
        second = observer.states[RunId(1)]
        assert second.sample is not None
        self.assertEqual(second.sample.rates.cpu_percent, 50.)
        self.assertEqual(second.sample.rates.read_bytes_per_sec, 200.)
        self.assertEqual(second.sample.rates.write_bytes_per_sec, 400.)

        clock.advance(1.)
        observer.on_timeout()
        failed = observer.states[RunId(1)]
        self.assertEqual(failed.consecutive_failures, 1)
        self.assertIn('injected sample failure', failed.last_error or '')

        clock.advance(1.)
        observer.on_timeout()
        recovered = observer.states[RunId(1)]
        self.assertEqual(recovered.consecutive_failures, 0)
        resource_kinds = tuple(
            ta.cast(ResourceEvent, event.payload).kind
            for event in event_bus.journal()
            if event.topic == 'resource'
        )
        self.assertIn(ResourceEventKind.FAILED, resource_kinds)
        self.assertIn(ResourceEventKind.RECOVERED, resource_kinds)

        process_manager.states = ()
        clock.advance(1.)
        observer.on_timeout()
        self.assertFalse(observer.states[RunId(1)].active)
        self.assertEqual(observer.states[RunId(1)].ended_at, clock.monotonic())

    def test_unknown_inherited_socket_rejects_candidate_before_activation(self) -> None:
        snapshot = _test_resource_snapshot(
            resources=UnitResourcesConfig(inherited_sockets=('missing',)),
        )
        poller = SelectFdioPoller()
        fdio_manager = FdioManager(poller)
        observer = ResourceObserver(
            ta.cast(ProcessManager, StubResourceProcessManager()),
            StubProcessResourceSampler(()),
            CgroupManager(StubCgroupFs()),
            InheritedSocketRegistry(environment={}, consume_environment=False),
            FakeClock(),
            fdio_manager,
            EventBus(),
        )
        self.addCleanup(observer.close)
        self.addCleanup(poller.close)

        with self.assertRaises(SocketActivationError):
            observer.prepare(snapshot)


class TestIsolationCapabilities(unittest.TestCase):
    def test_cgroup_join_uses_prepared_fd_and_never_a_numeric_control_target(self) -> None:
        resources = UnitResourcesConfig(cgroup=CgroupConfig(
            enabled=True,
            cpu_weight=100,
            memory_max_bytes=1024,
            pids_max=8,
        ))
        snapshot = _test_resource_snapshot(resources=resources, cgroup_root='/delegated')
        fs = StubCgroupFs()
        self.addCleanup(fs.close)
        manager = CgroupManager(fs)
        wakes: ta.List[bool] = []
        manager.set_wake_callback(lambda: wakes.append(True))
        manager.prepare_config(snapshot)
        manager.commit_config()
        spec = snapshot.instances[InstanceId('service:0')]
        context = ChildContext(
            run_id=RunId(7),
            instance_id=spec.instance_id,
            spec=spec,
            identity=ResolvedIdentity(None, None, None, None, None),
            environment={},
        )

        manager.parent_prepare(context)
        [procs_fd] = manager.preserved_fds(context)
        path = next(iter(fs.read_fds))
        read_fd = fs.read_fds[path]
        self.assertGreaterEqual(procs_fd, 0)
        manager.before_identity(context)
        self.assertEqual(os.read(read_fd, 16), b'0\n')
        manager.parent_spawned(context, 7654)
        self.assertEqual(manager.states[RunId(7)].status, CgroupRunStatus.ACTIVE)
        self.assertEqual(manager.states[RunId(7)].pid, 7654)

        fs.retire_results.extend(((False, True), (True, False)))
        manager.parent_retired(context)
        self.assertEqual(
            manager.states[RunId(7)].status,
            CgroupRunStatus.RETIRED_POPULATED,
        )
        self.assertEqual(wakes, [True])
        manager.sweep()
        self.assertEqual(manager.states[RunId(7)].status, CgroupRunStatus.REMOVED)

    def _cgroup_context(self, snapshot: ta.Any, run_id: int) -> ChildContext:
        spec = snapshot.instances[InstanceId('service:0')]
        return ChildContext(
            run_id=RunId(run_id),
            instance_id=spec.instance_id,
            spec=spec,
            identity=ResolvedIdentity(None, None, None, None, None),
            environment={},
        )

    def test_run_cgroups_of_different_manager_incarnations_cannot_collide(self) -> None:
        resources = UnitResourcesConfig(cgroup=CgroupConfig(enabled=True))
        snapshot = _test_resource_snapshot(resources=resources, cgroup_root='/delegated')
        names: ta.List[str] = []
        for incarnation in ('1.1000', '1.2000'):
            fs = StubCgroupFs()
            self.addCleanup(fs.close)
            manager = CgroupManager(fs, incarnation=incarnation)
            manager.prepare_config(snapshot)
            manager.commit_config()
            # The first run of the first instance: the same run identity under every manager that ever starts here.
            manager.parent_prepare(self._cgroup_context(snapshot, 1))
            [(_, name, _)] = fs.created
            names.append(name)
            self.assertEqual(fs.sweeps, [('/delegated', f'sv-{incarnation}-')])

        self.assertEqual(len(set(names)), 2)
        self.assertTrue(names[0].startswith('sv-1.1000-1-'))

    def test_root_is_swept_once_and_only_after_validation(self) -> None:
        fs = StubCgroupFs()
        self.addCleanup(fs.close)
        fs.sweep_result = CgroupSweep(removed=('/delegated/sv-9.9-1-0123456789abcdef',))
        manager = CgroupManager(fs, incarnation='1.1000')

        # A root with nothing configured to use it has not been checked to be a cgroup root at all.
        unused = _test_resource_snapshot(cgroup_root='/delegated')
        manager.prepare_config(unused)
        manager.commit_config()
        self.assertEqual(fs.sweeps, [])
        self.assertIsNone(manager.take_sweep())

        used = _test_resource_snapshot(
            resources=UnitResourcesConfig(cgroup=CgroupConfig(enabled=True)),
            cgroup_root='/delegated',
        )
        for _ in range(2):
            manager.prepare_config(used)
            manager.commit_config()
        self.assertEqual(fs.sweeps, [('/delegated', 'sv-1.1000-')])
        self.assertEqual(manager.take_sweep(), fs.sweep_result)
        self.assertIsNone(manager.take_sweep())

    def test_handed_off_cgroup_is_recognised_by_the_same_incarnation_only(self) -> None:
        resources = UnitResourcesConfig(cgroup=CgroupConfig(enabled=True))
        snapshot = _test_resource_snapshot(resources=resources, cgroup_root='/delegated')
        context = self._cgroup_context(snapshot, 7)

        def manager_for(incarnation: str) -> CgroupManager:
            fs = StubCgroupFs()
            self.addCleanup(fs.close)
            manager = CgroupManager(fs, incarnation=incarnation)
            manager.prepare_config(snapshot)
            manager.commit_config()
            return manager

        before = manager_for('1.1000')
        before.parent_prepare(context)
        before.parent_spawned(context, 7654)
        states = tuple(before.states.values())

        manager_for('1.1000').rehydrate(states, {context.run_id: context})
        with self.assertRaises(CgroupError):
            manager_for('1.2000').rehydrate(states, {context.run_id: context})
        with self.assertRaises(CgroupError):
            manager_for('1.1000').rehydrate(
                [dc.replace(state, state_schema_version=1) for state in states],
                {context.run_id: context},
            )

    def test_stale_sweep_removes_only_empty_run_groups_of_other_incarnations(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            def group(name: str, *, in_use: bool = False) -> str:
                path = os.path.join(root, name)
                os.mkdir(path)
                if in_use:
                    # rmdir refuses this the way the kernel refuses a cgroup which still has members.
                    os.mkdir(os.path.join(path, 'child'))
                return path

            empty = group('sv-9.9-1-0123456789abcdef')
            in_use = group('sv-9.9-2-0123456789abcdef', in_use=True)
            unprefixed = group('sv-3-0123456789abcdef')
            own = group('sv-1.1000-1-0123456789abcdef')
            unrelated = group('system.slice')
            lookalike = group('sv-notes')

            sweep = SystemCgroupFs().sweep_stale(root, 'sv-1.1000-')

            self.assertEqual(sweep, CgroupSweep(removed=(unprefixed, empty), populated=(in_use,)))
            self.assertEqual(
                sorted(os.listdir(root)),
                sorted(os.path.basename(path) for path in (in_use, own, unrelated, lookalike)),
            )

    def test_namespace_modifier_is_injected_and_skips_internal_probe_runs(self) -> None:
        namespace = NamespaceConfig(mount=True, uts=True, network=True, hostname='isolated')
        snapshot = _test_resource_snapshot(
            resources=UnitResourcesConfig(namespaces=namespace),
        )
        spec = snapshot.instances[InstanceId('service:0')]
        backend = StubNamespaceBackend()
        modifier = NamespaceChildModifier(backend)
        context = ChildContext(
            run_id=RunId(3),
            instance_id=spec.instance_id,
            spec=spec,
            identity=ResolvedIdentity(None, None, None, None, None),
            environment={},
        )

        modifier.before_identity(context)
        self.assertEqual(len(backend.calls), 1)
        flags, private_mounts, hostname = backend.calls[0]
        self.assertNotEqual(flags, 0)
        self.assertTrue(private_mounts)
        self.assertEqual(hostname, 'isolated')

        modifier.before_identity(dc.replace(context, run_id=RunId(-1)))
        self.assertEqual(len(backend.calls), 1)

    def test_systemd_socket_adoption_duplicates_only_named_capabilities(self) -> None:
        inherited_socket, peer_socket = socket.socketpair()
        self.addCleanup(inherited_socket.close)
        self.addCleanup(peer_socket.close)
        inherited_fd = os.dup(inherited_socket.fileno())
        environment = {
            'LISTEN_PID': str(os.getpid()),
            'LISTEN_FDS': '1',
            'LISTEN_FDNAMES': 'api',
        }
        registry = InheritedSocketRegistry(
            environment,
            fd_start=inherited_fd,
            consume_environment=False,
        )
        self.addCleanup(registry.close)
        resources = UnitResourcesConfig(inherited_sockets=('api',))
        snapshot = _test_resource_snapshot(resources=resources)
        spec = snapshot.instances[InstanceId('service:0')]
        context = ChildContext(
            run_id=RunId(8),
            instance_id=spec.instance_id,
            spec=spec,
            identity=ResolvedIdentity(None, None, None, None, None),
            environment={},
        )
        modifier = InheritedSocketChildModifier(registry)

        modifier.parent_prepare(context)
        [source_fd] = modifier.preserved_fds(context)
        self.assertGreaterEqual(source_fd, 64)
        self.assertEqual(modifier.reserved_child_fds(context), (3,))
        self.assertEqual(modifier.child_environment(context)['LISTEN_FDNAMES'], 'api')
        modifier.parent_spawn_failed(context)
        with self.assertRaises(OSError):
            os.fstat(source_fd)

        with self.assertRaises(SocketActivationError):
            registry.require(('missing',))

    def test_resource_validation_and_change_classification_are_explicit(self) -> None:
        invalid = Config(units={'bad': UnitConfig(
            exec=ExecConfig(argv=(true_bin(),)),
            resources=UnitResourcesConfig(
                cgroup=CgroupConfig(enabled=True, cpu_weight=20_000),
                namespaces=NamespaceConfig(hostname='missing-uts'),
            ),
        )})
        codes = {diagnostic.code for diagnostic in validate_config(invalid)}
        self.assertIn('missing_cgroup_root', codes)
        self.assertIn('invalid_cgroup_cpu_weight', codes)
        self.assertIn('namespace_hostname_without_uts', codes)

        original = UnitConfig(exec=ExecConfig(argv=(true_bin(),)))
        observed = dc.replace(original, resources=dc.replace(original.resources, observe=False))
        isolated = dc.replace(
            original,
            resources=dc.replace(
                original.resources,
                namespaces=NamespaceConfig(mount=True),
            ),
        )
        group_escalation = dc.replace(
            original,
            stop=StopConfig(kill_scope=SignalScope.SESSION),
        )
        self.assertIs(classify_unit_change(original, observed).kind, UnitChangeKind.LIVE)
        self.assertIs(classify_unit_change(original, isolated).kind, UnitChangeKind.RESTART)
        self.assertIs(
            classify_unit_change(original, group_escalation).kind,
            UnitChangeKind.RESTART,
        )

    def test_proc_stat_handles_non_utf8_comm_and_samples_self_on_linux(self) -> None:
        raw = b'99 (\xff\xfe) R 1 2 3 4 5 0 11 0 22 0 33 44 0 0 20 0 2 0 5555 999999 123\n'
        parsed = parse_linux_proc_stat(raw, 99)
        self.assertEqual(parsed.birth_identity, '5555')
        self.assertEqual(parsed.cpu_user_ticks, 33)
        self.assertEqual(parsed.rss_pages, 123)

        if sys.platform == 'linux':
            sampler = SystemProcessResourceSampler()
            me = OwnedProcessState(
                state_schema_version=3,
                run_id=RunId(1),
                instance_id=InstanceId('self:0'),
                pid=os.getpid(),
                pidfd=None,
                session_requested=False,
                session_id=None,
                birth_identity=None,
                status=OwnedProcessStatus.RUNNING,
                stdout_fd=None,
                stderr_fd=None,
                exec_error_fd=None,
                return_code=None,
                signal_lease_count=0,
                purpose=OwnedProcessPurpose.SERVICE,
                health_check_id=None,
                observe_resources=True,
            )
            counters = sampler.sample(me)
            self.assertIsNotNone(counters.memory_rss_bytes)
            self.assertIsNotNone(counters.birth_identity)

    def test_system_cgroup_fs_rejects_non_cgroup2_and_handles_retire_ebusy(self) -> None:
        if getattr(sys, 'platform') != 'linux':
            return
        with tempfile.TemporaryDirectory() as root:
            for name, content in (
                    ('cgroup.controllers', 'cpu memory pids\n'),
                    ('cgroup.procs', ''),
                    ('cgroup.subtree_control', 'cpu memory pids\n'),
            ):
                with open(os.path.join(root, name), 'w', encoding='utf-8') as fh:
                    fh.write(content)

            strict_fs = SystemCgroupFs(verify_fs_type=True)
            with self.assertRaises(CgroupError):
                strict_fs.validate_root(root, (CgroupConfig(enabled=True, cpu_weight=100),))

            fs = SystemCgroupFs(verify_fs_type=False)
            fs.validate_root(root, (CgroupConfig(enabled=True, cpu_weight=100),))
            # Non-empty dir causes rmdir to return ENOTEMPTY -> classified as populated, not CLEANUP_FAILED.
            run_dir = os.path.join(root, 'sv-1.1-1-0123456789abcdef')
            os.mkdir(run_dir)
            with open(os.path.join(run_dir, 'cgroup.events'), 'w', encoding='utf-8') as fh:
                fh.write('populated 0\n')
            os.mkdir(os.path.join(run_dir, 'nested'))
            removed, populated = fs.retire_run(run_dir)
            self.assertFalse(removed)
            self.assertTrue(populated)

    def test_inherited_sockets_ignores_invalid_listen_fds_when_pid_mismatches(self) -> None:
        env = {'LISTEN_PID': str(os.getpid() + 999), 'LISTEN_FDS': 'not-a-number'}
        reg = InheritedSocketRegistry(environment=env, consume_environment=True)
        self.assertEqual(reg.sockets, {})
