# ruff: noqa: PT009 UP006 UP007 UP045
import argparse
import dataclasses as dc
import fcntl
import json
import os
import os.path
import tempfile
import time
import typing as ta
import unittest

from omcore.io.fdio.manager import FdioManager
from omcore.io.fdio.pollers import SelectFdioPoller

from ..configs.compiling import DefaultConfigCompiler
from ..configs.models import Config
from ..configs.models import ExecConfig
from ..configs.models import SelfUpdateConfig
from ..configs.models import UnitConfig
from ..configs.snapshots import ConfigSnapshot
from ..configs.snapshots import build_config_snapshot
from ..control.configs import ConfigController
from ..control.jsoncodec import JsonCodec
from ..control.operations import OperationStatus
from ..control.operations import OperationStore
from ..core.engine import Engine
from ..handoff.inject import HandoffParticipantsProvider
from ..handoff.spi import HANDOFF_PROTOCOL_VERSION
from ..handoff.spi import HandoffEnvelope
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffFdRecord
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffParticipants
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..handoff.spi import HandoffSectionError
from ..handoff.spi import HandoffSubprocessExit
from ..handoff.spi import HandoffSubprocessRunner
from ..main import MainServerContext
from ..runtime.coordinator import RuntimeCoordinator
from ..runtime.events import EventBus
from ..runtime.health import FdioHealthProbeRunner
from ..runtime.logs import LogManager
from ..runtime.processes import ProcessManager
from ..selfupdate.envelope import envelope_from_obj
from ..selfupdate.envelope import envelope_to_obj
from ..selfupdate.envelope import load_handoff_envelope
from ..selfupdate.envelope import probe_result_to_obj
from ..selfupdate.envelope import self_update_is_amalgamated_source
from ..selfupdate.envelope import self_update_source_sha256
from ..selfupdate.envelope import stamp_fd_records
from ..selfupdate.envelope import validate_live_fds
from ..selfupdate.envelope import write_handoff_envelope
from ..selfupdate.envelope import write_handoff_json
from ..selfupdate.manager import SelfUpdateManager
from ..selfupdate.models import SelfUpdateError
from ..selfupdate.models import SelfUpdateExecBackend
from ..selfupdate.models import SelfUpdatePhase
from ..selfupdate.models import SelfUpdateProbeResult
from ..selfupdate.probe import validate_handoff_envelope
from ..selfupdate.restore import exec_handoff
from ..selfupdate.restore import resume_handoff
from ..utils.clocks import SystemClock
from .fakes import FakeClock


class StubSelfUpdateExecBackend(SelfUpdateExecBackend):
    def __init__(self, inherited_fd: int) -> None:
        super().__init__()

        self._inherited_fd = inherited_fd
        self.called = False

    def execve(
            self,
            executable: str,
            argv: ta.Sequence[str],
            environment: ta.Mapping[str, str],
    ) -> ta.NoReturn:
        self.called = True
        if not os.get_inheritable(self._inherited_fd):
            raise AssertionError('handoff descriptor was not made inheritable')
        raise OSError('injected exec failure')


class StubHandoffParticipant(HandoffParticipant):
    def __init__(
            self,
            name: str,
            *,
            order: int = 50,
            critical: bool = True,
            blockers: ta.Sequence[str] = (),
            fail_rehydrate: bool = False,
    ) -> None:
        super().__init__()

        self._name = name
        self._order = order
        self._critical = critical
        self.blockers: ta.List[str] = list(blockers)
        self.fail_rehydrate = fail_rehydrate
        self.quiesced = False
        self.unquiesced = False
        self.rehydrated_data: ta.Optional[ta.Mapping[str, ta.Any]] = None
        self.post_resumed = False

    @property
    def handoff_section(self) -> str:
        return self._name

    @property
    def handoff_order(self) -> int:
        return self._order

    @property
    def handoff_critical(self) -> bool:
        return self._critical

    def handoff_quiesce(self) -> None:
        self.quiesced = True

    def handoff_unquiesce(self) -> None:
        self.unquiesced = True
        self.quiesced = False

    def handoff_blockers(self) -> ta.Sequence[str]:
        return tuple(self.blockers)

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        return HandoffSection(
            name=self._name,
            version=1,
            critical=self._critical,
            data={'marker': self._name},
        )

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if self.fail_rehydrate:
            raise RuntimeError(f'{self._name} boom')
        self.rehydrated_data = None if section is None else dict(section.data)

    def handoff_post_resume(self, ctx: HandoffRestoreContext) -> None:
        self.post_resumed = True


