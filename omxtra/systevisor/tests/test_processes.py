# ruff: noqa: PT009 UP006 UP007 UP045
import errno
import os
import select
import signal
import socket
import time
import typing as ta
import unittest

from omcore.testing.fakedarwin import FakeDarwinProcessGroups

from ..configs.models import Config
from ..configs.models import ExecConfig
from ..configs.models import IdentityConfig
from ..configs.models import RestartConfig
from ..configs.models import SignalScope
from ..configs.models import StopConfig
from ..configs.models import UnitConfig
from ..configs.models import UnitResourcesConfig
from ..configs.snapshots import build_config_snapshot
from ..core.effects import SignalProcessEffect
from ..core.effects import SpawnProcessEffect
from ..core.state import EngineState
from ..core.state import InstanceState
from ..core.states import DesiredOrigin
from ..core.states import DesiredState
from ..core.states import ProcessState
from ..core.states import SignalReason
from ..resources.sockets import InheritedSocketChildModifier
from ..resources.sockets import InheritedSocketRegistry
from ..runtime.processes import ChildContext
from ..runtime.processes import ChildModifier
from ..runtime.processes import ChildPidProvider
from ..runtime.processes import ObservedProcessExit
from ..runtime.processes import OwnedProcessPurpose
from ..runtime.processes import OwnedProcessStatus
from ..runtime.processes import PosixProcessSignalBackend
from ..runtime.processes import ProcessExecResult
from ..runtime.processes import ProcessManager
from ..runtime.processes import ProcessOwnershipError
from ..runtime.processes import ProcessSpawnError
from ..runtime.processes import _processes_child_alive
from ..runtime.processes import close_process_retirement
from ..runtime.signals import SignalFdioHandler
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from .utils import true_bin


_TEST_PROCESS_TIMEOUT_SECS = 10.


def _test_process_effect(
        argv: tuple,
        *,
        run_id: int = 1,
        scope: SignalScope = SignalScope.PROCESS,
        kill_scope: ta.Optional[SignalScope] = None,
        identity: IdentityConfig = IdentityConfig(),
        resources: UnitResourcesConfig = UnitResourcesConfig(),
) -> SpawnProcessEffect:
    config = Config(units={
        'test': UnitConfig(
            exec=ExecConfig(argv=argv),
            restart=RestartConfig(start_secs=0.),
            stop=StopConfig(scope=scope, kill_scope=kill_scope),
            identity=identity,
            resources=resources,
        ),
    })
    snapshot = build_config_snapshot(config, (), ())
    spec = snapshot.instances[InstanceId('test:0')]
    return SpawnProcessEffect(
        run_id=RunId(run_id),
        instance_id=spec.instance_id,
        spec=spec,
    )


def _test_wait_exec_result(
        manager: ProcessManager,
        run_id: RunId,
) -> ProcessExecResult:
    deadline = time.monotonic() + _TEST_PROCESS_TIMEOUT_SECS
    while time.monotonic() < deadline:
        state = manager.get_state(run_id)
        assert state is not None
        assert state.exec_error_fd is not None
        readable, _, _ = select.select([state.exec_error_fd], [], [], max(0., deadline - time.monotonic()))
        if not readable:
            break
        result = manager.poll_exec_result(run_id)
        if result is not None:
            return result
    raise AssertionError('timed out waiting for exec handshake')


def _test_wait_exec(manager: ProcessManager, run_id: RunId) -> None:
    result = _test_wait_exec_result(manager, run_id)
    if not result.succeeded:
        raise AssertionError(result.message)


def _test_wait_exit(
        manager: ProcessManager,
        run_id: RunId,
) -> ObservedProcessExit:
    deadline = time.monotonic() + _TEST_PROCESS_TIMEOUT_SECS
    while time.monotonic() < deadline:
        exits = manager.poll_exits()
        if exits:
            if len(exits) != 1 or exits[0].run_id != run_id:
                raise AssertionError(exits)
            return exits[0]
    raise AssertionError('timed out waiting for child exit')


