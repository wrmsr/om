# @om-lite
# ruff: noqa: UP006 UP007 UP045
import argparse
import os
import os.path
import sys
import typing as ta

from omcore.io.fdio.pollers import FdioPoller
from omcore.logs.modules import get_module_logger

from ..configs.compiling import ConfigCompiler
from ..configs.compiling import ConfigCompileResult
from ..configs.compiling import DefaultConfigCompiler
from ..configs.models import UnitKind
from ..control.configs import ConfigController
from ..control.configs import ConfigControllerResult
from ..control.inject import ControlBootstrapConfig
from ..control.jsoncodec import JsonCodec
from ..control.plane import ControlPlane
from ..control.service import ControlService
from ..core.engine import Engine
from ..core.inputs import ShutdownCommand
from ..core.state import EngineState
from ..core.states import CollectionStatus
from ..handoff.spi import HandoffEnvelope
from ..handoff.spi import HandoffFdTable
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffParticipants
from ..handoff.spi import HandoffRestoreContext
from ..platforms.runtime import ManagerRuntime
from ..resources.runtime import ResourceObserver
from ..resources.sockets import InheritedSocketRegistry
from ..runtime.coordinator import RuntimeCoordinator
from ..runtime.emergencies import EmergencyStop
from ..runtime.processes import ProcessManager
from ..scheduling.runtime import Scheduler
from ..selfupdate.envelope import cleanup_handoff_workspace
from ..selfupdate.envelope import load_handoff_envelope
from ..selfupdate.envelope import read_handoff_json
from ..selfupdate.envelope import unblock_all_signals
from ..selfupdate.manager import SelfUpdateManager
from ..selfupdate.models import SelfUpdateError
from ..selfupdate.probe import run_self_update_probe
from ..selfupdate.restore import resume_handoff
from ..selfupdate.restore import rollback_handoff
from ..utils.clocks import SystemClock
from ..utils.identities import CollectionName
from .inject import create_app_injector


##


_APP_SERVER_LOG = get_module_logger(globals())

APP_EXIT_STARTUP_FAILED = 2
APP_EXIT_RUNTIME_FAILED = 70  # sysexits EX_SOFTWARE


def app_write_fd(fd: int, data: bytes) -> None:
    offset = 0
    while offset < len(data):
        offset += os.write(fd, data[offset:])


def app_print_json(value: ta.Any, codec: JsonCodec, fd: int = 1) -> None:
    app_write_fd(fd, codec.dumps(value, pretty=True))