class StubSubprocessRunner(HandoffSubprocessRunner):
    def __init__(self, target_digest: str) -> None:
        super().__init__()

        self._target_digest = target_digest
        self.last_run_id = 0
        self.killed: ta.List[int] = []
        self._callbacks: ta.Dict[int, ta.Callable[[HandoffSubprocessExit], None]] = {}
        self._result_paths: ta.Dict[int, str] = {}

    def spawn(
            self,
            argv: ta.Sequence[str],
            on_exit: ta.Callable[[HandoffSubprocessExit], None],
    ) -> int:
        self.last_run_id -= 1
        run_id = self.last_run_id
        self._callbacks[run_id] = on_exit
        idx = list(argv).index('--result')
        self._result_paths[run_id] = argv[idx + 1]
        return run_id

    def complete_probe(self, run_id: int, *, accepted: bool = True, return_code: int = 0) -> None:
        write_handoff_json(
            self._result_paths[run_id],
            probe_result_to_obj(SelfUpdateProbeResult(
                protocol_version=HANDOFF_PROTOCOL_VERSION,
                accepted=accepted,
                target_digest=self._target_digest,
                message=None if accepted else 'rejected',
            )),
        )
        self._callbacks[run_id](HandoffSubprocessExit(run_id=run_id, return_code=return_code))

    def kill(self, run_id: int) -> None:
        self.killed.append(run_id)


def _test_self_update_snapshot() -> ConfigSnapshot:
    config = Config(units={
        'worker': UnitConfig(exec=ExecConfig(argv=('worker',))),
    })
    return build_config_snapshot(config, ('config/worker.yml',), ())


