import asyncio
import time
import typing as ta

from omcore import check
from omcore import dataclasses as dc
from omcore import lang
from omcore.logs import all as logs

from ..types.errors import PermissionNotFoundError
from ..types.errors import SessionAlreadyExistsError
from ..types.errors import SessionNotFoundError
from ..types.events import MuxEvent
from ..types.events import MuxEventEnvelope
from ..types.events import SessionCreatedMuxEvent
from ..types.events import SessionRemovedMuxEvent
from ..types.events import ShutdownMuxEvent
from ..types.ids import new_session_id
from ..types.messages import PermissionDecision
from ..types.messages import SessionDetail
from ..types.messages import SessionSummary
from ..types.screen import ScreenSnapshot
from ..types.specs import ExecutionTarget
from ..types.specs import HarnessPreset
from ..types.specs import SessionSpec
from ..types.states import TurnSource
from .drivers import DriverFactory
from .eventlog import EventSubscriber
from .eventlog import MuxEventLog
from .presets import PresetRegistry
from .session import MuxSession
from .store import InMemoryMuxStore
from .store import MuxStore
from .store import StoredSessionRecord
from .summarizer import HeuristicTurnSummarizer
from .summarizer import TurnSummarizer


log = logs.get_module_logger(globals())


##


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class HubSnapshot(lang.Final):
    last_seq: int
    sessions: ta.Sequence[SessionSummary]
    presets: ta.Sequence[HarnessPreset]