class ServerContext:
    def __init__(self, args: argparse.Namespace) -> None:
        super().__init__()

        # Resolve CLI paths to absolute paths before ManagerRuntime.setup() can os.chdir on daemonize.
        abs_paths = tuple(os.path.abspath(path) for path in args.config)
        abs_state_dir = None if args.state_directory is None else os.path.abspath(args.state_directory)
        bootstrap = ControlBootstrapConfig(
            paths=abs_paths,
            recursive=args.recursive,
            state_directory=abs_state_dir,
        )
        self._injector = create_app_injector(bootstrap)
        self._state_directory = abs_state_dir
        self.codec = self._injector.provide(JsonCodec)
        self.coordinator: ta.Optional[RuntimeCoordinator] = None
        self.controller: ta.Optional[ConfigController] = None
        self.control: ta.Optional[ControlService] = None
        self.control_plane: ta.Optional[ControlPlane] = None
        self.poller: ta.Optional[FdioPoller] = None
        self.manager_runtime: ta.Optional[ManagerRuntime] = None
        self.scheduler: ta.Optional[Scheduler] = None
        self.resource_observer: ta.Optional[ResourceObserver] = None
        self.inherited_sockets: ta.Optional[InheritedSocketRegistry] = None
        self.self_update: ta.Optional[SelfUpdateManager] = None

    def compile(self) -> ConfigCompileResult:
        bootstrap = self._injector.provide(ControlBootstrapConfig)
        return self._injector.provide(ConfigCompiler).compile(
            bootstrap.paths,
            recursive=bootstrap.recursive,
        )

    def start(
            self,
            compiled: ConfigCompileResult,
            startup_collection: ta.Optional[CollectionName] = None,
    ) -> ConfigControllerResult:
        if compiled.snapshot is not None:
            self.inherited_sockets = self._injector.provide(InheritedSocketRegistry)
            manager_runtime = self._injector.provide(ManagerRuntime)
            manager_runtime.setup(compiled.snapshot.config.manager)
            self.manager_runtime = manager_runtime

        coordinator = self._injector.provide(RuntimeCoordinator)
        if compiled.snapshot is not None:
            coordinator.log_manager.configure_manager(compiled.snapshot.config.manager, cleanup=True)
        controller = self._injector.provide(ConfigController)
        self.coordinator = coordinator
        self.controller = controller
        self.poller = self._injector.provide(FdioPoller)
        if compiled.snapshot is not None:
            self.control = self._injector.provide(ControlService)
            self.scheduler = self._injector.provide(Scheduler)
            self.scheduler.set_state_directory_override(self._state_directory)
            self.resource_observer = self._injector.provide(ResourceObserver)
            self.self_update = self._injector.provide(SelfUpdateManager)
            self.self_update.set_state_directory_override(self._state_directory)
            self.self_update.configure_mode(
                'run' if startup_collection is not None else 'serve',
                None if startup_collection is None else str(startup_collection),
                os.path.realpath(sys.argv[0]),
            )
            self.control_plane = self._injector.provide(ControlPlane)
            coordinator.engine.state.startup_collection = startup_collection

            # Before the configuration is applied, because applying it spawns. A signal that arrives while the first
            # children are being started then waits in the handler for the first poll and is acted on rather than
            # meeting its default disposition and killing the manager under them.
            controller.install_signal_reload()
            coordinator.install_signal_handler()
        result = controller.apply_compiled(compiled, initial=True)
        if result.attempt.applied:
            ta.cast(ManagerRuntime, self.manager_runtime).ready()
        return result

    def resume(
            self,
            envelope: HandoffEnvelope,
            *,
            rollback: bool = False,
            completion_error: ta.Optional[str] = None,
    ) -> None:
        self.inherited_sockets = self._injector.provide(InheritedSocketRegistry)
        self.manager_runtime = self._injector.provide(ManagerRuntime)
        self.coordinator = self._injector.provide(RuntimeCoordinator)
        self.controller = self._injector.provide(ConfigController)
        self.poller = self._injector.provide(FdioPoller)
        self.control = self._injector.provide(ControlService)
        self.scheduler = self._injector.provide(Scheduler)
        self.scheduler.set_state_directory_override(self._state_directory)
        self.resource_observer = self._injector.provide(ResourceObserver)
        self.self_update = self._injector.provide(SelfUpdateManager)
        self.self_update.set_state_directory_override(self._state_directory)
        self.self_update.configure_mode(
            envelope.mode,
            envelope.startup_collection,
            os.path.realpath(sys.argv[0]),
        )
        self.control_plane = self._injector.provide(ControlPlane)

        participants = self._injector.provide(HandoffParticipants)
        resume_handoff(
            envelope,
            participants,
            os.path.realpath(sys.argv[0]),
            rollback=rollback,
            completion_error=completion_error,
        )
        self.controller.install_signal_reload()
        self.coordinator.install_signal_handler()
        # The previous image blocked every signal before exec so none could arrive before this point.
        unblock_all_signals()
        self.manager_runtime.ready()
        if completion_error is None:
            self.self_update.complete_resume(envelope.operation_id, envelope.target_digest)
        else:
            self.self_update.fail_resume(envelope.operation_id, completion_error)

    def owns_processes(self) -> bool:
        return self.coordinator is not None and self._injector.provide(ProcessManager).has_processes()

    def note_stopping(self) -> None:
        if self.manager_runtime is not None:
            self.manager_runtime.stopping()

    def _stop_owned_processes(self) -> None:
        if self.coordinator is None:
            return
        try:
            self._injector.provide(EmergencyStop).run()
        except Exception:  # noqa: BLE001
            _APP_SERVER_LOG.exception('Systevisor could not stop its remaining processes')

    def close(self) -> None:
        self._stop_owned_processes()
        if self.self_update is not None:
            self.self_update.close()
        if self.resource_observer is not None:
            self.resource_observer.close()
        if self.scheduler is not None:
            self.scheduler.close()
        if self.control_plane is not None:
            self.control_plane.close()
        if self.control is not None:
            self.control.close()
        if self.controller is not None:
            self.controller.close()
        if self.coordinator is not None:
            self.coordinator.close()
        if self.poller is not None:
            self.poller.close()
        if self.manager_runtime is not None:
            self.manager_runtime.close()
        if self.inherited_sockets is not None:
            self.inherited_sockets.close()


