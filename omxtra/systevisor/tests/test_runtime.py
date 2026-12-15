# ruff: noqa: PT009 UP006 UP007 UP045
import errno
import os
import os.path
import select
import signal
import tempfile
import time
import typing as ta
import unittest

from omcore.io.fdio.manager import FdioManager
from omcore.io.fdio.pollers import FdioPoller
from omcore.io.fdio.pollers import SelectFdioPoller
from omcore.lite.inject import inj

from ..configs.models import Config
from ..configs.models import ExecConfig
from ..configs.models import InputConfig
from ..configs.models import ManagerConfig
from ..configs.models import OutputConfig
from ..configs.models import OutputMode
from ..configs.models import RestartConfig
from ..configs.models import StdinMode
from ..configs.models import StdioConfig
from ..configs.models import StopConfig
from ..configs.models import UnitConfig
from ..configs.models import UnitResourcesConfig
from ..configs.snapshots import build_config_snapshot
from ..core.effects import ApplyLiveConfigEffect
from ..core.effects import ScheduleDeadlineEffect
from ..core.effects import SpawnProcessEffect
from ..core.engine import Engine
from ..core.inputs import ApplySnapshotCommand
from ..core.inputs import EngineInput
from ..core.inputs import ShutdownCommand
from ..core.states import DeadlineKind
from ..core.states import ProcessState
from ..resources.inject import bind_resources
from ..runtime.coordinator import RuntimeCoordinator
from ..runtime.events import EventBus
from ..runtime.fdio import DeadlineFdioHandler
from ..runtime.health import FdioHealthProbeRunner
from ..runtime.inject import bind_runtime
from ..runtime.logs import ByteRingBuffer
from ..runtime.logs import ChildSyslogWriter
from ..runtime.logs import LogChannelState
from ..runtime.logs import LogManager
from ..runtime.logs import LogStream
from ..runtime.logs import RotatingFileLogSink
from ..runtime.processes import ChildContext
from ..runtime.processes import ChildModifier
from ..runtime.processes import PosixProcessSignalBackend
from ..runtime.processes import ProcessManager
from ..runtime.processes import SignalLease
from ..runtime.signals import SignalFdioHandler
from ..utils.clocks import SystemClock
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from .fakes import FakeClock


_TEST_RUNTIME_TIMEOUT_SECS = 10.


class StubChildSyslogWriter(ChildSyslogWriter):
    def __init__(self) -> None:
        self.records: ta.List[ta.Tuple[InstanceId, RunId, LogStream, bytes]] = []

    def write(
            self,
            instance_id: InstanceId,
            run_id: RunId,
            stream: LogStream,
            data: bytes,
    ) -> None:
        self.records.append((instance_id, run_id, stream, data))


def _test_runtime_log_effect(
        output: OutputConfig,
        run_id: int = 1,
) -> SpawnProcessEffect:
    config = Config(units={
        'worker': UnitConfig(
            exec=ExecConfig(argv=('worker',)),
            stdio=StdioConfig(stdout=output),
        ),
    })
    snapshot = build_config_snapshot(config, (), ())
    spec = snapshot.instances[InstanceId('worker:0')]
    return SpawnProcessEffect(RunId(run_id), spec.instance_id, spec)


class RuntimeFixture:
    def __init__(
            self,
            *,
            engine: ta.Optional[Engine] = None,
            process_manager: ta.Optional[ProcessManager] = None,
    ) -> None:
        self.poller = SelectFdioPoller()
        self.fdio_manager = FdioManager(self.poller)
        self.clock = SystemClock()
        self.event_bus = EventBus()
        self.process_manager = process_manager if process_manager is not None else ProcessManager()
        self.log_manager = LogManager(self.event_bus, self.clock)
        self.coordinator = RuntimeCoordinator(
            engine if engine is not None else Engine(),
            self.process_manager,
            self.fdio_manager,
            self.clock,
            self.event_bus,
            self.log_manager,
            FdioHealthProbeRunner(self.process_manager, self.fdio_manager, self.clock, self.log_manager),
        )

    def poll_until(self, predicate: ta.Callable[[], bool]) -> None:
        deadline = time.monotonic() + _TEST_RUNTIME_TIMEOUT_SECS
        while not predicate():
            if time.monotonic() >= deadline:
                raise AssertionError('timed out waiting for the runtime')
            self.coordinator.poll(timeout=.1)

    def close(self) -> None:
        self.coordinator.close()
        self.poller.close()


