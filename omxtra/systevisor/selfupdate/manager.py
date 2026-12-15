# @om-lite
# ruff: noqa: UP006 UP007 UP037 UP045
import dataclasses as dc
import os
import os.path
import stat
import sys
import tempfile
import typing as ta
import uuid

from omcore.io.fdio.handlers import FdioHandler
from omcore.io.fdio.manager import FdioManager
from omcore.logs.modules import get_module_logger

from ..configs.models import SelfUpdateConfig
from ..configs.participants import ConfigParticipant
from ..configs.participants import ConfigPreparedChange
from ..configs.snapshots import ConfigSnapshot
from ..handoff.inject import HandoffParticipantsProvider
from ..handoff.spi import HANDOFF_PROTOCOL_VERSION
from ..handoff.spi import HandoffEnvelope
from ..handoff.spi import HandoffEventSink
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffOperationSink
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffSection
from ..handoff.spi import HandoffSubprocessExit
from ..handoff.spi import HandoffSubprocessRunner
from ..utils.clocks import Clock
from .envelope import cleanup_handoff_workspace
from .envelope import probe_result_from_obj
from .envelope import read_handoff_json
from .envelope import self_update_is_amalgamated_source
from .envelope import self_update_resume_argv
from .envelope import self_update_source_sha256
from .envelope import stamp_fd_records
from .envelope import write_handoff_envelope
from .models import SelfUpdateError
from .models import SelfUpdateExecBackend
from .models import SelfUpdatePhase
from .models import SelfUpdateProbeResult
from .models import SelfUpdateState
from .probe import ordered_handoff_participants
from .restore import exec_handoff


##


_SELF_UPDATE_MANAGER_LOG = get_module_logger(globals())

_SELF_UPDATE_QUIESCE_POLL_SECS = .02


class SelfUpdateConfigPreparedChange(ConfigPreparedChange):
    def __init__(
            self,
            manager: 'SelfUpdateManager',
            config: SelfUpdateConfig,
            state_directory: ta.Optional[str],
    ) -> None:
        super().__init__()

        self._manager = manager
        self._config = config
        self._state_directory = state_directory

    def commit(self) -> None:
        self._manager._apply_config(self._config, self._state_directory)  # noqa: SLF001

    def rollback(self) -> None:
        pass


@dc.dataclass()
class SelfUpdateRequest:
    handoff_id: str
    operation_id: str
    target_image: str
    target_digest: str
    workspace: str
    probe_request_path: str
    probe_result_path: str
    manifest_path: str
    probe_run_id: int
    requested_at: float
    probe_deadline_at: ta.Optional[float] = None
    quiesce_deadline_at: ta.Optional[float] = None
    poll_deadline_at: ta.Optional[float] = None
    grace_deadline_at: ta.Optional[float] = None
    quiesced: bool = False
    exec_ready: bool = False
    probe_exec_error: ta.Optional[str] = None


