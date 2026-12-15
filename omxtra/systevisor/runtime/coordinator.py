# ruff: noqa: UP006 UP007 UP045
import collections
import dataclasses as dc
import os
import signal
import typing as ta

from omcore.io.fdio.handlers import FdioHandler
from omcore.io.fdio.manager import FdioManager
from omcore.logs.modules import get_module_logger

from ..configs.models import OutputConfig
from ..configs.models import OutputMode
from ..configs.models import SignalScope
from ..configs.snapshots import ConfigSnapshot
from ..core.effects import ApplyLiveConfigEffect
from ..core.effects import EngineEffect
from ..core.effects import RunHealthProbeEffect
from ..core.effects import ScheduleDeadlineEffect
from ..core.effects import SignalProcessEffect
from ..core.effects import SpawnProcessEffect
from ..core.engine import Engine
from ..core.events import EngineOutput
from ..core.inputs import ApplySnapshotCommand
from ..core.inputs import EngineInput
from ..core.inputs import ForwardSignalCommand
from ..core.inputs import HealthProbeResultFact
from ..core.inputs import ProcessExitedFact
from ..core.inputs import ShutdownCommand
from ..core.inputs import SpawnFailedFact
from ..core.inputs import SpawnSucceededFact
from ..core.states import DeadlineKind
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..handoff.spi import HandoffSectionError
from ..handoff.spi import HandoffSubprocessExit
from ..handoff.spi import HandoffSubprocessRunner
from ..utils.clocks import Clock
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from ..utils.signals import normalize_signal_name
from ..utils.signals import parse_signal_name
from .events import EventBus
from .fdio import DeadlineFdioHandler
from .fdio import ProcessExecFdioHandler
from .fdio import ProcessPidfdFdioHandler
from .fdio import ProcessWaitFdioHandler
from .health import HealthProbeRunner
from .logs import LogManager
from .logs import LogStream
from .logs import ProcessOutputFdioHandler
from .processes import ObservedProcessExit
from .processes import OwnedProcessPurpose
from .processes import OwnedProcessState
from .processes import ProcessExecResult
from .processes import ProcessManager
from .processes import ProcessOutputChannel
from .signals import ReceivedSignal
from .signals import SignalFdioHandler


##


_COORDINATOR_LOG = get_module_logger(globals())


@dc.dataclass(frozen=True)
class RuntimeOutputFd:
    run_id: RunId
    stream: LogStream
    fd: int


@dc.dataclass(frozen=True)
class InternalProcessCallbacks:
    on_exec: ta.Callable[[ProcessExecResult], None]
    on_exit: ta.Callable[[ObservedProcessExit], None]