class TestEventBus(unittest.TestCase):
    def test_journal_stream_gap_and_callback_isolation(self) -> None:
        event_bus = EventBus(journal_capacity=2)
        stream = event_bus.subscribe_stream(capacity=2)
        callback_events: ta.List[ta.Any] = []
        event_bus.subscribe_callback(callback_events.append)

        def fail_callback(event: object) -> None:
            raise RuntimeError('injected subscriber failure')

        event_bus.subscribe_callback(fail_callback)
        failures: ta.List[ta.Any] = []
        for index in range(3):
            _, current_failures = event_bus.publish('test', index, float(index))
            failures.extend(current_failures)

        self.assertEqual([event.payload for event in event_bus.journal()], [1, 2])
        batch = stream.read()
        self.assertEqual([event.payload for event in batch.events], [1, 2])
        self.assertEqual(batch.dropped_count, 1)
        self.assertEqual([event.payload for event in callback_events], [0, 1, 2])
        self.assertEqual(len(failures), 1)


class TestLogs(unittest.TestCase):
    def test_byte_ring_reports_eviction_gap_and_preserves_offsets_on_resize(self) -> None:
        ring = ByteRingBuffer(5)
        self.assertEqual(ring.append(b'abc'), (0, 3))
        self.assertEqual(ring.append(b'defgh'), (3, 8))

        read = ring.read(0)
        self.assertEqual((read.start_offset, read.end_offset, read.data, read.gap_bytes), (3, 8, b'defgh', 3))

        ring.resize(3)
        read = ring.read(3)
        self.assertEqual((read.start_offset, read.end_offset, read.data, read.gap_bytes), (5, 8, b'fgh', 2))

    def test_rotating_file_sink(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'child.log')
            sink = RotatingFileLogSink(OutputConfig(
                mode=OutputMode.FILE,
                file=path,
                max_bytes=5,
                backups=2,
            ))
            sink.write(b'abc')
            sink.write(b'def')
            sink.close()

            with open(path, 'rb') as handle:
                self.assertEqual(handle.read(), b'def')
            with open(f'{path}.1', 'rb') as handle:
                self.assertEqual(handle.read(), b'abc')

    def test_syslog_sink_is_injected_and_preserves_raw_channel_data(self) -> None:
        writer = StubChildSyslogWriter()
        manager = LogManager(EventBus(), FakeClock(), writer)
        effect = _test_runtime_log_effect(OutputConfig(syslog=True))
        read_fd, write_fd = os.pipe()
        handlers = manager.register_process(effect, read_fd, None)
        self.addCleanup(os.close, write_fd)
        self.addCleanup(handlers[0].close)
        self.addCleanup(manager.close)

        manager.append(effect.run_id, LogStream.STDOUT, b'raw\x00bytes')

        self.assertEqual(writer.records, [(
            effect.instance_id,
            effect.run_id,
            LogStream.STDOUT,
            b'raw\x00bytes',
        )])

    def test_automatic_child_log_files_and_scoped_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            stale = os.path.join(temp_dir, 'systevisor-child-worker:0-99-stdout.log.1')
            unrelated = os.path.join(temp_dir, 'application.log')
            with open(stale, 'wb') as handle:
                handle.write(b'stale')
            with open(unrelated, 'wb') as handle:
                handle.write(b'keep')
            manager = LogManager(EventBus(), FakeClock())
            manager.configure_manager(ManagerConfig(
                child_log_directory=temp_dir,
                cleanup_auto_logs=True,
            ), cleanup=True)
            self.assertFalse(os.path.exists(stale))
            with open(unrelated, 'rb') as handle:
                self.assertEqual(handle.read(), b'keep')

            effect = _test_runtime_log_effect(OutputConfig(
                mode=OutputMode.FILE,
                file=None,
            ))
            read_fd, write_fd = os.pipe()
            handlers = manager.register_process(effect, read_fd, None)
            manager.append(effect.run_id, LogStream.STDOUT, b'auto-log')
            manager.close()
            handlers[0].close()
            os.close(write_fd)

            generated = os.path.join(temp_dir, 'systevisor-child-worker:0-1-stdout.log')
            with open(generated, 'rb') as handle:
                self.assertEqual(handle.read(), b'auto-log')

    def test_rehydrated_non_append_file_sink_does_not_truncate_pre_exec_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'child.log')
            with open(path, 'wb') as handle:
                handle.write(b'before-exec')
            manager = LogManager(EventBus(), FakeClock())
            manager.rehydrate((LogChannelState(
                state_schema_version=1,
                run_id=RunId(1),
                instance_id=InstanceId('worker:0'),
                stream=LogStream.STDOUT,
                config=OutputConfig(
                    mode=OutputMode.FILE,
                    file=path,
                    append=False,
                ),
                data=b'before-exec',
                end_offset=11,
                retired=False,
                created_at=0.,
                last_activity_at=0.,
            ),))

            manager.append(RunId(1), LogStream.STDOUT, b'-after-exec')
            manager.close()

            with open(path, 'rb') as handle:
                self.assertEqual(handle.read(), b'before-exec-after-exec')


