# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import enum
import os
import os.path
import typing as ta

from ..configs.compiling import ConfigCompiler
from ..configs.compiling import ConfigCompileResult
from ..configs.diagnostics import ConfigDiagnostic
from ..configs.diagnostics import ConfigDiagnosticSeverity
from ..configs.diagnostics import ConfigDiagnosticStage
from ..configs.participants import ConfigParticipant
from ..configs.participants import ConfigParticipantsProvider
from ..configs.participants import ConfigPreparedChange
from ..configs.snapshots import ConfigSnapshot
from ..configs.sources import ConfigProvenance
from ..core.inputs import ApplySnapshotCommand
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..handoff.spi import HandoffSectionError
from ..runtime.coordinator import RuntimeCoordinator
from ..runtime.events import BusEvent
from ..runtime.events import EventSubscription
from ..utils.clocks import Clock
from ..utils.io import atomic_write_bytes
from .jsoncodec import JsonCodec


##


class ConfigAttemptKind(enum.Enum):
    CHECK = 'check'
    RELOAD = 'reload'
    INITIAL = 'initial'


@dc.dataclass(frozen=True)
class ConfigAttempt:
    sequence: int
    kind: ConfigAttemptKind
    request_id: ta.Optional[str]
    at: float
    valid: bool
    applied: bool
    digest: ta.Optional[str]
    discovered_paths: ta.Sequence[str]
    diagnostics: ta.Sequence[ConfigDiagnostic]


@dc.dataclass(frozen=True)
class ConfigControllerResult:
    attempt: ConfigAttempt
    snapshot: ta.Optional[ConfigSnapshot]