class TestSelfUpdateEnvelope(unittest.TestCase):
    def test_envelope_json_round_trip_and_forward_tolerance(self) -> None:
        envelope = HandoffEnvelope(
            protocol_version=HANDOFF_PROTOCOL_VERSION,
            handoff_id='handoff-1',
            operation_id='op-00000001',
            manager_pid=123,
            created_at=12.5,
            mode='serve',
            startup_collection=None,
            source_image='/opt/old.py',
            source_digest='b' * 64,
            target_image='/opt/new.py',
            target_digest='a' * 64,
            workspace_dir='/state/handoff',
            probe=False,
            resume_argv=('_self-update-resume', '--manifest', '/state/handoff/handoff.json'),
            fds=(HandoffFdRecord(key='pidfile', fd=7, kind='pidfile', meta={'path': '/state/x.pid'}),),
            sections={
                'config': HandoffSection(name='config', version=1, critical=True, data={'raw_config': {}}),
                'logs': HandoffSection(name='logs', version=1, critical=False, data={'sidecar': None}),
            },
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'handoff.json')
            write_handoff_envelope(path, envelope)
            restored = load_handoff_envelope(path)
            self.assertEqual(restored, envelope)
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)

        # Forward tolerance: unknown extra keys at top level, FD records, and section wrappers are ignored.
        extended = dict(envelope_to_obj(envelope))
        extended['future_top_level_field'] = {'nested': True}
        extended['fds'][0]['future_fd_field'] = 42
        extended['sections']['config']['future_section_field'] = 'ok'
        self.assertEqual(envelope_from_obj(extended), envelope)

        # Unsupported protocol version is strictly rejected.
        bad = dict(envelope_to_obj(envelope))
        bad['protocol_version'] = 999
        with self.assertRaisesRegex(SelfUpdateError, 'unsupported handoff protocol version'):
            envelope_from_obj(bad)

    def test_only_generated_amalgamations_are_update_artifacts(self) -> None:
        artifact = os.path.join(os.path.dirname(os.path.dirname(__file__)), '_bin', 'systevisor.py')
        self.assertTrue(self_update_is_amalgamated_source(artifact))
        self.assertFalse(self_update_is_amalgamated_source(__file__))

    def test_fd_inventory_detects_duplicates_and_substitution_and_tolerates_nonblock(self) -> None:
        read_fd, write_fd = os.pipe()
        replacement_read_fd = -1
        try:
            os.set_blocking(read_fd, False)
            stamped = stamp_fd_records((HandoffFdRecord(key='output:1:stdout', fd=read_fd, kind='output_pipe'),))
            validate_live_fds(stamped)

            # Toggling O_NONBLOCK does not falsely invalidate FD identity across versions.
            flags = fcntl.fcntl(read_fd, fcntl.F_GETFL)
            fcntl.fcntl(read_fd, fcntl.F_SETFL, flags & ~os.O_NONBLOCK)
            validate_live_fds(stamped)

            with self.assertRaisesRegex(SelfUpdateError, 'listed more than once'):
                validate_live_fds((stamped[0], dc.replace(stamped[0], key='output:2:stdout')))

            os.close(read_fd)
            replacement_read_fd = os.open(os.devnull, os.O_RDONLY)
            if replacement_read_fd != read_fd:
                os.dup2(replacement_read_fd, read_fd)
            with self.assertRaisesRegex(SelfUpdateError, 'identity changed'):
                validate_live_fds(stamped)
        finally:
            for fd in {read_fd, write_fd, replacement_read_fd}:
                if fd >= 0:
                    try:
                        os.close(fd)
                    except OSError:
                        pass

    def test_exec_failure_restores_cloexec_exactly(self) -> None:
        read_fd, write_fd = os.pipe()
        self.addCleanup(os.close, read_fd)
        self.addCleanup(os.close, write_fd)
        os.set_inheritable(read_fd, False)
        with tempfile.TemporaryDirectory() as temp_dir:
            source_path = os.path.join(temp_dir, 'candidate.py')
            with open(source_path, 'w') as source_file:
                source_file.write('print("candidate")\n')
            digest = self_update_source_sha256(source_path)
            stamped = stamp_fd_records((HandoffFdRecord(key='output:1:stdout', fd=read_fd, kind='output_pipe'),))
            envelope = HandoffEnvelope(
                protocol_version=HANDOFF_PROTOCOL_VERSION,
                handoff_id='handoff-2',
                operation_id='op-00000001',
                manager_pid=os.getpid(),
                created_at=1.,
                mode='serve',
                startup_collection=None,
                source_image=source_path,
                source_digest=digest,
                target_image=source_path,
                target_digest=digest,
                workspace_dir=temp_dir,
                probe=False,
                fds=stamped,
                sections={},
            )
            backend = StubSelfUpdateExecBackend(read_fd)

            with self.assertRaisesRegex(OSError, 'injected exec failure'):
                exec_handoff(envelope, os.path.join(temp_dir, 'handoff.json'), backend)

            self.assertTrue(backend.called)
            self.assertFalse(os.get_inheritable(read_fd))

    def test_unknown_critical_vs_noncritical_sections_on_validate_and_resume(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source_path = os.path.join(os.path.realpath(temp_dir), 'candidate.py')
            with open(source_path, 'w') as handle:
                handle.write('print("candidate")\n')
            digest = self_update_source_sha256(source_path)

            base_envelope = HandoffEnvelope(
                protocol_version=HANDOFF_PROTOCOL_VERSION,
                handoff_id='h3',
                operation_id='op-1',
                manager_pid=os.getpid(),
                created_at=1.,
                mode='serve',
                startup_collection=None,
                source_image=source_path,
                source_digest=digest,
                target_image=source_path,
                target_digest=digest,
                workspace_dir=temp_dir,
                probe=False,
                fds=(),
                sections={
                    'alpha': HandoffSection('alpha', 1, True, {'ok': True}),
                    'optional_bad': HandoffSection('optional_bad', 1, False, {'corrupt': True}),
                    'future_telemetry': HandoffSection('future_telemetry', 2, False, {'x': 1}),
                },
            )
            alpha = StubHandoffParticipant('alpha', order=10, critical=True)
            opt_bad = StubHandoffParticipant('optional_bad', order=20, critical=False, fail_rehydrate=True)

            # Unknown non-critical section & failing non-critical participant are tolerated gracefully.
            validate_handoff_envelope(base_envelope, (alpha, opt_bad))
            resume_handoff(base_envelope, (alpha, opt_bad), source_path)
            self.assertEqual(alpha.rehydrated_data, {'ok': True})
            self.assertTrue(alpha.post_resumed)

            # Unknown critical section is rejected both on probe validation and on resume.
            with_unknown_critical = dc.replace(
                base_envelope,
                sections={
                    **base_envelope.sections,
                    'future_critical': HandoffSection('future_critical', 1, True, {}),
                },
            )
            with self.assertRaisesRegex(HandoffSectionError, 'unknown critical handoff section'):
                validate_handoff_envelope(with_unknown_critical, (alpha, opt_bad))
            with self.assertRaisesRegex(HandoffSectionError, 'unknown critical handoff section'):
                resume_handoff(with_unknown_critical, (alpha, opt_bad), source_path)

    def test_config_controller_handoff_exports_raw_config_and_recompiles_cleanly(self) -> None:
        poller = SelectFdioPoller()
        self.addCleanup(poller.close)
        fdio_manager = FdioManager(poller)
        clock = SystemClock()
        event_bus = EventBus()
        pm = ProcessManager()
        lm = LogManager(event_bus, clock)
        hr = FdioHealthProbeRunner(pm, fdio_manager, clock, lm)
        coord = RuntimeCoordinator(Engine(), pm, fdio_manager, clock, event_bus, lm, hr)
        self.addCleanup(coord.close)
        controller = ConfigController(DefaultConfigCompiler(), coord, clock, JsonCodec(), ())
        snap = _test_self_update_snapshot()
        coord.engine.state.snapshot = snap

        exp_ctx = HandoffExportContext('h', 'serve', None, '/state', probe=True)
        sec = controller.handoff_export(exp_ctx)
        assert sec is not None
        self.assertEqual(sec.name, 'config')

        # Validate on a fresh controller with a raw_config that omits defaults.
        fresh_coord = RuntimeCoordinator(Engine(), pm, fdio_manager, clock, event_bus, lm, hr)
        fresh_controller = ConfigController(DefaultConfigCompiler(), fresh_coord, clock, JsonCodec(), ())
        minimal_sec = dc.replace(
            sec,
            data={
                **sec.data,
                'raw_config': {'units': {'worker': {'exec': {'argv': ['worker']}}}},
            },
        )
        env = HandoffEnvelope(
            protocol_version=HANDOFF_PROTOCOL_VERSION,
            handoff_id='h',
            mode='serve',
            startup_collection=None,
            source_image='/a',
            source_digest='a',
            target_image='/b',
            target_digest='b',
            workspace_dir='/state',
            probe=True,
            fds=(),
            sections={'config': minimal_sec},
        )
        rctx = HandoffRestoreContext(envelope=env, fds=exp_ctx.fds, probe=True)
        fresh_controller.handoff_validate(minimal_sec, rctx)
        self.assertIn('config_snapshot', rctx.shared)
        self.assertEqual(rctx.shared['config_snapshot'].digest, snap.digest)


class TestSelfUpdateQuiesceAndRuntime(unittest.TestCase):
    def test_quiesce_waits_for_blockers_and_unquiesces_on_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            amalg_path = os.path.join(temp_dir, 'fake-amalg.py')
            with open(amalg_path, 'w') as handle:
                handle.write('# @om-generated\n# @om-amalg-output test\n')
            digest = self_update_source_sha256(amalg_path)

            poller = SelectFdioPoller()
            self.addCleanup(poller.close)
            fdio_manager = FdioManager(poller)
            clock = FakeClock(100.)
            event_bus = EventBus()
            ops = OperationStore(event_bus, clock)
            participant = StubHandoffParticipant('demo', blockers=('health probe settling',))
            runner = StubSubprocessRunner(digest)
            backend = StubSelfUpdateExecBackend(-1)
            manager = SelfUpdateManager(
                HandoffParticipantsProvider(lambda: HandoffParticipants((participant,))),
                runner,
                ops,
                event_bus,
                clock,
                fdio_manager,
                backend,
            )
            self.addCleanup(manager.close)
            manager.configure_mode('serve', None, amalg_path)
            manager.set_state_directory_override(temp_dir)
            snap = build_config_snapshot(
                Config(manager=dc.replace(
                    Config().manager,
                    self_update=SelfUpdateConfig(quiesce_timeout_secs=1., response_grace_secs=0.),
                )),
                (),
                (),
            )
            manager.prepare(snap).commit()

            # 1) Blocker clears during QUIESCING -> reaches PREPARED & exec_ready.
            op1 = manager.request(amalg_path)
            self.assertIs(manager.state.phase, SelfUpdatePhase.PROBING)
            runner.complete_probe(runner.last_run_id)
            self.assertIs(manager.state.phase, SelfUpdatePhase.QUIESCING)
            self.assertTrue(participant.quiesced)
            self.assertFalse(manager.ready_to_exec())

            # Clear blocker and advance clock to poll tick.
            participant.blockers.clear()
            clock.advance(.05)
            manager.on_timeout()
            self.assertIs(manager.state.phase, SelfUpdatePhase.PREPARED)
            self.assertTrue(manager.ready_to_exec())
            # Rejects live config reload while self-update is active.
            with self.assertRaisesRegex(SelfUpdateError, 'cannot change while self-update is in progress'):
                manager.prepare(snap)

            # Fail cleanly so we can test quiesce timeout -> unquiesce.
            manager._fail('reset')  # noqa: SLF001
            self.assertTrue(participant.unquiesced)
            self.assertEqual(ops.get(op1).status, OperationStatus.FAILED)  # type: ignore[union-attr]

            # 2) Blocker never clears -> quiesce timeout unquiesces & fails operation.
            participant.blockers.append('stuck transition')
            participant.unquiesced = False
            op2 = manager.request(amalg_path)
            runner.complete_probe(runner.last_run_id)
            self.assertIs(manager.state.phase, SelfUpdatePhase.QUIESCING)
            clock.advance(1.5)
            manager.on_timeout()
            self.assertIs(manager.state.phase, SelfUpdatePhase.FAILED)
            self.assertTrue(participant.unquiesced)
            op2_obj = ops.get(op2)
            assert op2_obj is not None
            self.assertIs(op2_obj.status, OperationStatus.FAILED)
            self.assertIn('timed out waiting to quiesce', op2_obj.message or '')

    def test_amalgamated_candidate_probe_is_owned_and_sleepless(self) -> None:
        artifact = os.path.join(os.path.dirname(os.path.dirname(__file__)), '_bin', 'systevisor.py')
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'config.json')
            with open(config_path, 'w') as handle:
                handle.write(json.dumps({
                    'manager': {
                        'process_title': None,
                        'subreaper': False,
                        'min_fds': 0,
                        'min_procs': 0,
                        'state_directory': temp_dir,
                        'log': {'stderr': False},
                        'observation': {'enabled': False},
                        'self_update': {'response_grace_secs': 60},
                    },
                }))
            context = MainServerContext(argparse.Namespace(
                config=[config_path],
                recursive=False,
                state_directory=temp_dir,
            ))
            try:
                started = context.start(context.compile())
                self.assertTrue(started.attempt.applied)
                manager = context.self_update
                coordinator = context.coordinator
                process_manager = context._injector.provide(ProcessManager)  # noqa: SLF001
                assert manager is not None
                assert coordinator is not None
                manager.configure_mode('serve', None, artifact)

                op_id = manager.request(artifact)
                self.assertIs(manager.state.phase, SelfUpdatePhase.PROBING)
                self.assertTrue(process_manager.has_processes())

                deadline = time.monotonic() + 15.
                while manager.state.phase is SelfUpdatePhase.PROBING and time.monotonic() < deadline:
                    coordinator.poll(timeout=.5)

                self.assertIs(manager.state.phase, SelfUpdatePhase.PREPARED, manager.state.message)
                self.assertEqual(manager.state.operation_id, op_id)
                self.assertFalse(process_manager.has_processes())
            finally:
                context.close()