class TestFdioRuntime(unittest.TestCase):
    def test_virtual_deadline_handler(self) -> None:
        clock = FakeClock()
        facts: ta.List[ta.Any] = []
        handler = DeadlineFdioHandler(clock, facts.append)
        handler.schedule(ScheduleDeadlineEffect(
            deadline_id=1,
            deadline_at=5.,
            kind=DeadlineKind.BACKOFF,
            instance_id=InstanceId('unit:0'),
            run_id=RunId(1),
        ))

        handler.on_timeout()
        self.assertEqual(facts, [])
        clock.advance(5.)
        handler.on_timeout()
        self.assertEqual([fact.deadline_id for fact in facts], [1])

    def test_signal_wakeup_fd_dispatch(self) -> None:
        received: ta.List[ta.Any] = []
        handler = SignalFdioHandler(received.append, (signal.SIGUSR1,))
        handler.install()
        self.addCleanup(handler.close)

        signal.raise_signal(signal.SIGUSR1)
        readable, _, _ = select.select([handler.fd()], [], [], _TEST_RUNTIME_TIMEOUT_SECS)
        self.assertTrue(readable)
        handler.on_readable()
        self.assertEqual([item.signal_number for item in received], [signal.SIGUSR1])

        handler.reconfigure((signal.SIGWINCH,))
        signal.raise_signal(signal.SIGWINCH)
        readable, _, _ = select.select([handler.fd()], [], [], _TEST_RUNTIME_TIMEOUT_SECS)
        self.assertTrue(readable)
        handler.on_readable()
        self.assertEqual([item.signal_number for item in received], [signal.SIGUSR1, signal.SIGWINCH])

    def test_engine_process_and_logs_run_end_to_end(self) -> None:
        poller = SelectFdioPoller()
        fdio_manager = FdioManager(poller)
        clock = SystemClock()
        event_bus = EventBus()
        process_manager = ProcessManager()
        log_manager = LogManager(event_bus, clock)
        health_probe_runner = FdioHealthProbeRunner(
            process_manager,
            fdio_manager,
            clock,
            log_manager,
        )
        coordinator = RuntimeCoordinator(
            Engine(),
            process_manager,
            fdio_manager,
            clock,
            event_bus,
            log_manager,
            health_probe_runner,
        )
        self.addCleanup(coordinator.close)
        self.addCleanup(poller.close)
        config = Config(units={
            'echo': UnitConfig(
                exec=ExecConfig(argv=(
                    '/bin/sh',
                    '-c',
                    'printf systevisor-stdout; printf systevisor-stderr >&2',
                )),
                restart=RestartConfig(start_secs=0.),
            ),
        })
        snapshot = build_config_snapshot(config, (), ())

        coordinator.submit(ApplySnapshotCommand(snapshot))
        deadline = time.monotonic() + _TEST_RUNTIME_TIMEOUT_SECS
        instance_id = InstanceId('echo:0')
        run_id = RunId(1)
        while time.monotonic() < deadline:
            coordinator.poll(timeout=1.)
            instance = coordinator.engine.state.instances[instance_id]
            if instance.process_state is ProcessState.EXITED:
                stdout = log_manager.read(run_id, LogStream.STDOUT, 0).data
                stderr = log_manager.read(run_id, LogStream.STDERR, 0).data
                if stdout == b'systevisor-stdout' and stderr == b'systevisor-stderr':
                    break
        else:
            self.fail('timed out waiting for coordinated process completion')

        self.assertFalse(process_manager.has_processes())
        self.assertIn('engine', {event.topic for event in event_bus.journal()})

    def test_lite_inject_assembles_singletons(self) -> None:
        injector = inj.create_injector(bind_resources(), bind_runtime())
        coordinator = injector.provide(RuntimeCoordinator)
        self.addCleanup(coordinator.close)

        self.assertIs(coordinator.engine, injector.provide(Engine))
        self.assertIs(injector.provide(FdioManager), injector.provide(FdioManager))
        self.assertIs(injector.provide(FdioPoller), injector.provide(FdioPoller))