class RuntimeCoordinator(HandoffParticipant):
    def __init__(
            self,
            engine: Engine,
            process_manager: ProcessManager,
            fdio_manager: FdioManager,
            clock: Clock,
            event_bus: EventBus,
            log_manager: LogManager,
            health_probe_runner: HealthProbeRunner,
    ) -> None:
        super().__init__()

        self._engine = engine
        self._process_manager = process_manager
        self._fdio_manager = fdio_manager
        self._clock = clock
        self._event_bus = event_bus
        self._log_manager = log_manager
        self._health_probe_runner = health_probe_runner

        self._input_queue: ta.Deque[EngineInput] = collections.deque()
        self._processing = False
        self._closed = False
        self._exec_handlers: ta.Dict[RunId, ProcessExecFdioHandler] = {}
        self._pidfd_handlers: ta.Dict[RunId, ProcessPidfdFdioHandler] = {}
        self._output_handlers: ta.Dict[RunId, ta.List[FdioHandler]] = {}
        self._delivered_exec_results: ta.Set[RunId] = set()
        self._failed_exec_runs: ta.Set[RunId] = set()
        self._pending_exits: ta.Dict[RunId, ObservedProcessExit] = {}
        self._internal_processes: ta.Dict[RunId, InternalProcessCallbacks] = {}
        self._signal_handler: ta.Optional[SignalFdioHandler] = None
        self._forward_signal_numbers: ta.Sequence[int] = ()
        self._fatal_error: ta.Optional[BaseException] = None

        self._deadline_handler = DeadlineFdioHandler(clock, self._on_deadline)
        self._wait_handler = ProcessWaitFdioHandler(
            clock,
            self._observe_process_exits,
            process_manager.needs_wait_polling,
        )
        self._fdio_manager.register(self._deadline_handler)
        self._fdio_manager.register(self._wait_handler)

    @property
    def handoff_section(self) -> str:
        return 'coordinator'

    @property
    def handoff_order(self) -> int:
        return 80

    @property
    def engine(self) -> Engine:
        return self._engine

    @property
    def event_bus(self) -> EventBus:
        return self._event_bus

    @property
    def log_manager(self) -> LogManager:
        return self._log_manager

    @property
    def fatal_error(self) -> ta.Optional[BaseException]:
        return self._fatal_error

    def install_signal_handler(self) -> None:
        if self._signal_handler is not None:
            raise RuntimeError('signal handler is already installed')
        handler = SignalFdioHandler(self._on_signal, self._forward_signal_numbers)
        handler.install()
        self._signal_handler = handler
        self._fdio_manager.register(handler)

    def submit(self, engine_input: EngineInput) -> ta.Sequence[EngineOutput]:
        if self._closed:
            raise RuntimeError('runtime coordinator is closed')
        if self._fatal_error is not None:
            raise RuntimeError('runtime coordinator has failed') from self._fatal_error
        self._input_queue.append(engine_input)
        if self._processing:
            return ()

        outputs: ta.List[EngineOutput] = []
        self._processing = True
        try:
            while self._input_queue:
                current_input = self._input_queue.popleft()
                if isinstance(current_input, ApplySnapshotCommand):
                    self.configure_snapshot_runtime(current_input.snapshot)
                try:
                    output = self._engine.step(current_input, self._clock.monotonic())
                except Exception as exc:
                    # A step that raised may have applied part of a transition. Callers such as the control API contain
                    # their own failures, so this is recorded rather than left to propagate: the manager has to stop.
                    self._fatal_error = exc
                    raise
                outputs.append(output)
                for event in output.events:
                    _, failures = self._event_bus.publish('engine', event, self._clock.monotonic())
                    for failure in failures:
                        _COORDINATOR_LOG.exception(
                            'Systevisor event subscriber %s failed',
                            failure.subscription_id,
                            exc_info=failure.exception,
                        )
                for effect in output.effects:
                    try:
                        self._execute_effect(effect)
                    except Exception as exc:  # noqa: BLE001
                        self._effect_failed(effect, exc)
        finally:
            self._processing = False
        return tuple(outputs)

    def configure_snapshot_runtime(self, snapshot: ConfigSnapshot) -> None:
        self._process_manager.set_reap_unknown_children(snapshot.config.manager.reap_unknown_children)
        self._wait_handler.poke()
        self._log_manager.set_default_strip_ansi(snapshot.config.manager.strip_ansi)
        self._log_manager.set_retained_runs(snapshot.config.manager.retained_child_log_runs)
        self._event_bus.set_journal_capacity(snapshot.config.api.event_backlog)
        self._forward_signal_numbers = tuple(sorted({
            parse_signal_name(incoming)
            for unit in snapshot.config.units.values()
            for incoming in unit.signals.forward
        }))
        if self._signal_handler is not None:
            self._signal_handler.reconfigure(self._forward_signal_numbers)

    def _execute_effect(self, effect: EngineEffect) -> None:
        if isinstance(effect, SpawnProcessEffect):
            self._spawn(effect)
        elif isinstance(effect, SignalProcessEffect):
            self._process_manager.signal_effect(effect)
        elif isinstance(effect, ScheduleDeadlineEffect):
            self._deadline_handler.schedule(effect)
        elif isinstance(effect, ApplyLiveConfigEffect):
            self._log_manager.update_process(effect)
            self._process_manager.set_observe_resources(effect.run_id, effect.spec.unit.resources.observe)
        elif isinstance(effect, RunHealthProbeEffect):
            self._run_health_probe(effect)
        else:
            raise TypeError(effect)

    def _effect_failed(self, effect: EngineEffect, exc: BaseException) -> None:
        # Effects are independent: one that cannot be carried out must not strand the rest of the step, and where the
        # engine is waiting on an outcome it is told there will not be one.
        _COORDINATOR_LOG.exception('Systevisor effect %s failed', type(effect).__name__, exc_info=exc)
        message = str(exc) or type(exc).__name__
        self._event_bus.publish('runtime.effect_failed', {
            'effect': type(effect).__name__,
            'run_id': getattr(effect, 'run_id', None),
            'message': message,
        }, self._clock.monotonic())
        if isinstance(effect, SpawnProcessEffect):
            self._abandon_spawned_run(effect.run_id, message)
        elif isinstance(effect, RunHealthProbeEffect):
            self._input_queue.append(HealthProbeResultFact(
                check_id=effect.check_id,
                run_id=effect.run_id,
                success=False,
                message=message,
            ))

    def _on_deadline(self, fact: EngineInput) -> None:
        self.submit(fact)

    def _watch_process(self, state: OwnedProcessState) -> None:
        exec_error_fd = state.exec_error_fd
        if exec_error_fd is None:
            raise RuntimeError('spawned process has no exec handshake fd')

        def exec_ready(run_id: RunId = state.run_id) -> bool:
            return self._on_exec_ready(run_id)

        exec_handler = ProcessExecFdioHandler(exec_error_fd, exec_ready)
        self._exec_handlers[state.run_id] = exec_handler
        self._fdio_manager.register(exec_handler)

        if state.pidfd is not None:
            pidfd_handler = ProcessPidfdFdioHandler(
                state.pidfd,
                self._observe_process_exits,
            )
            self._pidfd_handlers[state.run_id] = pidfd_handler
            self._fdio_manager.register(pidfd_handler)
        self._wait_handler.poke()

    def _abandon_spawned_run(self, run_id: RunId, message: str) -> None:
        # The engine is told the start failed, so a child that does exist must not outlive that report: it is killed
        # and left to the ordinary exit path, which reaps it without announcing an exit the engine no longer expects.
        if self._process_manager.get_state(run_id) is not None:
            self._failed_exec_runs.add(run_id)
            try:
                self._process_manager.signal(run_id, 'KILL', SignalScope.PROCESS)
            except Exception:  # noqa: BLE001
                _COORDINATOR_LOG.exception('Systevisor could not kill abandoned run %s', run_id)
        self._input_queue.append(SpawnFailedFact(run_id, message))

    def _spawn(self, effect: SpawnProcessEffect) -> None:
        try:
            spawned = self._process_manager.spawn(effect)
        except Exception as exc:  # noqa: BLE001
            # Whatever raised, a failed spawn leaves nothing owned, so it is an ordinary start failure.
            self._input_queue.append(SpawnFailedFact(effect.run_id, str(exc) or type(exc).__name__))
            return

        # Watch the child before anything else can fail, so even an abandoned run is still reaped.
        self._watch_process(spawned.state)

        stdout_fd = self._process_manager.take_output_fd(
            effect.run_id,
            ProcessOutputChannel.STDOUT,
        )
        stderr_fd = self._process_manager.take_output_fd(
            effect.run_id,
            ProcessOutputChannel.STDERR,
        )
        try:
            output_handlers: ta.List[FdioHandler] = list(
                self._log_manager.register_process(effect, stdout_fd, stderr_fd),
            )
        except BaseException:
            for fd in {stdout_fd, stderr_fd}:
                if fd is not None:
                    os.close(fd)
            raise
        self._output_handlers[effect.run_id] = output_handlers
        for handler in output_handlers:
            self._fdio_manager.register(handler)

    def _run_health_probe(self, effect: RunHealthProbeEffect) -> None:
        started = self._health_probe_runner.start(effect, self._on_health_probe_result)
        run_id = started.command_run_id
        if run_id is None:
            return
        state = self._process_manager.get_state(run_id)
        if state is None:
            raise RuntimeError('spawned health command is not owned')
        self._watch_process(state)

    def start_internal_process(
            self,
            run_id: RunId,
            argv: ta.Sequence[str],
            purpose: OwnedProcessPurpose,
            callbacks: InternalProcessCallbacks,
    ) -> None:
        if self._closed:
            raise RuntimeError('runtime coordinator is closed')
        if run_id in self._internal_processes:
            raise RuntimeError(f'internal process is already registered: {run_id}')
        spawned = self._process_manager.spawn_internal(run_id, argv, purpose)
        self._internal_processes[run_id] = callbacks
        self._watch_process(spawned.state)

    def _on_health_probe_result(self, fact: HealthProbeResultFact) -> None:
        self.submit(fact)

    def _on_exec_ready(self, run_id: RunId) -> bool:
        result = self._process_manager.poll_exec_result(run_id)
        if result is None:
            return False
        self._handle_exec_result(result)
        pending_exit = self._pending_exits.pop(run_id, None)
        if pending_exit is not None:
            self._complete_process_exit(pending_exit)
        return True

    def _handle_exec_result(self, result: ProcessExecResult) -> None:
        if result.run_id in self._delivered_exec_results:
            return
        self._delivered_exec_results.add(result.run_id)
        exec_handler = self._exec_handlers.pop(result.run_id, None)
        if exec_handler is not None:
            exec_handler.close()
        internal = self._internal_processes.get(result.run_id)
        if internal is not None:
            internal.on_exec(result)
            return
        if self._health_probe_runner.owns_command_run(result.run_id):
            self._health_probe_runner.command_exec_result(result)
            return
        if result.run_id in self._failed_exec_runs:
            return
        if result.succeeded:
            self.submit(SpawnSucceededFact(result.run_id))
        else:
            self._failed_exec_runs.add(result.run_id)
            self.submit(SpawnFailedFact(result.run_id, result.message or 'child setup failed'))

    def _observe_process_exits(self) -> None:
        for observed in self._process_manager.poll_exits():
            if observed.run_id not in self._delivered_exec_results:
                result = self._process_manager.poll_exec_result(observed.run_id)
                if result is None:
                    self._pending_exits[observed.run_id] = observed
                    continue
                self._handle_exec_result(result)
            self._complete_process_exit(observed)
        for unknown in self._process_manager.poll_unknown_exits():
            self._event_bus.publish('runtime.unknown_child_reaped', unknown, self._clock.monotonic())

    def _complete_process_exit(self, observed: ObservedProcessExit) -> None:
        pidfd_handler = self._pidfd_handlers.pop(observed.run_id, None)
        if pidfd_handler is not None:
            pidfd_handler.close()
        self._process_manager.acknowledge_exit(observed.run_id)
        internal = self._internal_processes.pop(observed.run_id, None)
        if internal is not None:
            internal.on_exit(observed)
            self._delivered_exec_results.discard(observed.run_id)
            self._pending_exits.pop(observed.run_id, None)
            return
        if self._health_probe_runner.owns_command_run(observed.run_id):
            self._health_probe_runner.command_exit(observed)
            self._delivered_exec_results.discard(observed.run_id)
            self._pending_exits.pop(observed.run_id, None)
            return
        self._log_manager.retire_process(observed.run_id)
        if observed.run_id in self._failed_exec_runs:
            self._failed_exec_runs.remove(observed.run_id)
        else:
            self.submit(ProcessExitedFact(observed.run_id, observed.return_code))
        self._delivered_exec_results.discard(observed.run_id)
        self._pending_exits.pop(observed.run_id, None)

    def _on_signal(self, received: ReceivedSignal) -> None:
        if received.signal_number == signal.SIGCHLD:
            self._observe_process_exits()
        elif received.signal_number in {signal.SIGTERM, signal.SIGINT, signal.SIGQUIT}:
            self.submit(ShutdownCommand())
        elif received.signal_number == signal.SIGHUP:
            self._event_bus.publish('runtime.reload_requested', received, self._clock.monotonic())
        else:
            self._event_bus.publish('runtime.signal', received, self._clock.monotonic())
            self.submit(ForwardSignalCommand(
                normalize_signal_name(signal.Signals(received.signal_number).name),
            ))

    def poll(self, timeout: ta.Optional[float] = None) -> None:
        self._fdio_manager.poll(timeout=timeout)
        for run_id in tuple(self._output_handlers):
            if all(handler.closed for handler in self._output_handlers[run_id]):
                del self._output_handlers[run_id]

    def snapshot_output_fds(self) -> ta.Sequence[RuntimeOutputFd]:
        output_fds: ta.List[RuntimeOutputFd] = []
        for handlers in self._output_handlers.values():
            for handler in handlers:
                if isinstance(handler, ProcessOutputFdioHandler) and not handler.closed:
                    output_fds.append(RuntimeOutputFd(
                        run_id=handler.run_id,
                        stream=handler.stream,
                        fd=handler.fd(),
                    ))
        return tuple(sorted(output_fds, key=lambda item: (int(item.run_id), item.stream.value)))

    def handoff_issues(self) -> ta.Sequence[str]:
        issues = list(self._process_manager.handoff_issues())
        if self._processing or self._input_queue:
            issues.append('the reconciliation input queue is not empty')
        if self._exec_handlers or self._pending_exits:
            issues.append('a process exec or exit transition is in flight')
        if self._internal_processes:
            issues.append('an internal process is in flight')
        if self._health_probe_runner.has_active_checks():
            issues.append('a health probe is in flight')
        return tuple(issues)

    def rehydrate_process_runtime(
            self,
            output_fds: ta.Iterable[RuntimeOutputFd],
    ) -> None:
        if self._exec_handlers or self._pidfd_handlers or self._output_handlers:
            raise RuntimeError('runtime process handlers can only be rehydrated before use')
        states = self._process_manager.snapshot_states()
        run_ids = {state.run_id for state in states}
        self._delivered_exec_results.update(run_ids)
        seen_outputs: ta.Set[ta.Tuple[RunId, LogStream]] = set()
        for output in output_fds:
            key = (output.run_id, output.stream)
            if output.run_id not in run_ids and not self._log_manager.has_channel(output.run_id, output.stream):
                raise RuntimeError(f'output descriptor belongs to an unknown run: {output.run_id}')
            if key in seen_outputs:
                raise RuntimeError(f'duplicate output descriptor: {output.run_id}:{output.stream.value}')
            seen_outputs.add(key)
            handler = self._log_manager.attach_rehydrated_output(
                output.run_id,
                output.stream,
                output.fd,
            )
            self._output_handlers.setdefault(output.run_id, []).append(handler)
            self._fdio_manager.register(handler)
        for state in states:
            if state.pidfd is not None:
                pidfd_handler = ProcessPidfdFdioHandler(state.pidfd, self._observe_process_exits)
                self._pidfd_handlers[state.run_id] = pidfd_handler
                self._fdio_manager.register(pidfd_handler)
        for instance in self._engine.state.instances.values():
            if (
                    instance.deadline_id is not None and
                    instance.deadline_kind is not None and
                    instance.deadline_at is not None
            ):
                self._deadline_handler.schedule(ScheduleDeadlineEffect(
                    deadline_id=instance.deadline_id,
                    deadline_at=instance.deadline_at,
                    kind=instance.deadline_kind,
                    instance_id=instance.instance_id,
                    run_id=instance.run_id,
                ))
            for health in instance.health.values():
                if health.in_flight_check_id is not None:
                    raise RuntimeError('cannot rehydrate an in-flight health check')
                if health.scheduled_deadline_id is not None and health.next_check_at is not None:
                    self._deadline_handler.schedule(ScheduleDeadlineEffect(
                        deadline_id=health.scheduled_deadline_id,
                        deadline_at=health.next_check_at,
                        kind=DeadlineKind.HEALTH_PROBE,
                        instance_id=instance.instance_id,
                        run_id=instance.run_id,
                    ))
        self._wait_handler.poke()

    def handoff_blockers(self) -> ta.Sequence[str]:
        issues: ta.List[str] = []
        if self._processing or self._input_queue:
            issues.append('the reconciliation input queue is not empty')
        if self._exec_handlers or self._pending_exits:
            issues.append('a process exec or exit transition is in flight')
        if self._internal_processes:
            issues.append('an internal process is in flight')
        return tuple(issues)

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        outputs: ta.List[ta.Dict[str, ta.Any]] = []
        for output in self.snapshot_output_fds():
            fd_key = f'output:{int(output.run_id)}:{output.stream.value}'
            ctx.fds.register(
                fd_key,
                output.fd,
                kind='output_pipe',
                meta={'run_id': int(output.run_id), 'stream': output.stream.value},
            )
            outputs.append({
                'run_id': int(output.run_id),
                'stream': output.stream.value,
                'fd_key': fd_key,
            })
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=True,
            data={'outputs': outputs},
        )

    def handoff_validate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if section is None:
            raise HandoffSectionError('missing coordinator handoff section')
        outputs = section.data.get('outputs')
        if not isinstance(outputs, ta.Sequence) or isinstance(outputs, (str, bytes)):
            raise HandoffSectionError('coordinator handoff outputs must be a list')
        for item in outputs:
            if not isinstance(item, ta.Mapping):
                raise HandoffSectionError('coordinator output entry must be a mapping')
            ctx.fds.require(str(item.get('fd_key')), kind='output_pipe')

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        self.handoff_validate(section, ctx)
        if section is None:
            raise HandoffSectionError('missing coordinator handoff section')
        snapshot: ta.Optional[ConfigSnapshot] = ctx.shared.get('config_snapshot')
        if snapshot is not None:
            self.configure_snapshot_runtime(snapshot)
        live_by_run = {state.run_id: state for state in self._process_manager.snapshot_states()}
        output_fds: ta.List[RuntimeOutputFd] = []
        for item in section.data['outputs']:
            run_id = RunId(int(item['run_id']))
            stream = LogStream(str(item['stream']))
            fd = ctx.fds.require(str(item['fd_key']), kind='output_pipe').fd
            if not self._log_manager.has_channel(run_id, stream):
                # Ensure channel exists even if optional logs sidecar was dropped or this is a retired draining pipe.
                proc = live_by_run.get(run_id)
                if proc is not None and snapshot is not None and proc.instance_id in snapshot.instances:
                    unit = snapshot.instances[proc.instance_id].unit
                    cfg = unit.stdio.stdout if stream is LogStream.STDOUT else unit.stdio.stderr
                    self._log_manager.ensure_channel_for_rehydrated_output(
                        run_id,
                        proc.instance_id,
                        stream,
                        cfg,
                        retired=False,
                    )
                else:
                    self._log_manager.ensure_channel_for_rehydrated_output(
                        run_id,
                        InstanceId(f'retired:{int(run_id)}'),
                        stream,
                        OutputConfig(mode=OutputMode.CAPTURE),
                        retired=True,
                    )
            output_fds.append(RuntimeOutputFd(run_id=run_id, stream=stream, fd=fd))
        self.rehydrate_process_runtime(output_fds)

    def handoff_unquiesce(self) -> None:
        output = self._engine.rearm_health_after_resume(self._clock.monotonic())
        for effect in output.effects:
            self._execute_effect(effect)

    def handoff_post_resume(self, ctx: HandoffRestoreContext) -> None:
        # Re-arm fresh health probe deadlines now that live runs and output channels are reattached.
        output = self._engine.rearm_health_after_resume(self._clock.monotonic())
        for effect in output.effects:
            self._execute_effect(effect)

    def close(self) -> None:
        if self._closed:
            return
        if self._signal_handler is not None:
            self._signal_handler.close()
            self._signal_handler = None
        for exec_handler in self._exec_handlers.values():
            exec_handler.close()
        for pidfd_handler in self._pidfd_handlers.values():
            pidfd_handler.close()
        for handlers in self._output_handlers.values():
            for output_handler in handlers:
                output_handler.close()
        self._deadline_handler.close()
        self._wait_handler.close()
        self._health_probe_runner.close()
        self._log_manager.close()
        self._closed = True