def _test_cleanup_process(manager: ProcessManager, run_id: RunId) -> None:
    state = manager.get_state(run_id)
    if state is None:
        return
    if state.status in {OwnedProcessStatus.SPAWNING, OwnedProcessStatus.RUNNING}:
        try:
            manager.signal(run_id, 'KILL', SignalScope.PROCESS)
        except (ProcessLookupError, ProcessOwnershipError):
            pass
        _test_wait_exit(manager, run_id)
    retirement = manager.acknowledge_exit(run_id)
    close_process_retirement(retirement)


class StubChildModifier(ChildModifier):
    def __init__(self, checkpoint_fd: int) -> None:
        self._checkpoint_fd = checkpoint_fd
        self.prepared = False
        self.spawned_pid: ta.Optional[int] = None
        self.retired = False

    def parent_prepare(self, context: ChildContext) -> None:
        self.prepared = True

    def parent_spawned(self, context: ChildContext, pid: int) -> None:
        self.spawned_pid = pid

    def parent_retired(self, context: ChildContext) -> None:
        self.retired = True

    def preserved_fds(self, context: ChildContext) -> tuple:
        return (self._checkpoint_fd,)

    def after_identity(self, context: ChildContext) -> None:
        os.write(self._checkpoint_fd, b'modified')


class StubChildPidProvider(ChildPidProvider):
    def __init__(self, pids: ta.Iterable[int] = ()) -> None:
        self.pids = tuple(pids)

    def child_pids(self) -> ta.Sequence[int]:
        return self.pids