class TestRuntimeIsolation(unittest.TestCase):
    def test_failed_effect_does_not_strand_the_rest_of_the_step(self) -> None:
        class DenyingOnceSignalBackend(PosixProcessSignalBackend):
            denials_left = 1

            def send_process(self, lease: SignalLease, signal_number: int) -> bool:
                if self.denials_left:
                    self.denials_left -= 1
                    raise PermissionError(errno.EPERM, os.strerror(errno.EPERM))
                return super().send_process(lease, signal_number)

        fixture = RuntimeFixture(
            process_manager=ProcessManager(signal_backend=DenyingOnceSignalBackend()),
        )
        self.addCleanup(fixture.close)
        unit = UnitConfig(
            exec=ExecConfig(argv=('/bin/sleep', '60')),
            restart=RestartConfig(start_secs=0.),
            stop=StopConfig(timeout_secs=.05),
        )
        snapshot = build_config_snapshot(Config(units={'first': unit, 'second': unit}), (), ())
        fixture.coordinator.submit(ApplySnapshotCommand(snapshot))
        instances = fixture.coordinator.engine.state.instances
        fixture.poll_until(lambda: all(
            instance.process_state is ProcessState.RUNNING
            for instance in instances.values()
        ))

        # The first stop signal is refused. The second must still be sent, and the refused run is then reached by
        # its ordinary escalation rather than being forgotten.
        fixture.coordinator.submit(ShutdownCommand())

        self.assertIn('runtime.effect_failed', {event.topic for event in fixture.event_bus.journal()})
        fixture.poll_until(lambda: not fixture.process_manager.has_processes())
        self.assertIsNone(fixture.coordinator.fatal_error)

    def test_unexpected_spawn_failure_is_an_ordinary_start_failure(self) -> None:
        class RefusingModifier(ChildModifier):
            def parent_prepare(self, context: ChildContext) -> None:
                raise RuntimeError('resource preparation failed')

        fixture = RuntimeFixture(
            process_manager=ProcessManager(child_modifiers=(RefusingModifier(),)),
        )
        self.addCleanup(fixture.close)
        snapshot = build_config_snapshot(Config(units={
            'worker': UnitConfig(exec=ExecConfig(argv=('/bin/sleep', '60'))),
        }), (), ())

        fixture.coordinator.submit(ApplySnapshotCommand(snapshot))

        instance = fixture.coordinator.engine.state.instances[InstanceId('worker:0')]
        self.assertEqual(instance.process_state, ProcessState.BACKOFF)
        self.assertEqual(instance.start_failures, 1)
        self.assertFalse(fixture.process_manager.has_processes())

    def test_engine_failure_is_recorded_and_refuses_further_input(self) -> None:
        class FailingEngine(Engine):
            def step(self, engine_input: EngineInput, now: float) -> ta.Any:
                raise RuntimeError('engine invariant broken')

        fixture = RuntimeFixture(engine=FailingEngine())
        self.addCleanup(fixture.close)
        self.assertIsNone(fixture.coordinator.fatal_error)

        with self.assertRaisesRegex(RuntimeError, 'engine invariant broken') as raised:
            fixture.coordinator.submit(ShutdownCommand())

        self.assertIs(fixture.coordinator.fatal_error, raised.exception)
        with self.assertRaisesRegex(RuntimeError, 'runtime coordinator has failed'):
            fixture.coordinator.submit(ShutdownCommand())