def collection_exit_code(
        state: EngineState,
        collection_name: CollectionName,
) -> ta.Optional[int]:
    """The exit code of a foreground collection which has run its course, or none while it should keep running."""

    collection = state.collections.get(collection_name)
    collection_config = (
        None if state.snapshot is None else
        state.snapshot.config.collections.get(collection_name)
    )
    if collection is None or collection_config is None:
        return 2
    if collection.status is CollectionStatus.FAILED:
        return 1
    if collection.status is CollectionStatus.INACTIVE:
        return 0
    if collection.status is CollectionStatus.READY and all(
            state.snapshot is not None and
            state.snapshot.config.units[unit_name].kind is UnitKind.ONESHOT
            for unit_name in collection_config.units
    ):
        return 0
    if collection.status is CollectionStatus.DEGRADED and all(
            instance.run_id is None
            for instance in state.instances.values()
            if instance.unit_name in collection_config.units
    ):
        return 1
    return None


def supervise_loop(
        context: ServerContext,
        collection_name: ta.Optional[CollectionName] = None,
) -> int:
    coordinator = ta.cast(RuntimeCoordinator, context.coordinator)
    self_update = ta.cast(SelfUpdateManager, context.self_update)

    exit_code = 0
    shutdown_requested = False
    stopping_noted = False
    while True:
        coordinator.poll()
        if (fatal_error := coordinator.fatal_error) is not None:
            raise fatal_error

        if self_update.ready_to_exec():
            try:
                self_update.execute_prepared()
            except SelfUpdateError:
                pass

        state = coordinator.engine.state
        if collection_name is not None and not state.shutting_down and not shutdown_requested:
            code = collection_exit_code(state, collection_name)
            if code is not None:
                exit_code = code
                shutdown_requested = True
                coordinator.submit(ShutdownCommand())
        if state.shutting_down and not stopping_noted:
            context.note_stopping()
            stopping_noted = True
        if state.shutting_down and all(instance.run_id is None for instance in state.instances.values()):
            return exit_code


def report_failure(
        codec: JsonCodec,
        exc: BaseException,
        *,
        supervising: bool,
) -> int:
    _APP_SERVER_LOG.exception(
        'Systevisor failed %s',
        'while supervising' if supervising else 'during startup',
        exc_info=exc,
    )
    app_print_json({
        'error': 'runtime_failed' if supervising else 'startup_failed',
        'message': f'{type(exc).__name__}: {exc}',
    }, codec, 2)
    return APP_EXIT_RUNTIME_FAILED if supervising else APP_EXIT_STARTUP_FAILED


def run_serve(args: argparse.Namespace) -> int:
    context = ServerContext(args)
    supervising = False
    try:
        result = context.start(context.compile())
        if not result.attempt.applied or result.snapshot is None:
            app_print_json(result.attempt, context.codec, 2)
            return APP_EXIT_STARTUP_FAILED
        supervising = True
        return supervise_loop(context)
    except Exception as exc:  # noqa: BLE001
        return report_failure(context.codec, exc, supervising=supervising)
    finally:
        context.close()


def run_collection(args: argparse.Namespace) -> int:
    context = ServerContext(args)
    collection_name = CollectionName(args.collection)
    supervising = False
    try:
        result = context.start(context.compile(), collection_name)
        if not result.attempt.applied or result.snapshot is None:
            app_print_json(result.attempt, context.codec, 2)
            return APP_EXIT_STARTUP_FAILED
        coordinator = ta.cast(RuntimeCoordinator, context.coordinator)
        if (
                collection_name not in result.snapshot.config.collections or
                collection_name not in coordinator.engine.state.collections
        ):
            app_print_json({
                'error': 'unknown_collection',
                'collection': collection_name,
            }, context.codec, 2)
            return APP_EXIT_STARTUP_FAILED
        supervising = True
        return supervise_loop(context, collection_name)
    except Exception as exc:  # noqa: BLE001
        return report_failure(context.codec, exc, supervising=supervising)
    finally:
        context.close()