class MuxHub:
    """
    Core multi-session multiplexer hub.

    Owns all active `MuxSession`s, their unified `MuxEventLog`, durable `MuxStore`, `PresetRegistry`, and
    `TurnSummarizer`. Completely UI-agnostic: Web UI, TUI, and Telegram are independent peer consumers.
    """

    def __init__(
            self,
            *,
            driver_factory: DriverFactory,
            store: MuxStore | None = None,
            event_log: MuxEventLog | None = None,
            presets: PresetRegistry | None = None,
            summarizer: TurnSummarizer | None = None,
    ) -> None:
        super().__init__()

        self._driver_factory = driver_factory
        self._store = store if store is not None else InMemoryMuxStore()
        self._event_log = event_log if event_log is not None else MuxEventLog()
        self._presets = presets if presets is not None else PresetRegistry()
        self._summarizer = summarizer if summarizer is not None else HeuristicTurnSummarizer()

        self._sessions: dict[str, MuxSession] = {}
        self._closing = False

    @property
    def event_log(self) -> MuxEventLog:
        return self._event_log

    @property
    def presets(self) -> PresetRegistry:
        return self._presets

    @property
    def summarizer(self) -> TurnSummarizer:
        return self._summarizer

    @property
    def closing(self) -> bool:
        return self._closing

    def subscribe(self, fn: EventSubscriber) -> ta.Callable[[], None]:
        return self._event_log.subscribe(fn)

    def _emit(self, session_id: str | None, event: MuxEvent) -> MuxEventEnvelope:
        env = self._event_log.append(event, session_id=session_id)
        try:
            self._store.append_event(env)
        except Exception as e:  # noqa: BLE001
            log.warning('Failed to persist mux event %s: %r', env.seq, e)
        return env

    ##
    # Querying & resolving

    def list_sessions(self) -> list[SessionSummary]:
        return [s.summary() for s in self._sessions.values()]

    def snapshot(self) -> HubSnapshot:
        return HubSnapshot(
            last_seq=self._event_log.last_seq,
            sessions=tuple(self.list_sessions()),
            presets=tuple(self._presets.list()),
        )

    def resolve_session(self, ref: str) -> MuxSession:
        """Resolve a session by exact ID, exact name, case-insensitive name, or unique ID prefix."""

        check.non_empty_str(ref)
        if (sess := self._sessions.get(ref)) is not None:
            return sess

        for sess in self._sessions.values():
            if sess.name == ref:
                return sess

        low = ref.lower()
        for sess in self._sessions.values():
            if sess.name.lower() == low:
                return sess

        prefix_matches = [
            sess
            for sid, sess in self._sessions.items()
            if sid.startswith(ref) or sid.replace('-', '').startswith(ref)
        ]
        if len(prefix_matches) == 1:
            return prefix_matches[0]

        suffix_matches = [
            sess
            for sid, sess in self._sessions.items()
            if sid.endswith(ref) or sid.replace('-', '').endswith(ref)
        ]
        if len(suffix_matches) == 1:
            return suffix_matches[0]

        raise SessionNotFoundError(ref)

    def get_session(self, ref: str) -> SessionDetail:
        return self.resolve_session(ref).detail()

    def get_screen(self, ref: str) -> ScreenSnapshot | None:
        return self.resolve_session(ref).screen

    ##
    # Session creation & lifecycle

    def _unique_name(self, desired: str) -> str:
        existing = {s.name for s in self._sessions.values()}
        if desired not in existing:
            return desired
        for idx in range(2, 1000):
            cand = f'{desired}-{idx}'
            if cand not in existing:
                return cand
        raise SessionAlreadyExistsError(desired)

    async def create_session(
            self,
            spec: SessionSpec,
            *,
            start: bool = True,
            allow_rename: bool = False,
            session_id: str | None = None,
    ) -> SessionSummary:
        if any(s.name == spec.name for s in self._sessions.values()):
            if allow_rename:
                spec = dc.replace(spec, name=self._unique_name(spec.name))
            else:
                raise SessionAlreadyExistsError(spec.name)

        sid = session_id or new_session_id()
        now = time.time()

        def _emit_session(s_id: str, ev: MuxEvent) -> None:
            self._emit(s_id, ev)

        session = MuxSession(
            session_id=sid,
            spec=spec,
            driver_factory=self._driver_factory,
            emit=_emit_session,
            created_at=now,
        )
        self._sessions[sid] = session

        self._store.save_session(StoredSessionRecord(
            session_id=sid,
            spec=spec,
            created_at=now,
        ))
        self._emit(sid, SessionCreatedMuxEvent(summary=session.summary()))

        if start:
            await session.start()

        return session.summary()

    async def create_from_preset(
            self,
            preset_name: str,
            *,
            name: str | None = None,
            cwd: str,
            argv: ta.Sequence[str] | None = None,
            env: ta.Mapping[str, str] | None = None,
            target: ExecutionTarget | None = None,
            log_root: str | None = None,
            tmux_socket: str | None = None,
            model: str | None = None,
            tags: ta.Sequence[str] = (),
            auto_notify: bool = True,
            start: bool = True,
    ) -> SessionSummary:
        base_name = name or self._unique_name(preset_name)
        spec = self._presets.build_spec(
            preset_name,
            name=base_name,
            cwd=cwd,
            argv=argv,
            env=env,
            target=target,
            log_root=log_root,
            tmux_socket=tmux_socket,
            model=model,
            tags=tags,
            auto_notify=auto_notify,
        )
        return await self.create_session(spec, start=start, allow_rename=name is None)

    async def start_session(self, ref: str) -> SessionSummary:
        sess = self.resolve_session(ref)
        await sess.start()
        return sess.summary()

    async def send_prompt(
            self,
            ref: str,
            text: str,
            *,
            source: TurnSource = 'web',
    ) -> None:
        sess = self.resolve_session(ref)
        await sess.send_prompt(text, source=source)

    async def cancel_session(self, ref: str) -> None:
        sess = self.resolve_session(ref)
        await sess.cancel()

    async def respond_permission(
            self,
            ref: str,
            permission_id: str,
            decision: PermissionDecision,
    ) -> None:
        sess = self.resolve_session(ref)
        await sess.respond_permission(permission_id, decision)

    async def respond_permission_by_id(
            self,
            permission_id: str,
            decision: PermissionDecision,
    ) -> str:
        """Locate whichever session owns `permission_id` and deliver `decision`, returning its session_id."""

        for sess in self._sessions.values():
            for perm in sess.pending_permissions():
                if perm.permission_id == permission_id:
                    await sess.respond_permission(permission_id, decision)
                    return sess.session_id

        raise PermissionNotFoundError(permission_id)

    async def send_raw_input(self, ref: str, data: str) -> None:
        sess = self.resolve_session(ref)
        await sess.send_raw_input(data)

    async def resize_session(self, ref: str, rows: int, cols: int) -> None:
        sess = self.resolve_session(ref)
        await sess.resize(rows, cols)

    async def stop_session(self, ref: str) -> SessionSummary:
        sess = self.resolve_session(ref)
        await sess.stop()
        return sess.summary()

    async def remove_session(self, ref: str) -> str:
        sess = self.resolve_session(ref)
        await sess.stop()
        self._sessions.pop(sess.session_id, None)
        self._store.mark_removed(sess.session_id)
        self._emit(sess.session_id, SessionRemovedMuxEvent())
        return sess.session_id

    async def summarize_last_turn(self, ref: str, *, max_chars: int = 500) -> str:
        sess = self.resolve_session(ref)
        return await self._summarizer.summarize(
            session_name=sess.name,
            items=sess.last_turn_items(),
            max_chars=max_chars,
        )

    async def aclose(self) -> None:
        if self._closing:
            return
        self._closing = True

        sessions = list(self._sessions.values())
        if sessions:
            await asyncio.gather(
                *(s.stop() for s in sessions),
                return_exceptions=True,
            )

        self._emit(None, ShutdownMuxEvent())