class ConfigController(HandoffParticipant):
    def __init__(
            self,
            compiler: ConfigCompiler,
            coordinator: RuntimeCoordinator,
            clock: Clock,
            json_codec: JsonCodec,
            paths: ta.Iterable[str],
            *,
            recursive: bool = False,
            state_directory: ta.Optional[str] = None,
            participants_provider: ta.Optional[ConfigParticipantsProvider] = None,
    ) -> None:
        super().__init__()

        self._compiler = compiler
        self._coordinator = coordinator
        self._clock = clock
        self._json_codec = json_codec
        self._paths = tuple(paths)
        self._recursive = recursive
        self._state_directory = state_directory
        self._participants_provider = participants_provider
        self._attempt_sequence = 0
        self._last_attempt: ta.Optional[ConfigAttempt] = None
        self._signal_subscription: ta.Optional[EventSubscription] = None
        self._participants: ta.List[ConfigParticipant] = []

    def _all_participants(self) -> ta.Sequence[ConfigParticipant]:
        ordered: ta.List[ConfigParticipant] = []
        seen: ta.Set[int] = set()
        for participant in self._participants:
            if id(participant) not in seen:
                seen.add(id(participant))
                ordered.append(participant)
        if self._participants_provider is not None:
            for participant in self._participants_provider():
                if id(participant) not in seen:
                    seen.add(id(participant))
                    ordered.append(participant)
        ordered.sort(key=lambda item: item.config_order)
        return tuple(ordered)

    @property
    def paths(self) -> ta.Sequence[str]:
        return self._paths

    @property
    def recursive(self) -> bool:
        return self._recursive

    @property
    def state_directory(self) -> ta.Optional[str]:
        return self._state_directory

    @property
    def last_attempt(self) -> ta.Optional[ConfigAttempt]:
        return self._last_attempt

    @property
    def active_snapshot(self) -> ta.Optional[ConfigSnapshot]:
        return self._coordinator.engine.state.snapshot

    def install_signal_reload(self) -> None:
        if self._signal_subscription is not None:
            raise RuntimeError('signal reload is already installed')

        def on_event(event: BusEvent) -> None:
            if event.topic == 'runtime.reload_requested':
                self.reload()

        self._signal_subscription = self._coordinator.event_bus.subscribe_callback(on_event)

    def add_participant(self, participant: ConfigParticipant) -> None:
        if participant in self._participants:
            raise ValueError('configuration participant is already registered')
        self._participants.append(participant)

    def _compile(self) -> ConfigCompileResult:
        return self._compiler.compile(self._paths, recursive=self._recursive)

    def _record(
            self,
            kind: ConfigAttemptKind,
            request_id: ta.Optional[str],
            result: ConfigCompileResult,
            applied: bool,
    ) -> ConfigControllerResult:
        self._attempt_sequence += 1
        attempt = ConfigAttempt(
            sequence=self._attempt_sequence,
            kind=kind,
            request_id=request_id,
            at=self._clock.monotonic(),
            valid=result.is_valid,
            applied=applied,
            digest=result.snapshot.digest if result.snapshot is not None else None,
            discovered_paths=result.discovered_paths,
            diagnostics=result.diagnostics,
        )
        self._last_attempt = attempt
        topic = (
            'config.checked' if kind is ConfigAttemptKind.CHECK else
            'config.applied' if applied else
            'config.rejected'
        )
        self._coordinator.event_bus.publish(topic, attempt, self._clock.monotonic())
        try:
            self._persist_attempt(attempt, result.snapshot)
        except OSError as exc:
            self._coordinator.event_bus.publish('config.status_persist_failed', {
                'attempt_sequence': attempt.sequence,
                'message': str(exc),
            }, self._clock.monotonic())
        return ConfigControllerResult(attempt=attempt, snapshot=result.snapshot)

    def check(self, request_id: ta.Optional[str] = None) -> ConfigControllerResult:
        result = self._compile()
        return self._record(ConfigAttemptKind.CHECK, request_id, result, False)

    def reload(
            self,
            request_id: ta.Optional[str] = None,
            *,
            initial: bool = False,
    ) -> ConfigControllerResult:
        return self.apply_compiled(self._compile(), request_id, initial=initial)

    def apply_compiled(
            self,
            result: ConfigCompileResult,
            request_id: ta.Optional[str] = None,
            *,
            initial: bool = False,
    ) -> ConfigControllerResult:
        prepared: ta.List[ConfigPreparedChange] = []
        if result.snapshot is not None:
            try:
                for participant in self._all_participants():
                    prepared.append(participant.prepare(result.snapshot))
            except Exception as exc:  # noqa: BLE001
                for change in reversed(prepared):
                    change.rollback()
                result = ConfigCompileResult(
                    snapshot=None,
                    diagnostics=(ConfigDiagnostic(
                        severity=ConfigDiagnosticSeverity.ERROR,
                        stage=ConfigDiagnosticStage.PREPARE,
                        code='prepare_failed',
                        message=f'{type(exc).__name__}: {exc}',
                    ),),
                    discovered_paths=result.discovered_paths,
                )

        applied = result.snapshot is not None
        if result.snapshot is not None:
            try:
                self._coordinator.submit(ApplySnapshotCommand(result.snapshot, request_id))
            except BaseException:
                for change in reversed(prepared):
                    change.rollback()
                raise
            for change in prepared:
                change.commit()
        return self._record(
            ConfigAttemptKind.INITIAL if initial else ConfigAttemptKind.RELOAD,
            request_id,
            result,
            applied,
        )

    def rehydrate(self, snapshot: ConfigSnapshot) -> None:
        active = self._coordinator.engine.state.snapshot
        if active is None or active.digest != snapshot.digest:
            raise RuntimeError('engine and controller handoff snapshots do not match')
        prepared: ta.List[ConfigPreparedChange] = []
        try:
            for participant in self._all_participants():
                prepared.append(participant.prepare(snapshot))
        except BaseException:
            for change in reversed(prepared):
                change.rollback()
            raise
        try:
            for change in prepared:
                change.commit()
        except BaseException:
            for change in reversed(prepared):
                change.rollback()
            raise
        self._coordinator.configure_snapshot_runtime(snapshot)

    def _effective_state_directory(self, snapshot: ta.Optional[ConfigSnapshot]) -> ta.Optional[str]:
        if self._state_directory is not None:
            return self._state_directory
        if snapshot is not None and snapshot.config.manager.state_directory is not None:
            return snapshot.config.manager.state_directory
        active = self.active_snapshot
        if active is not None:
            return active.config.manager.state_directory
        return None

    def _persist_attempt(
            self,
            attempt: ConfigAttempt,
            snapshot: ta.Optional[ConfigSnapshot],
    ) -> None:
        state_directory = self._effective_state_directory(snapshot)
        if state_directory is None:
            return
        os.makedirs(state_directory, mode=0o700, exist_ok=True)
        target_path = os.path.join(state_directory, 'config-status.json')
        data = self._json_codec.dumps(attempt, pretty=True)
        atomic_write_bytes(target_path, data, mode=0o600, make_dirs=False, fsync_dir=True)

    @property
    def handoff_section(self) -> str:
        return 'config'

    @property
    def handoff_order(self) -> int:
        return 10

    @property
    def handoff_critical(self) -> bool:
        return True

    def _compile_handoff_section(self, section: ta.Optional[HandoffSection]) -> ConfigSnapshot:
        if section is None:
            raise HandoffSectionError('missing config handoff section')
        raw_config = section.data.get('raw_config')
        if not isinstance(raw_config, ta.Mapping):
            raise HandoffSectionError('config handoff raw_config must be a mapping')
        raw_source_paths = section.data.get('source_paths') or ()
        if not isinstance(raw_source_paths, ta.Sequence) or isinstance(raw_source_paths, (str, bytes)):
            raise HandoffSectionError('config handoff source_paths must be a list')
        source_paths = tuple(str(path) for path in raw_source_paths)
        provenance: ta.List[ConfigProvenance] = []
        raw_prov = section.data.get('provenance') or ()
        if isinstance(raw_prov, ta.Sequence) and not isinstance(raw_prov, (str, bytes)):
            for item in raw_prov:
                if isinstance(item, ta.Mapping):
                    obj_path = item.get('object_path')
                    src = item.get('source')
                    if isinstance(obj_path, ta.Sequence) and not isinstance(obj_path, (str, bytes)) and isinstance(src, str):  # noqa: E501
                        provenance.append(ConfigProvenance(
                            object_path=tuple(str(part) for part in obj_path),
                            source=src,
                        ))
        result = self._compiler.compile_raw(
            raw_config,
            source_paths=source_paths,
            provenance=tuple(provenance),
        )
        if result.snapshot is None:
            detail = '; '.join(f'{diag.code}: {diag.message}' for diag in result.diagnostics)
            raise HandoffSectionError(f'candidate config rejected handoff configuration: {detail}')
        return result.snapshot

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        snapshot = self.active_snapshot
        if snapshot is None:
            raise HandoffSectionError('no active configuration snapshot to export')
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=True,
            data={
                'paths': list(self._paths),
                'recursive': self._recursive,
                'state_directory': self._state_directory,
                'raw_config': dict(snapshot.raw_config),
                'source_paths': list(snapshot.source_paths),
                'provenance': [
                    {'object_path': list(item.object_path), 'source': item.source}
                    for item in snapshot.provenance
                ],
            },
        )

    def handoff_validate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        ctx.shared['config_snapshot'] = self._compile_handoff_section(section)

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        snapshot = self._compile_handoff_section(section)
        if section is not None:
            raw_paths = section.data.get('paths')
            if isinstance(raw_paths, ta.Sequence) and not isinstance(raw_paths, (str, bytes)):
                self._paths = tuple(str(path) for path in raw_paths)
            if 'recursive' in section.data:
                self._recursive = bool(section.data['recursive'])
            if 'state_directory' in section.data:
                sd = section.data['state_directory']
                self._state_directory = None if sd is None else str(sd)
        ctx.shared['config_snapshot'] = snapshot

    def handoff_post_resume(self, ctx: HandoffRestoreContext) -> None:
        snapshot: ta.Optional[ConfigSnapshot] = ctx.shared.get('config_snapshot')
        if snapshot is not None:
            self.rehydrate(snapshot)

    def close(self) -> None:
        if self._signal_subscription is not None:
            self._signal_subscription.close()
            self._signal_subscription = None