class SelfUpdateManager(FdioHandler, ConfigParticipant):
    """
    Orchestrates decentralized self-update handoffs without importing any subsystem internals.

    Phases: IDLE -> PROBING -> QUIESCING -> PREPARED -> EXECUTING.
    """

    def __init__(
            self,
            participants_provider: HandoffParticipantsProvider,
            subprocess_runner: HandoffSubprocessRunner,
            operation_sink: HandoffOperationSink,
            event_sink: HandoffEventSink,
            clock: Clock,
            fdio_manager: FdioManager,
            exec_backend: SelfUpdateExecBackend,
    ) -> None:
        super().__init__()

        self._participants_provider = participants_provider
        self._subprocess_runner = subprocess_runner
        self._operation_sink = operation_sink
        self._event_sink = event_sink
        self._clock = clock
        self._exec_backend = exec_backend

        self._config = SelfUpdateConfig()
        self._config_applied = False
        self._config_state_directory: ta.Optional[str] = None
        self._state_directory_override: ta.Optional[str] = None

        self._phase = SelfUpdatePhase.IDLE
        self._request: ta.Optional[SelfUpdateRequest] = None
        self._message: ta.Optional[str] = None
        self._mode = 'serve'
        self._startup_collection: ta.Optional[str] = None
        self._running_source_path = os.path.realpath(sys.argv[0])
        self._closed = False
        fdio_manager.register(self)

    @property
    def config_order(self) -> int:
        return 80

    def prepare(self, snapshot: ConfigSnapshot) -> ConfigPreparedChange:
        if self._phase in {
                SelfUpdatePhase.PROBING,
                SelfUpdatePhase.QUIESCING,
                SelfUpdatePhase.PREPARED,
                SelfUpdatePhase.EXECUTING,
        }:
            raise SelfUpdateError('configuration cannot change while self-update is in progress')
        return SelfUpdateConfigPreparedChange(
            self,
            snapshot.config.manager.self_update,
            snapshot.config.manager.state_directory,
        )

    def _apply_config(self, config: SelfUpdateConfig, state_directory: ta.Optional[str]) -> None:
        self._config = config
        self._config_applied = True
        self._config_state_directory = state_directory

    def set_state_directory_override(self, state_directory: ta.Optional[str]) -> None:
        self._state_directory_override = state_directory

    def configure_mode(
            self,
            mode: str,
            startup_collection: ta.Optional[str],
            running_source_path: ta.Optional[str] = None,
    ) -> None:
        if mode not in {'serve', 'run'}:
            raise ValueError(mode)
        if self._request is not None:
            raise RuntimeError('self-update mode cannot change during an update')
        self._mode = mode
        self._startup_collection = startup_collection
        if running_source_path is not None:
            self._running_source_path = os.path.realpath(running_source_path)

    @property
    def state(self) -> SelfUpdateState:
        req = self._request
        deadline: ta.Optional[float] = None
        if req is not None:
            if self._phase is SelfUpdatePhase.PROBING:
                deadline = req.probe_deadline_at
            elif self._phase is SelfUpdatePhase.QUIESCING:
                deadline = req.quiesce_deadline_at
            elif self._phase is SelfUpdatePhase.PREPARED:
                deadline = req.grace_deadline_at
        return SelfUpdateState(
            state_schema_version=2,
            phase=self._phase,
            operation_id=None if req is None else req.operation_id,
            source_path=None if req is None else req.target_image,
            source_sha256=None if req is None else req.target_digest,
            requested_at=None if req is None else req.requested_at,
            probe_run_id=None if req is None else req.probe_run_id,
            deadline_at=deadline,
            message=self._message,
        )

    def fd(self) -> int:
        return -1

    @property
    def closed(self) -> bool:
        return self._closed

    def next_deadline(self) -> ta.Optional[float]:
        req = self._request
        if self._closed or req is None:
            return None
        if self._phase is SelfUpdatePhase.PROBING:
            return req.probe_deadline_at
        if self._phase is SelfUpdatePhase.QUIESCING:
            return req.poll_deadline_at
        if self._phase is SelfUpdatePhase.PREPARED:
            return req.grace_deadline_at
        return None

    def on_error(self, exc: ta.Optional[BaseException] = None) -> None:
        _SELF_UPDATE_MANAGER_LOG.exception('Unhandled self-update timer error', exc_info=exc)
        if self._phase in {SelfUpdatePhase.PROBING, SelfUpdatePhase.QUIESCING, SelfUpdatePhase.PREPARED}:
            self._fail(f'self-update internal error: {type(exc).__name__}: {exc}')

    def _effective_state_directory(self) -> ta.Optional[str]:
        if self._state_directory_override is not None:
            return self._state_directory_override
        return self._config_state_directory

    def _new_workspace(self) -> str:
        state_dir = self._effective_state_directory()
        if state_dir is not None:
            os.makedirs(state_dir, mode=0o700, exist_ok=True)
        return tempfile.mkdtemp(prefix='systevisor-self-update-', dir=state_dir)

    def _participants(self) -> ta.Tuple[HandoffParticipant, ...]:
        return ordered_handoff_participants(self._participants_provider())

    def _collect_blockers(self) -> ta.Tuple[str, ...]:
        blockers: ta.List[str] = []
        for participant in self._participants():
            blockers.extend(participant.handoff_blockers())
        return tuple(blockers)

    def _quiesce_all(self) -> None:
        req = self._request
        if req is None or req.quiesced:
            return
        req.quiesced = True
        for participant in self._participants():
            participant.handoff_quiesce()

    def _unquiesce_all(self) -> None:
        req = self._request
        if req is None or not req.quiesced:
            return
        req.quiesced = False
        for participant in reversed(self._participants()):
            try:
                participant.handoff_unquiesce()
            except Exception:  # noqa: BLE001
                _SELF_UPDATE_MANAGER_LOG.exception(
                    'Participant %r failed during handoff_unquiesce',
                    participant.handoff_section,
                )

    def _build_envelope(
            self,
            req: SelfUpdateRequest,
            *,
            probe: bool,
    ) -> HandoffEnvelope:
        try:
            source_stat = os.stat(self._running_source_path)
        except OSError as exc:
            raise SelfUpdateError(f'cannot inspect running source: {exc}') from exc
        if not stat.S_ISREG(source_stat.st_mode):
            raise SelfUpdateError('running source is not a regular file')
        source_digest = self_update_source_sha256(self._running_source_path)

        export_ctx = HandoffExportContext(
            handoff_id=req.handoff_id,
            mode=self._mode,
            startup_collection=self._startup_collection,
            workspace_dir=req.workspace,
            probe=probe,
        )
        sections: ta.Dict[str, HandoffSection] = {}
        for participant in self._participants():
            section = participant.handoff_export(export_ctx)
            if section is not None:
                if section.name != participant.handoff_section:
                    raise SelfUpdateError(
                        f'participant {participant.handoff_section!r} exported mismatched section {section.name!r}',
                    )
                sections[section.name] = section

        stamped_fds = stamp_fd_records(export_ctx.fds.records())
        return HandoffEnvelope(
            protocol_version=HANDOFF_PROTOCOL_VERSION,
            handoff_id=req.handoff_id,
            operation_id=req.operation_id,
            manager_pid=os.getpid(),
            created_at=self._clock.monotonic(),
            mode=self._mode,
            startup_collection=self._startup_collection,
            source_image=self._running_source_path,
            source_digest=source_digest,
            target_image=req.target_image,
            target_digest=req.target_digest,
            workspace_dir=req.workspace,
            probe=probe,
            resume_argv=self_update_resume_argv(req.manifest_path),
            fds=stamped_fds,
            sections=sections,
        )

    def request(self, source_path: str) -> str:
        operation_id = self._operation_sink.create_operation('manager.self_update', source_path)
        if self._closed:
            self._operation_sink.finish_operation(
                operation_id,
                'rejected',
                message='self-update manager is closed',
            )
            return operation_id
        if self._phase not in {SelfUpdatePhase.IDLE, SelfUpdatePhase.FAILED}:
            self._operation_sink.finish_operation(
                operation_id,
                'rejected',
                message='another self-update is already active',
            )
            return operation_id
        if not self._config_applied:
            self._operation_sink.finish_operation(
                operation_id,
                'rejected',
                message='no active configuration is available',
            )
            return operation_id
        if not self._config.enabled:
            self._operation_sink.finish_operation(
                operation_id,
                'rejected',
                message='self-update is disabled by configuration',
            )
            return operation_id
        if not os.path.isabs(source_path):
            self._operation_sink.finish_operation(
                operation_id,
                'rejected',
                message='self-update source path must be absolute',
            )
            return operation_id

        canonical_target = os.path.realpath(source_path)
        try:
            if not self_update_is_amalgamated_source(self._running_source_path):
                raise SelfUpdateError('the running program is not a self-contained amalgamated artifact')
            if not self_update_is_amalgamated_source(canonical_target):
                raise SelfUpdateError('candidate source is not a self-contained amalgamated artifact')
            target_stat = os.stat(canonical_target)
            if not stat.S_ISREG(target_stat.st_mode):
                raise SelfUpdateError('candidate source is not a regular file')
            target_digest = self_update_source_sha256(canonical_target)
            workspace = self._new_workspace()
        except (OSError, SelfUpdateError) as exc:
            self._operation_sink.finish_operation(
                operation_id,
                'rejected',
                message=f'{type(exc).__name__}: {exc}',
            )
            return operation_id

        now = self._clock.monotonic()
        req = SelfUpdateRequest(
            handoff_id=uuid.uuid4().hex,
            operation_id=operation_id,
            target_image=canonical_target,
            target_digest=target_digest,
            workspace=workspace,
            probe_request_path=os.path.join(workspace, 'probe-request.json'),
            probe_result_path=os.path.join(workspace, 'probe-result.json'),
            manifest_path=os.path.join(workspace, 'handoff.json'),
            probe_run_id=0,
            requested_at=now,
            probe_deadline_at=now + self._config.probe_timeout_secs,
        )
        self._request = req
        self._phase = SelfUpdatePhase.PROBING
        self._message = None

        try:
            probe_envelope = self._build_envelope(req, probe=True)
            write_handoff_envelope(req.probe_request_path, probe_envelope)
            req.probe_run_id = self._subprocess_runner.spawn(
                (
                    sys.executable,
                    canonical_target,
                    '_self-update-probe',
                    '--request',
                    req.probe_request_path,
                    '--result',
                    req.probe_result_path,
                ),
                self._on_probe_exit,
            )
        except Exception as exc:  # noqa: BLE001
            self._fail(f'could not start candidate probe: {type(exc).__name__}: {exc}')
        return operation_id

    def _on_probe_exit(self, observed: HandoffSubprocessExit) -> None:
        if self._closed:
            return
        req = self._request
        if req is None or observed.run_id != req.probe_run_id:
            return
        req.probe_deadline_at = None
        if req.probe_exec_error is not None:
            self._fail(req.probe_exec_error)
            return
        if observed.exec_error is not None:
            self._fail(observed.exec_error)
            return
        if observed.return_code != 0:
            rejection: ta.Optional[SelfUpdateProbeResult] = None
            try:
                rejection = probe_result_from_obj(read_handoff_json(req.probe_result_path))
            except Exception:  # noqa: BLE001
                rejection = None
            reason = f': {rejection.message}' if rejection is not None and rejection.message else ''
            self._fail(f'candidate probe exited with status {observed.return_code}{reason}')
            return
        try:
            result = probe_result_from_obj(read_handoff_json(req.probe_result_path))
            if result.target_digest != req.target_digest:
                raise SelfUpdateError('candidate probe returned a different source digest')
            if not result.accepted:
                raise SelfUpdateError(result.message or 'candidate rejected the handoff')
        except Exception as exc:  # noqa: BLE001
            self._fail(f'candidate probe failed: {type(exc).__name__}: {exc}')
            return

        now = self._clock.monotonic()
        self._phase = SelfUpdatePhase.QUIESCING
        req.quiesce_deadline_at = now + self._config.quiesce_timeout_secs
        try:
            self._quiesce_all()
        except Exception as exc:  # noqa: BLE001
            self._fail(f'failed to quiesce subsystems for handoff: {type(exc).__name__}: {exc}')
            return
        self._check_quiesce(now)

    def _enter_prepared(self, now: float) -> None:
        req = self._request
        if req is None:
            return
        self._phase = SelfUpdatePhase.PREPARED
        req.poll_deadline_at = None
        if self._config.response_grace_secs <= 0.:
            req.grace_deadline_at = None
            req.exec_ready = True
        else:
            req.grace_deadline_at = now + self._config.response_grace_secs
        self._event_sink.publish('self_update.prepared', self.state, now)

    def _check_quiesce(self, now: float) -> None:
        req = self._request
        if req is None:
            return
        blockers = self._collect_blockers()
        if not blockers:
            self._enter_prepared(now)
            return
        if req.quiesce_deadline_at is not None and now >= req.quiesce_deadline_at:
            self._fail('self-update timed out waiting to quiesce: ' + '; '.join(blockers))
            return
        next_poll = now + _SELF_UPDATE_QUIESCE_POLL_SECS
        if req.quiesce_deadline_at is not None:
            next_poll = min(next_poll, req.quiesce_deadline_at)
        req.poll_deadline_at = next_poll

    def on_timeout(self) -> None:
        req = self._request
        if req is None:
            return
        now = self._clock.monotonic()
        if self._phase is SelfUpdatePhase.PROBING:
            if req.probe_deadline_at is None or now < req.probe_deadline_at:
                return
            req.probe_deadline_at = None
            req.probe_exec_error = 'candidate probe timed out'
            try:
                self._subprocess_runner.kill(req.probe_run_id)
            except Exception as exc:  # noqa: BLE001
                self._fail(f'candidate probe timeout termination failed: {type(exc).__name__}: {exc}')
        elif self._phase is SelfUpdatePhase.QUIESCING:
            self._check_quiesce(now)
        elif self._phase is SelfUpdatePhase.PREPARED:
            if req.grace_deadline_at is None or now < req.grace_deadline_at:
                return
            req.grace_deadline_at = None
            blockers = self._collect_blockers()
            if not blockers:
                req.exec_ready = True
            elif req.quiesce_deadline_at is not None and now < req.quiesce_deadline_at:
                self._phase = SelfUpdatePhase.QUIESCING
                self._check_quiesce(now)
            else:
                self._fail('self-update blockers remained after grace period: ' + '; '.join(blockers))

    def ready_to_exec(self) -> bool:
        return (
            self._phase is SelfUpdatePhase.PREPARED and
            self._request is not None and
            self._request.exec_ready
        )

    def execute_prepared(self) -> ta.NoReturn:
        req = self._request
        if req is None or not self.ready_to_exec():
            raise SelfUpdateError('self-update is not ready to execute')
        try:
            blockers = self._collect_blockers()
            if blockers:
                raise SelfUpdateError('; '.join(blockers))
            if self_update_source_sha256(req.target_image) != req.target_digest:
                raise SelfUpdateError('candidate source changed after probing')
            envelope = self._build_envelope(req, probe=False)
            self._phase = SelfUpdatePhase.EXECUTING
            exec_handoff(envelope, req.manifest_path, self._exec_backend)
        except BaseException as exc:
            self._fail(f'self-update exec failed: {type(exc).__name__}: {exc}')
            raise SelfUpdateError(self._message or 'self-update exec failed') from exc

    def _fail(self, message: str) -> None:
        req = self._request
        self._unquiesce_all()
        self._phase = SelfUpdatePhase.FAILED
        self._message = message
        if req is not None:
            req.probe_deadline_at = None
            req.quiesce_deadline_at = None
            req.poll_deadline_at = None
            req.grace_deadline_at = None
            req.exec_ready = False
            self._operation_sink.finish_operation(req.operation_id, 'failed', message=message)
            cleanup_handoff_workspace(req.workspace)
        self._event_sink.publish('self_update.failed', self.state, self._clock.monotonic())
        self._request = None

    def complete_resume(self, operation_id: str, target_digest: str) -> None:
        self._operation_sink.finish_operation(
            operation_id,
            'succeeded',
            data={'source_sha256': target_digest, 'manager_pid': os.getpid()},
        )
        self._event_sink.publish('self_update.completed', {
            'operation_id': operation_id,
            'source_sha256': target_digest,
        }, self._clock.monotonic())

    def fail_resume(self, operation_id: str, message: str) -> None:
        self._operation_sink.finish_operation(operation_id, 'failed', message=message)
        self._event_sink.publish('self_update.rolled_back', {
            'operation_id': operation_id,
            'message': message,
        }, self._clock.monotonic())

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        req = self._request
        if self._phase is SelfUpdatePhase.PROBING and req is not None:
            message = 'manager closed during the candidate probe'
            try:
                if req.probe_run_id != 0:
                    self._subprocess_runner.kill(req.probe_run_id)
            except Exception as exc:  # noqa: BLE001
                message += f'; probe termination failed: {type(exc).__name__}: {exc}'
            self._fail(message)
        elif self._phase in {SelfUpdatePhase.QUIESCING, SelfUpdatePhase.PREPARED}:
            self._fail('manager closed before the prepared self-update executed')