class TestLogRetention(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.manager = LogManager(EventBus(), FakeClock(), retained_runs=1)
        self.manager.configure_manager(ManagerConfig(child_log_directory=self.temp_dir.name), cleanup=True)
        self.addCleanup(self.manager.close)

    def _run(self, run_id: int) -> ta.Tuple[ta.Any, int]:
        effect = _test_runtime_log_effect(
            OutputConfig(mode=OutputMode.FILE, file=None),
            run_id,
        )
        read_fd, write_fd = os.pipe()
        handler = self.manager.register_process(effect, read_fd, None)[0]
        self.manager.append(effect.run_id, LogStream.STDOUT, b'output of run %d' % (run_id,))
        return handler, write_fd

    def _retained(self) -> ta.Sequence[int]:
        return [int(channel.run_id) for channel in self.manager.channels()]

    def _files(self) -> ta.Sequence[str]:
        return sorted(os.listdir(self.temp_dir.name))

    def test_ended_runs_release_their_sinks_and_only_the_newest_are_kept(self) -> None:
        open_fds = len(os.listdir('/dev/fd'))
        for run_id in (1, 2, 3):
            handler, write_fd = self._run(run_id)
            os.close(write_fd)
            handler.on_readable()
            self.assertTrue(handler.closed)
            self.manager.retire_process(RunId(run_id))

        self.assertEqual(self._retained(), [3])
        self.assertEqual(self.manager.read(RunId(3), LogStream.STDOUT, 0).data, b'output of run 3')
        with self.assertRaises(KeyError):
            self.manager.read(RunId(2), LogStream.STDOUT, 0)
        self.assertEqual(self._files(), ['systevisor-child-worker:0-3-stdout.log'])
        self.assertEqual(len(os.listdir('/dev/fd')), open_fds)

    def test_run_is_kept_while_its_output_is_still_open(self) -> None:
        first_handler, first_write_fd = self._run(1)
        self.addCleanup(os.close, first_write_fd)
        self.manager.retire_process(RunId(1))
        for run_id in (2, 3):
            handler, write_fd = self._run(run_id)
            os.close(write_fd)
            handler.on_readable()
            self.manager.retire_process(RunId(run_id))

        # Something still holds the first run's pipe, so it can still produce output and keeps its place and file.
        self.assertEqual(self._retained(), [1, 3])
        self.manager.append(RunId(1), LogStream.STDOUT, b' and more')
        with open(os.path.join(self.temp_dir.name, 'systevisor-child-worker:0-1-stdout.log'), 'rb') as log_file:
            self.assertEqual(log_file.read(), b'output of run 1 and more')

        first_handler.close()
        self.assertEqual(self._retained(), [3])

    def test_unreadable_pipe_ends_its_channel_but_a_handling_fault_does_not_hide_there(self) -> None:
        handler, write_fd = self._run(1)
        self.addCleanup(os.close, write_fd)

        with self.assertRaises(ValueError):
            handler.on_error(ValueError('fault while handling output'))
        self.assertFalse(handler.closed)

        handler.on_error(OSError(errno.EIO, os.strerror(errno.EIO)))
        self.assertTrue(handler.closed)
        self.manager.retire_process(RunId(1))
        self.assertEqual(self._retained(), [1])

    def test_running_instance_is_never_evicted_and_retention_is_live(self) -> None:
        handler, write_fd = self._run(1)
        self.addCleanup(os.close, write_fd)
        self.addCleanup(handler.close)
        self.manager.set_retained_runs(0)
        self.assertEqual(self._retained(), [1])

    def test_generated_files_are_kept_when_cleanup_is_disabled(self) -> None:
        self.manager.configure_manager(ManagerConfig(
            child_log_directory=self.temp_dir.name,
            cleanup_auto_logs=False,
        ), cleanup=True)
        for run_id in (1, 2):
            handler, write_fd = self._run(run_id)
            os.close(write_fd)
            handler.on_readable()
            self.manager.retire_process(RunId(run_id))

        self.assertEqual(self._retained(), [2])
        self.assertEqual(self._files(), [
            'systevisor-child-worker:0-1-stdout.log',
            'systevisor-child-worker:0-2-stdout.log',
        ])

    def test_update_process_preserves_append_false_file_without_truncating(self) -> None:
        log_path = os.path.join(self.temp_dir.name, 'live.log')
        effect = _test_runtime_log_effect(OutputConfig(mode=OutputMode.FILE, file=log_path, append=False), 1)
        read_fd, write_fd = os.pipe()
        handlers = self.manager.register_process(effect, read_fd, None)
        self.addCleanup(os.close, write_fd)
        self.addCleanup(handlers[0].close)

        self.manager.append(effect.run_id, LogStream.STDOUT, b'first-line\n')
        # Live reload updating back_buffer_bytes on the same append=False file must NOT truncate existing bytes.
        updated_spec = build_config_snapshot(Config(units={
            'worker': UnitConfig(
                exec=ExecConfig(argv=('/bin/true',)),
                stdio=StdioConfig(stdout=OutputConfig(
                    mode=OutputMode.FILE,
                    file=log_path,
                    append=False,
                    back_buffer_bytes=2048,
                )),
            ),
        }), (), ()).instances[InstanceId('worker:0')]
        self.manager.update_process(ApplyLiveConfigEffect(
            run_id=effect.run_id,
            instance_id=effect.instance_id,
            spec=updated_spec,
            changed_paths=('stdio.stdout.back_buffer_bytes',),
        ))
        self.manager.append(effect.run_id, LogStream.STDOUT, b'second-line\n')

        with open(log_path, 'rb') as handle:
            self.assertEqual(handle.read(), b'first-line\nsecond-line\n')

    def test_stdin_file_redirect_stderr_and_strip_ansi_end_to_end(self) -> None:
        stdin_path = os.path.join(self.temp_dir.name, 'input.txt')
        with open(stdin_path, 'wb') as handle:
            handle.write(b'hello-stdin')

        fixture = RuntimeFixture()
        self.addCleanup(fixture.close)
        config = Config(units={
            'io': UnitConfig(
                exec=ExecConfig(argv=(
                    '/bin/sh',
                    '-c',
                    'read line; printf "\\033[31m$line\\033[0m"; printf ":err" >&2',
                )),
                restart=RestartConfig(start_secs=0.),
                stdio=StdioConfig(
                    stdin=InputConfig(mode=StdinMode.FILE, file=stdin_path),
                    redirect_stderr=True,
                    stdout=OutputConfig(mode=OutputMode.CAPTURE, strip_ansi=True),
                ),
            ),
        })
        fixture.coordinator.submit(ApplySnapshotCommand(build_config_snapshot(config, (), ())))
        fixture.poll_until(
            lambda: fixture.coordinator.engine.state.instances[InstanceId('io:0')].process_state is ProcessState.EXITED,
        )
        # Drain stdout completely.
        fixture.poll_until(
            lambda: fixture.log_manager.read(RunId(1), LogStream.STDOUT, 0).data == b'hello-stdin:err',
        )

    def test_live_resources_observe_update_propagates_to_process_manager(self) -> None:
        fixture = RuntimeFixture()
        self.addCleanup(fixture.close)
        snap1 = build_config_snapshot(Config(units={
            'worker': UnitConfig(
                exec=ExecConfig(argv=('/bin/sleep', '60')),
                restart=RestartConfig(start_secs=0.),
                resources=UnitResourcesConfig(observe=True),
            ),
        }), (), ())
        fixture.coordinator.submit(ApplySnapshotCommand(snap1))
        fixture.poll_until(
            lambda: fixture.coordinator.engine.state.instances[InstanceId('worker:0')].process_state is ProcessState.RUNNING,  # noqa: E501
        )
        st1 = fixture.process_manager.get_state(RunId(1))
        assert st1 is not None
        self.assertTrue(st1.observe_resources)

        snap2 = build_config_snapshot(Config(units={
            'worker': UnitConfig(
                exec=ExecConfig(argv=('/bin/sleep', '60')),
                restart=RestartConfig(start_secs=0.),
                resources=UnitResourcesConfig(observe=False),
            ),
        }), (), ())
        fixture.coordinator.submit(ApplySnapshotCommand(snap2))
        st2 = fixture.process_manager.get_state(RunId(1))
        assert st2 is not None
        self.assertFalse(st2.observe_resources)

        fixture.coordinator.submit(ShutdownCommand())
        fixture.poll_until(lambda: not fixture.process_manager.has_processes())