class TestProcesses(unittest.TestCase):
    def test_escalation_group_scope_prepares_an_owned_session(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect(
            ('/bin/sleep', '60'),
            kill_scope=SignalScope.SESSION,
        )
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)
        _test_wait_exec(manager, effect.run_id)

        state = manager.get_state(effect.run_id)
        assert state is not None
        self.assertTrue(state.session_requested)
        self.assertEqual(state.session_id, state.pid)

    def test_stable_process_wait_right_can_be_rehydrated(self) -> None:
        first_manager = ProcessManager()
        effect = _test_process_effect(('/bin/sleep', '60'))
        first_manager.spawn(effect)
        _test_wait_exec(first_manager, effect.run_id)
        saved = first_manager.get_state(effect.run_id)
        assert saved is not None
        engine_state = EngineState(instances={
            effect.instance_id: InstanceState(
                instance_id=effect.instance_id,
                unit_name=effect.spec.unit_name,
                slot=effect.spec.slot,
                desired_spec=effect.spec,
                desired_state=DesiredState.ACTIVE,
                desired_origin=DesiredOrigin.CONFIG,
                process_state=ProcessState.RUNNING,
                run_id=effect.run_id,
                spawn_confirmed=True,
            ),
        })
        second_manager = ProcessManager()
        second_manager.rehydrate((saved,), engine_state)
        self.addCleanup(_test_cleanup_process, second_manager, effect.run_id)

        restored = second_manager.get_state(effect.run_id)
        assert restored is not None
        self.assertEqual(restored.pid, saved.pid)
        self.assertEqual(second_manager.handoff_issues(), ())
        second_manager.signal(effect.run_id, 'TERM', SignalScope.PROCESS)
        self.assertEqual(_test_wait_exit(second_manager, effect.run_id).return_code, -signal.SIGTERM)

    def test_internal_process_is_never_handoff_eligible(self) -> None:
        manager = ProcessManager()
        run_id = RunId(-1_000_000_001)
        manager.spawn_internal(
            run_id,
            (true_bin(),),
            OwnedProcessPurpose.SELF_UPDATE_PROBE,
        )
        self.addCleanup(_test_cleanup_process, manager, run_id)
        _test_wait_exec(manager, run_id)

        self.assertTrue(any('self_update_probe' in issue for issue in manager.handoff_issues()))
        self.assertEqual(_test_wait_exit(manager, run_id).return_code, 0)

    def test_exec_and_wait_are_observed_before_explicit_reap(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect(('/bin/sh', '-c', 'exit 7'))
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)

        _test_wait_exec(manager, effect.run_id)
        observed = _test_wait_exit(manager, effect.run_id)

        self.assertEqual(observed.return_code, 7)
        state = manager.get_state(effect.run_id)
        assert state is not None
        self.assertEqual(state.status, OwnedProcessStatus.EXIT_OBSERVED)
        wait_result = os.waitid(os.P_PID, state.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        assert wait_result is not None
        self.assertEqual(state.pid, wait_result.si_pid)

        retirement = manager.acknowledge_exit(effect.run_id)
        close_process_retirement(retirement)
        self.assertIsNone(manager.get_state(effect.run_id))

    def test_exit_observed_before_exec_handshake_preserves_exit_state(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect((true_bin(),))
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)

        observed = _test_wait_exit(manager, effect.run_id)
        result = _test_wait_exec_result(manager, effect.run_id)

        self.assertTrue(result.succeeded)
        state = manager.get_state(effect.run_id)
        assert state is not None
        self.assertEqual(state.status, OwnedProcessStatus.EXIT_OBSERVED)

        retirement = manager.acknowledge_exit(observed.run_id)
        close_process_retirement(retirement)
        self.assertIsNone(manager.get_state(effect.run_id))

    def test_signal_lease_prevents_wait_observation(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect(('/bin/sh', '-c', 'exit 0'))
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)
        _test_wait_exec(manager, effect.run_id)

        with manager.acquire_signal_lease(effect.run_id):
            deadline = time.monotonic() + _TEST_PROCESS_TIMEOUT_SECS
            state = manager.get_state(effect.run_id)
            assert state is not None
            while time.monotonic() < deadline:
                result = os.waitid(os.P_PID, state.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                if result is not None and result.si_pid:
                    break
            else:
                raise AssertionError('timed out waiting for locked child to exit')
            self.assertEqual(manager.poll_exits(), ())
            locked_state = manager.get_state(effect.run_id)
            assert locked_state is not None
            self.assertEqual(locked_state.signal_lease_count, 1)

        observed = _test_wait_exit(manager, effect.run_id)
        self.assertEqual(observed.return_code, 0)

    def test_run_scoped_signal_terminates_owned_child(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect(('/bin/sleep', '60'))
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)
        _test_wait_exec(manager, effect.run_id)

        delivery = manager.signal_effect(SignalProcessEffect(
            run_id=effect.run_id,
            signal='TERM',
            scope=SignalScope.PROCESS,
            reason=SignalReason.STOP,
        ))
        observed = _test_wait_exit(manager, effect.run_id)

        self.assertTrue(delivery.delivered)
        self.assertEqual(delivery.signal, signal.SIGTERM)
        self.assertEqual(observed.return_code, -signal.SIGTERM)

    def test_unknown_run_can_never_reach_signal_backend(self) -> None:
        manager = ProcessManager()
        with self.assertRaises(ProcessOwnershipError):
            manager.signal(RunId(999), 'KILL', SignalScope.PROCESS)

    def test_session_signal_requires_an_owned_isolated_session(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect(('/bin/sleep', '60'))
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)
        _test_wait_exec(manager, effect.run_id)

        with self.assertRaises(ProcessOwnershipError):
            manager.signal(effect.run_id, 'TERM', SignalScope.SESSION)

    def test_owned_isolated_session_can_be_signaled(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect(
            ('/bin/sleep', '60'),
            scope=SignalScope.SESSION,
        )
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)
        _test_wait_exec(manager, effect.run_id)

        delivery = manager.signal(effect.run_id, 'TERM', SignalScope.SESSION)
        observed = _test_wait_exit(manager, effect.run_id)

        self.assertTrue(delivery.delivered)
        self.assertEqual(observed.return_code, -signal.SIGTERM)

    def test_session_signal_to_an_exited_session_is_undelivered_on_darwin(self) -> None:
        # Darwin fails a group signal with EPERM rather than ESRCH when every member of the group is a zombie - as it is
        # once the unreaped leader has exited. Faked where the kernel would not: an exited session is reported as not
        # delivered to, not as a permission error.
        manager = ProcessManager()
        effect = _test_process_effect(
            ('/bin/sh', '-c', 'exit 0'),
            scope=SignalScope.SESSION,
        )
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)
        _test_wait_exec(manager, effect.run_id)

        # Exited, but not yet observed by the manager, so still a run to be signaled - its group holding nothing but
        # its zombie.
        state = manager.get_state(effect.run_id)
        assert state is not None
        os.waitid(os.P_PID, state.pid, os.WEXITED | os.WNOWAIT)

        with FakeDarwinProcessGroups():
            delivery = manager.signal(effect.run_id, 'TERM', SignalScope.SESSION)
        self.assertFalse(delivery.delivered)

        observed = _test_wait_exit(manager, effect.run_id)
        self.assertEqual(observed.return_code, 0)

    def test_session_signal_eperm_for_a_live_leader_is_raised(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect(
            ('/bin/sleep', '60'),
            scope=SignalScope.SESSION,
        )
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)
        _test_wait_exec(manager, effect.run_id)

        def eperm(pgid: int, sig: int) -> None:
            raise PermissionError(errno.EPERM, 'Operation not permitted')

        # A live leader we may not signal - one running setuid, say - cannot be arranged here, so EPERM is injected. As
        # on darwin, so that it is the liveness probe, not the platform, that decides to raise.
        with FakeDarwinProcessGroups(killpg=eperm):
            with self.assertRaises(PermissionError):
                manager.signal(effect.run_id, 'TERM', SignalScope.SESSION)

    def test_liveness_probe_sees_an_exit_without_reaping(self) -> None:
        # The probe that tells a darwin EPERM for an exited session apart from one for a live leader we may not signal.
        pid = os.fork()
        if pid == 0:
            try:
                os.execv('/bin/sleep', ['sleep', '60'])
            finally:
                os._exit(127)
        try:
            self.assertTrue(_processes_child_alive(pid))
        finally:
            os.kill(pid, signal.SIGKILL)

        os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
        self.assertFalse(_processes_child_alive(pid))
        # Probing did not reap it: that is still left to do, here.
        self.assertEqual(os.waitpid(pid, 0)[0], pid)
        self.assertFalse(_processes_child_alive(pid))

    def test_exec_failure_is_reported_without_losing_wait_ownership(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect(('/definitely/not/a/systevisor/executable',))
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)

        result = _test_wait_exec_result(manager, effect.run_id)

        self.assertFalse(result.succeeded)
        self.assertIn('No such file', result.message or '')
        observed = _test_wait_exit(manager, effect.run_id)
        self.assertEqual(observed.return_code, 127)

    def test_captured_stdout_and_stderr_remain_owned_through_exit(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect((
            '/bin/sh',
            '-c',
            'printf stdout-value; printf stderr-value >&2',
        ))
        spawned = manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)
        _test_wait_exec(manager, effect.run_id)
        _test_wait_exit(manager, effect.run_id)

        assert spawned.state.stdout_fd is not None
        assert spawned.state.stderr_fd is not None
        self.assertEqual(os.read(spawned.state.stdout_fd, 4096), b'stdout-value')
        self.assertEqual(os.read(spawned.state.stderr_fd, 4096), b'stderr-value')

        retirement = manager.acknowledge_exit(effect.run_id)
        self.assertEqual(retirement.stdout_fd, spawned.state.stdout_fd)
        self.assertEqual(retirement.stderr_fd, spawned.state.stderr_fd)
        close_process_retirement(retirement)

    def test_child_modifier_receives_only_explicitly_preserved_fd(self) -> None:
        checkpoint_read_fd, checkpoint_write_fd = os.pipe()
        self.addCleanup(os.close, checkpoint_read_fd)
        self.addCleanup(os.close, checkpoint_write_fd)
        modifier = StubChildModifier(checkpoint_write_fd)
        manager = ProcessManager(child_modifiers=(modifier,))
        effect = _test_process_effect((true_bin(),))
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)

        readable, _, _ = select.select(
            [checkpoint_read_fd],
            [],
            [],
            _TEST_PROCESS_TIMEOUT_SECS,
        )
        self.assertTrue(readable)
        self.assertEqual(os.read(checkpoint_read_fd, 4096), b'modified')
        _test_wait_exec(manager, effect.run_id)
        _test_wait_exit(manager, effect.run_id)
        state = manager.get_state(effect.run_id)
        assert state is not None
        self.assertTrue(modifier.prepared)
        self.assertEqual(modifier.spawned_pid, state.pid)
        retirement = manager.acknowledge_exit(effect.run_id)
        close_process_retirement(retirement)
        self.assertTrue(modifier.retired)

    def test_inherited_socket_is_mapped_through_exec_with_systemd_environment(self) -> None:
        inherited_socket, peer_socket = socket.socketpair()
        self.addCleanup(inherited_socket.close)
        self.addCleanup(peer_socket.close)
        inherited_fd = os.dup(inherited_socket.fileno())
        registry = InheritedSocketRegistry(
            {
                'LISTEN_PID': str(os.getpid()),
                'LISTEN_FDS': '1',
                'LISTEN_FDNAMES': 'api',
            },
            fd_start=inherited_fd,
            consume_environment=False,
        )
        self.addCleanup(registry.close)
        manager = ProcessManager(
            child_modifiers=(InheritedSocketChildModifier(registry),),
        )
        effect = _test_process_effect(
            (
                '/bin/sh',
                '-c',
                (
                    'test "$LISTEN_PID" = "$$" && test "$LISTEN_FDS" = 1 && '
                    'test "$LISTEN_FDNAMES" = api && test -S /dev/fd/3'
                ),
            ),
            resources=UnitResourcesConfig(inherited_sockets=('api',)),
        )
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)

        _test_wait_exec(manager, effect.run_id)
        observed = _test_wait_exit(manager, effect.run_id)

        self.assertEqual(observed.return_code, 0)

    def test_unknown_identity_is_rejected_before_fork(self) -> None:
        manager = ProcessManager()
        effect = _test_process_effect(
            (true_bin(),),
            identity=IdentityConfig(user='systevisor-user-that-does-not-exist-0123456789'),
        )

        with self.assertRaises(ProcessSpawnError):
            manager.spawn(effect)

        self.assertEqual(manager.snapshot_states(), ())

    def test_unknown_child_is_reaped_without_receiving_a_signal_capability(self) -> None:
        provider = StubChildPidProvider()
        manager = ProcessManager(child_pid_provider=provider)
        manager.set_reap_unknown_children(True)
        pid = os.fork()
        if pid == 0:
            os._exit(23)
        provider.pids = (pid,)
        try:
            os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
            reaped = manager.poll_unknown_exits()

            self.assertEqual(len(reaped), 1)
            self.assertEqual(reaped[0].pid, pid)
            self.assertEqual(reaped[0].return_code, 23)
            with self.assertRaises(ChildProcessError):
                os.waitpid(pid, os.WNOHANG)
        finally:
            try:
                os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                pass

    def test_unknown_reaper_never_consumes_an_owned_child(self) -> None:
        provider = StubChildPidProvider()
        manager = ProcessManager(child_pid_provider=provider)
        manager.set_reap_unknown_children(True)
        effect = _test_process_effect((true_bin(),))
        spawned = manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)
        provider.pids = (spawned.state.pid,)
        _test_wait_exec(manager, effect.run_id)
        os.waitid(os.P_PID, spawned.state.pid, os.WEXITED | os.WNOWAIT)

        self.assertEqual(manager.poll_unknown_exits(), ())
        self.assertEqual(_test_wait_exit(manager, effect.run_id).run_id, effect.run_id)

    @unittest.skipUnless(os.path.exists('/proc/self/status'), 'requires procfs signal state')
    def test_child_starts_with_default_dispositions_and_an_empty_mask(self) -> None:
        # The interpreter itself ignores SIGPIPE and SIGXFSZ, and an ignored signal stays ignored across exec.
        self.assertIs(signal.getsignal(signal.SIGPIPE), signal.SIG_IGN)

        manager = ProcessManager()
        effect = _test_process_effect((
            '/bin/sh',
            '-c',
            'grep -E "^Sig(Ign|Blk):" /proc/self/status',
        ))
        manager.spawn(effect)
        state = manager.get_state(effect.run_id)
        assert state is not None
        assert state.stdout_fd is not None
        _test_wait_exec(manager, effect.run_id)
        self.assertEqual(_test_wait_exit(manager, effect.run_id).return_code, 0)

        fields = dict(
            line.split(':', 1)
            for line in os.read(state.stdout_fd, 4096).decode('ascii').splitlines()
        )
        valid_signal_mask = sum(
            1 << (int(signal_number) - 1)
            for signal_number in signal.valid_signals()
        )
        self.assertEqual(int(fields['SigIgn'], 16) & valid_signal_mask, 0)
        self.assertEqual(int(fields['SigBlk'], 16) & valid_signal_mask, 0)
        close_process_retirement(manager.acknowledge_exit(effect.run_id))

    def test_signal_between_fork_and_exec_acts_on_the_child_alone(self) -> None:
        gate_read_fd, gate_write_fd = os.pipe()
        self.addCleanup(os.close, gate_read_fd)

        class GatedModifier(ChildModifier):
            def child_environment(self, context: ChildContext) -> ta.Mapping[str, str]:
                # Holds the child before exec, while it still has every descriptor it inherited from the manager.
                os.read(gate_read_fd, 1)
                return {}

        received: ta.List[int] = []
        signal_handler = SignalFdioHandler(lambda item: received.append(item.signal_number))
        signal_handler.install()
        self.addCleanup(signal_handler.close)

        manager = ProcessManager(child_modifiers=(GatedModifier(),))
        effect = _test_process_effect((true_bin(),))
        manager.spawn(effect)
        manager.signal(effect.run_id, 'TERM', SignalScope.PROCESS)
        os.write(gate_write_fd, b'x')
        os.close(gate_write_fd)

        # Had the child still been running the manager's handler it would have swallowed the signal and gone on to
        # exec and exit 0, having reported a SIGTERM to the manager through the shared wakeup descriptor.
        self.assertEqual(_test_wait_exit(manager, effect.run_id).return_code, -signal.SIGTERM)
        signal_handler.on_readable()
        self.assertNotIn(signal.SIGTERM, received)

        _test_wait_exec(manager, effect.run_id)
        close_process_retirement(manager.acknowledge_exit(effect.run_id))

    def test_parent_failure_after_fork_leaves_nothing_owned(self) -> None:
        spawned_pids: ta.List[int] = []
        retired: ta.List[RunId] = []

        class FailingModifier(ChildModifier):
            def parent_spawned(self, context: ChildContext, pid: int) -> None:
                spawned_pids.append(pid)
                raise RuntimeError('parent bookkeeping failed')

            def parent_retired(self, context: ChildContext) -> None:
                retired.append(context.run_id)

        manager = ProcessManager(child_modifiers=(FailingModifier(),))
        effect = _test_process_effect(('/bin/sleep', '60'))
        open_fds = set(os.listdir('/dev/fd'))
        with self.assertRaises(ProcessSpawnError):
            manager.spawn(effect)

        self.assertFalse(manager.has_processes())
        self.assertEqual(retired, [effect.run_id])
        self.assertEqual(set(os.listdir('/dev/fd')), open_fds)
        with self.assertRaises(ChildProcessError):
            os.waitpid(spawned_pids[0], os.WNOHANG)

    def test_pidfd_send_signal_esrch_does_not_fallback_to_os_kill(self) -> None:
        if not hasattr(signal, 'pidfd_send_signal') or not hasattr(os, 'pidfd_open'):
            self.skipTest('pidfd_send_signal unavailable')
        manager = ProcessManager()
        effect = _test_process_effect(('/bin/sleep', '60'))
        manager.spawn(effect)
        self.addCleanup(_test_cleanup_process, manager, effect.run_id)
        _test_wait_exec(manager, effect.run_id)
        state = manager.get_state(effect.run_id)
        assert state is not None and state.pidfd is not None

        kill_called: ta.List[ta.Tuple[int, int]] = []
        orig_kill = os.kill
        orig_pidfd_send = signal.pidfd_send_signal

        def spy_kill(pid: int, sig: int) -> None:
            kill_called.append((pid, sig))
            orig_kill(pid, sig)

        def fake_pidfd_esrch(_pidfd: int, _sig: int, _siginfo: ta.Any = None, _flags: int = 0) -> None:
            raise ProcessLookupError(errno.ESRCH, os.strerror(errno.ESRCH))

        backend = PosixProcessSignalBackend()
        os.kill = spy_kill
        signal.pidfd_send_signal = fake_pidfd_esrch
        try:
            with manager.acquire_signal_lease(effect.run_id) as lease:
                delivered = backend.send_process(lease, int(signal.SIGTERM))
        finally:
            os.kill = orig_kill
            signal.pidfd_send_signal = orig_pidfd_send
        self.assertFalse(delivered)
        self.assertEqual(kill_called, [])