def stop_handed_off_processes(envelope: HandoffEnvelope) -> None:
    try:
        ctx = HandoffRestoreContext(envelope=envelope, fds=HandoffFdTable(envelope.fds))
        cfg_sec = envelope.sections.get('config')
        if cfg_sec is None:
            return
        raw_cfg = cfg_sec.data.get('raw_config')
        if not isinstance(raw_cfg, ta.Mapping):
            return
        compiled = DefaultConfigCompiler().compile_raw(raw_cfg)
        if compiled.snapshot is None:
            return
        ctx.shared['config_snapshot'] = compiled.snapshot
        engine = Engine()
        engine.handoff_rehydrate(envelope.sections.get('engine'), ctx)
        process_manager = ProcessManager(engine=engine)
        process_manager.handoff_rehydrate(envelope.sections.get('processes'), ctx)
        EmergencyStop(process_manager, SystemClock()).run()
    except Exception:  # noqa: BLE001
        _APP_SERVER_LOG.exception('Systevisor could not stop the processes it was handed')


def run_resume(args: argparse.Namespace, *, rollback: bool = False) -> int:
    context: ta.Optional[ServerContext] = None
    envelope: ta.Optional[HandoffEnvelope] = None
    try:
        try:
            envelope = load_handoff_envelope(args.manifest)
            completion_error: ta.Optional[str] = None
            if rollback:
                error_obj = read_handoff_json(args.error_file)
                if not isinstance(error_obj, dict) or not isinstance(error_obj.get('message'), str):
                    raise ValueError('invalid self-update rollback error document')
                completion_error = error_obj['message']
            cfg_sec = envelope.sections.get('config')
            cfg_data: ta.Mapping[str, ta.Any] = cfg_sec.data if cfg_sec is not None else {}
            context_args = argparse.Namespace(
                config=list(cfg_data.get('paths', ())),
                recursive=bool(cfg_data.get('recursive', False)),
                state_directory=cfg_data.get('state_directory'),
            )
            context = ServerContext(context_args)
            context.resume(envelope, rollback=rollback, completion_error=completion_error)
            cleanup_handoff_workspace(envelope.workspace_dir)
        except Exception as exc:  # noqa: BLE001
            error = 'self_update_rollback_failed' if rollback else 'self_update_resume_failed'
            message = f'{type(exc).__name__}: {exc}'
            if not rollback and envelope is not None:
                try:
                    rollback_handoff(envelope, args.manifest, message)
                except Exception as rollback_exc:  # noqa: BLE001
                    error = 'self_update_rollback_failed'
                    message = (
                        f'{message}; rollback exec failed: '
                        f'{type(rollback_exc).__name__}: {rollback_exc}'
                    )
            app_print_json({
                'error': error,
                'message': message,
            }, JsonCodec(), 2)
            if envelope is not None and (context is None or not context.owns_processes()):
                stop_handed_off_processes(envelope)
            return APP_EXIT_STARTUP_FAILED

        try:
            return supervise_loop(
                context,
                None if envelope.startup_collection is None else CollectionName(envelope.startup_collection),
            )
        except Exception as exc:  # noqa: BLE001
            return report_failure(context.codec, exc, supervising=True)
    finally:
        if context is not None:
            context.close()


def run_probe(
        args: argparse.Namespace,
        parse_argv: ta.Callable[[ta.Sequence[str]], ta.Any],
) -> int:
    probe_contexts: ta.List[ServerContext] = []

    def provide_participants(_envelope: HandoffEnvelope) -> ta.Iterable[HandoffParticipant]:
        probe_ctx = ServerContext(argparse.Namespace(
            config=[],
            recursive=False,
            state_directory=None,
        ))
        probe_ctx.poller = probe_ctx._injector.provide(FdioPoller)  # noqa: SLF001
        probe_contexts.append(probe_ctx)
        return probe_ctx._injector.provide(HandoffParticipants)  # noqa: SLF001

    try:
        return run_self_update_probe(
            args.request,
            args.result,
            os.path.realpath(sys.argv[0]),
            provide_participants,
            parse_argv=parse_argv,
        )
    finally:
        for probe_ctx in probe_contexts:
            probe_ctx.close()