_COORDINATOR_HANDOFF_SUBPROCESS_RUN_START = -2_000_000_000


class RuntimeHandoffSubprocessRunner(HandoffSubprocessRunner):
    """Bridges the selfupdate package's HandoffSubprocessRunner SPI to RuntimeCoordinator's owned process reactor."""

    def __init__(
            self,
            coordinator: RuntimeCoordinator,
            process_manager: ProcessManager,
    ) -> None:
        super().__init__()

        self._coordinator = coordinator
        self._process_manager = process_manager
        self._next_run_id = _COORDINATOR_HANDOFF_SUBPROCESS_RUN_START
        self._exec_errors: ta.Dict[RunId, str] = {}

    def spawn(
            self,
            argv: ta.Sequence[str],
            on_exit: ta.Callable[[HandoffSubprocessExit], None],
    ) -> int:
        run_id = RunId(self._next_run_id)
        self._next_run_id -= 1

        def on_exec(result: ProcessExecResult) -> None:
            if not result.succeeded:
                self._exec_errors[run_id] = result.message or 'subprocess exec failed'

        def on_observed_exit(observed: ObservedProcessExit) -> None:
            exec_error = self._exec_errors.pop(run_id, None)
            on_exit(HandoffSubprocessExit(
                run_id=int(run_id),
                return_code=observed.return_code,
                exec_error=exec_error,
            ))

        self._coordinator.start_internal_process(
            run_id,
            argv,
            OwnedProcessPurpose.SELF_UPDATE_PROBE,
            InternalProcessCallbacks(on_exec, on_observed_exit),
        )
        return int(run_id)

    def kill(self, run_id: int) -> None:
        self._process_manager.signal(RunId(run_id), 'KILL', SignalScope.PROCESS)
