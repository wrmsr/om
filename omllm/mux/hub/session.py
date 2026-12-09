import collections
import time
import typing as ta

from omcore import check
from omcore import dataclasses as dc
from omcore.logs import all as logs

from ..types.errors import PermissionNotFoundError
from ..types.errors import SessionBusyError
from ..types.errors import SessionStateError
from ..types.events import AssistantDeltaMuxEvent
from ..types.events import AssistantEndMuxEvent
from ..types.events import AssistantStartMuxEvent
from ..types.events import MuxEvent
from ..types.events import NoticeMuxEvent
from ..types.events import PermissionRequestedMuxEvent
from ..types.events import PermissionResolvedMuxEvent
from ..types.events import PlanUpdateMuxEvent
from ..types.events import ScreenUpdatedMuxEvent
from ..types.events import SessionStateMuxEvent
from ..types.events import ThoughtDeltaMuxEvent
from ..types.events import ToolCallMuxEvent
from ..types.events import TurnEndMuxEvent
from ..types.events import TurnStartMuxEvent
from ..types.events import UsageUpdateMuxEvent
from ..types.events import UserMessageMuxEvent
from ..types.ids import new_item_id
from ..types.messages import PermissionDecision
from ..types.messages import PermissionRequest
from ..types.messages import PlanStep
from ..types.messages import SessionDetail
from ..types.messages import SessionSummary
from ..types.messages import TokenUsage
from ..types.messages import ToolCallRecord
from ..types.messages import TranscriptItem
from ..types.screen import ScreenSnapshot
from ..types.specs import SessionSpec
from ..types.states import SessionState
from ..types.states import TurnSource
from .drivers import DriverCallbacks
from .drivers import DriverFactory
from .drivers import SessionDriver


log = logs.get_module_logger(globals())


##


class MuxSession(DriverCallbacks):
    """Manages one multiplexed coding harness session, its normalized transcript, and its live driver."""

    def __init__(
            self,
            *,
            session_id: str,
            spec: SessionSpec,
            driver_factory: DriverFactory,
            emit: ta.Callable[[str, MuxEvent], None],
            created_at: float | None = None,
    ) -> None:
        super().__init__()

        self._session_id = check.non_empty_str(session_id)
        self._spec = spec
        self._driver_factory = driver_factory
        self._emit = emit

        now = time.time() if created_at is None else created_at
        self._created_at = now
        self._updated_at = now
        self._last_activity_at = now

        self._state = SessionState.CREATED
        self._model = spec.model
        self._usage = TokenUsage(model=spec.model)
        self._plan: list[PlanStep] = []
        self._attach_command: tuple[str, ...] | None = None
        self._error: str | None = None
        self._screen: ScreenSnapshot | None = None

        self._items: list[TranscriptItem] = []
        self._item_indices: dict[str, int] = {}
        self._tool_item_ids: dict[str, str] = {}
        self._perm_item_ids: dict[str, str] = {}
        self._pending_permissions: dict[str, PermissionRequest] = {}

        self._active_turn_id: str | None = None
        self._turn_start_item_idx: int = 0
        self._active_assistant_item_id: str | None = None
        self._active_thought_item_id: str | None = None

        self._recent_sent_prompts: collections.deque[str] = collections.deque(maxlen=8)
        self._driver: SessionDriver | None = None

    @property
    def session_id(self) -> str:
        return self._session_id

    @property
    def name(self) -> str:
        return self._spec.name

    @property
    def spec(self) -> SessionSpec:
        return self._spec

    @property
    def state(self) -> SessionState:
        return self._state

    @property
    def screen(self) -> ScreenSnapshot | None:
        return self._screen

    @property
    def items(self) -> ta.Sequence[TranscriptItem]:
        return self._items

    def pending_permissions(self) -> list[PermissionRequest]:
        return list(self._pending_permissions.values())

    def last_turn_items(self) -> list[TranscriptItem]:
        return list(self._items[self._turn_start_item_idx:])

    def summary(self) -> SessionSummary:
        return SessionSummary(
            session_id=self._session_id,
            name=self._spec.name,
            spec=self._spec,
            state=self._state,
            created_at=self._created_at,
            updated_at=self._updated_at,
            last_activity_at=self._last_activity_at,
            model=self._model or self._usage.model,
            usage=self._usage,
            pending_permissions=tuple(self._pending_permissions.values()),
            plan=tuple(self._plan),
            attach_command=self._attach_command,
            error=self._error,
            item_count=len(self._items),
            has_screen=self._screen is not None,
        )

    def detail(self) -> SessionDetail:
        return SessionDetail(
            summary=self.summary(),
            items=tuple(self._items),
            screen=self._screen,
        )

    def _touch(self) -> float:
        now = time.time()
        self._updated_at = now
        self._last_activity_at = now
        return now

    def _upsert_item(self, item: TranscriptItem) -> None:
        if (idx := self._item_indices.get(item.item_id)) is not None:
            self._items[idx] = item
        else:
            self._item_indices[item.item_id] = len(self._items)
            self._items.append(item)

    def _finalize_streaming_items(self) -> None:
        if self._active_assistant_item_id is not None:
            aid = self._active_assistant_item_id
            self._active_assistant_item_id = None
            if (idx := self._item_indices.get(aid)) is not None:
                cur = self._items[idx]
                if cur.streaming:
                    self._items[idx] = dc.replace(cur, streaming=False)
                    self._emit(self._session_id, AssistantEndMuxEvent(item_id=aid, text=cur.text))

        if self._active_thought_item_id is not None:
            tid = self._active_thought_item_id
            self._active_thought_item_id = None
            if (idx := self._item_indices.get(tid)) is not None:
                cur = self._items[idx]
                if cur.streaming:
                    self._items[idx] = dc.replace(cur, streaming=False)

    ##
    # Lifecycle & operations

    async def start(self) -> None:
        if self._state.is_live:
            return

        self._error = None
        self.on_state_changed(SessionState.STARTING)

        driver = self._driver_factory.create(self._session_id, self._spec, self)
        self._driver = driver

        try:
            await driver.start()
        except Exception as e:
            self._driver = None
            self.on_state_changed(SessionState.ERROR, error=str(e))
            raise

        attach = driver.get_attach_command()
        if attach is not None:
            self._attach_command = tuple(attach)

        if self._state == SessionState.STARTING:
            self.on_state_changed(SessionState.IDLE, attach_command=self._attach_command)

    async def send_prompt(
            self,
            text: str,
            *,
            source: TurnSource = 'web',
    ) -> None:
        cleaned = text.strip()
        check.arg(bool(cleaned), 'Prompt must not be empty')

        if self._driver is None or not self._state.is_live:
            raise SessionStateError(self._session_id, str(self._state), 'send prompt to')
        if self._state in (SessionState.BUSY, SessionState.WAITING_PERMISSION, SessionState.STARTING):
            raise SessionBusyError(self._session_id)

        now = self._touch()
        self._finalize_streaming_items()
        self._turn_start_item_idx = len(self._items)

        item_id = new_item_id()
        self._upsert_item(TranscriptItem(
            item_id=item_id,
            kind='user',
            created_at=now,
            text=cleaned,
            source=source,
        ))
        self._recent_sent_prompts.append(cleaned)
        self._emit(
            self._session_id,
            UserMessageMuxEvent(
                item_id=item_id,
                text=cleaned,
                source=source,
            ),
        )

        await self._driver.send_prompt(cleaned)

    async def cancel(self) -> None:
        if self._driver is None:
            return
        await self._driver.cancel()

    async def respond_permission(
            self,
            permission_id: str,
            decision: PermissionDecision,
    ) -> None:
        if permission_id not in self._pending_permissions:
            raise PermissionNotFoundError(permission_id)
        if self._driver is None:
            raise SessionStateError(self._session_id, str(self._state), 'respond to permission on')

        await self._driver.respond_permission(permission_id, decision)

        # If the driver did not already resolve it synchronously, resolve it now.
        if permission_id in self._pending_permissions:
            self.on_permission_resolved(permission_id, decision)

    async def send_raw_input(self, data: str) -> None:
        if self._driver is None or not self._state.is_live:
            raise SessionStateError(self._session_id, str(self._state), 'send raw input to')
        await self._driver.send_raw_input(data)

    async def resize(self, rows: int, cols: int) -> None:
        check.arg(rows > 0 and cols > 0)
        if self._driver is None or not self._state.is_live:
            return
        await self._driver.resize(rows, cols)

    async def stop(self) -> None:
        if self._state in (SessionState.STOPPED, SessionState.STOPPING):
            return

        self.on_state_changed(SessionState.STOPPING)
        self._finalize_streaming_items()
        self._pending_permissions.clear()

        driver = self._driver
        self._driver = None

        if driver is not None:
            try:
                await driver.stop()
            except Exception as e:  # noqa: BLE001
                log.warning('Error stopping driver for session %s: %r', self._session_id, e)

        self.on_state_changed(SessionState.STOPPED)

    ##
    # DriverCallbacks

    def on_state_changed(
            self,
            state: SessionState,
            *,
            error: str | None = None,
            attach_command: ta.Sequence[str] | None = None,
    ) -> None:
        prev = self._state
        if attach_command is not None:
            self._attach_command = tuple(attach_command)
        if error is not None:
            self._error = error
        elif state in (SessionState.IDLE, SessionState.BUSY):
            self._error = None

        if state == prev and error is None and attach_command is None:
            return

        self._state = state
        self._touch()
        self._emit(
            self._session_id,
            SessionStateMuxEvent(
                state=state,
                previous_state=prev,
                error=error,
                attach_command=self._attach_command,
            ),
        )

    def on_user_message(
            self,
            text: str,
            *,
            source: TurnSource = 'external',
    ) -> None:
        cleaned = text.strip()
        if not cleaned:
            return

        # Deduplicate prompts echoed back from JSONL logs right after we submitted them via mux.
        if source == 'external' and self._recent_sent_prompts:
            try:
                self._recent_sent_prompts.remove(cleaned)
                return
            except ValueError:
                pass

        now = self._touch()
        self._finalize_streaming_items()
        self._turn_start_item_idx = len(self._items)

        item_id = new_item_id()
        self._upsert_item(TranscriptItem(
            item_id=item_id,
            kind='user',
            created_at=now,
            text=cleaned,
            source=source,
        ))
        self._emit(
            self._session_id,
            UserMessageMuxEvent(
                item_id=item_id,
                text=cleaned,
                source=source,
            ),
        )

    def on_turn_start(self, *, turn_id: str | None = None) -> str:
        tid = turn_id or new_item_id()
        self._active_turn_id = tid
        self._finalize_streaming_items()
        self._touch()
        if self._state != SessionState.BUSY:
            self.on_state_changed(SessionState.BUSY)
        self._emit(self._session_id, TurnStartMuxEvent(turn_id=tid))
        return tid

    def on_assistant_delta(
            self,
            text: str,
            *,
            item_id: str | None = None,
    ) -> str:
        if not text:
            return item_id or self._active_assistant_item_id or ''

        now = self._touch()
        if self._active_thought_item_id is not None:
            tid = self._active_thought_item_id
            self._active_thought_item_id = None
            if (tidx := self._item_indices.get(tid)) is not None:
                self._items[tidx] = dc.replace(self._items[tidx], streaming=False)

        aid = item_id or self._active_assistant_item_id
        if aid is None or aid not in self._item_indices:
            aid = aid or new_item_id()
            self._active_assistant_item_id = aid
            self._upsert_item(TranscriptItem(
                item_id=aid,
                kind='assistant',
                created_at=now,
                text=text,
                streaming=True,
            ))
            self._emit(self._session_id, AssistantStartMuxEvent(item_id=aid))
            self._emit(self._session_id, AssistantDeltaMuxEvent(item_id=aid, text=text))
        else:
            idx = self._item_indices[aid]
            cur = self._items[idx]
            self._items[idx] = dc.replace(cur, text=cur.text + text, streaming=True)
            self._emit(self._session_id, AssistantDeltaMuxEvent(item_id=aid, text=text))

        return aid

    def on_assistant_complete(
            self,
            text: str,
            *,
            item_id: str | None = None,
    ) -> str:
        now = self._touch()
        aid = item_id or self._active_assistant_item_id or new_item_id()

        if aid not in self._item_indices:
            self._upsert_item(TranscriptItem(
                item_id=aid,
                kind='assistant',
                created_at=now,
                text=text,
                streaming=False,
            ))
            self._emit(self._session_id, AssistantStartMuxEvent(item_id=aid))
            if text:
                self._emit(self._session_id, AssistantDeltaMuxEvent(item_id=aid, text=text))
            self._emit(self._session_id, AssistantEndMuxEvent(item_id=aid, text=text))
        else:
            idx = self._item_indices[aid]
            cur = self._items[idx]
            final_text = text or cur.text
            self._items[idx] = dc.replace(cur, text=final_text, streaming=False)
            self._emit(self._session_id, AssistantEndMuxEvent(item_id=aid, text=final_text))

        if self._active_assistant_item_id == aid:
            self._active_assistant_item_id = None
        return aid

    def on_thought_delta(
            self,
            text: str,
            *,
            item_id: str | None = None,
    ) -> str:
        if not text:
            return item_id or self._active_thought_item_id or ''

        now = self._touch()
        tid = item_id or self._active_thought_item_id
        if tid is None or tid not in self._item_indices:
            tid = tid or new_item_id()
            self._active_thought_item_id = tid
            self._upsert_item(TranscriptItem(
                item_id=tid,
                kind='thought',
                created_at=now,
                text=text,
                streaming=True,
            ))
        else:
            idx = self._item_indices[tid]
            cur = self._items[idx]
            self._items[idx] = dc.replace(cur, text=cur.text + text, streaming=True)

        self._emit(self._session_id, ThoughtDeltaMuxEvent(item_id=tid, text=text))
        return tid

    def on_tool_call(self, record: ToolCallRecord) -> None:
        now = self._touch()
        self._finalize_streaming_items()

        item_id = self._tool_item_ids.get(record.tool_call_id)
        if item_id is None:
            item_id = new_item_id()
            self._tool_item_ids[record.tool_call_id] = item_id
            merged = record
        else:
            prev = self._items[self._item_indices[item_id]].tool
            if prev is not None:
                merged = ToolCallRecord(
                    tool_call_id=record.tool_call_id,
                    name=record.name or prev.name,
                    title=record.title or prev.title,
                    kind=record.kind if record.kind != 'other' else prev.kind,
                    status=record.status,
                    raw_input=record.raw_input if record.raw_input is not None else prev.raw_input,
                    raw_output=record.raw_output if record.raw_output is not None else prev.raw_output,
                    diffs=record.diffs or prev.diffs,
                    locations=record.locations or prev.locations,
                    is_error=record.is_error or prev.is_error,
                )
            else:
                merged = record

        self._upsert_item(TranscriptItem(
            item_id=item_id,
            kind='tool',
            created_at=now,
            tool=merged,
        ))
        self._emit(
            self._session_id,
            ToolCallMuxEvent(
                item_id=item_id,
                tool_call_id=merged.tool_call_id,
                name=merged.name,
                title=merged.title,
                kind=merged.kind,
                status=merged.status,
                raw_input=merged.raw_input,
                raw_output=merged.raw_output,
                diffs=merged.diffs,
                locations=merged.locations,
                is_error=merged.is_error,
            ),
        )

    def on_plan_update(self, steps: ta.Sequence[PlanStep]) -> None:
        self._touch()
        self._plan = list(steps)
        self._emit(self._session_id, PlanUpdateMuxEvent(steps=tuple(steps)))

    def on_permission_request(self, request: PermissionRequest) -> None:
        now = self._touch()
        if request.permission_id in self._pending_permissions:
            return

        req = dc.replace(
            request,
            session_id=self._session_id,
            created_at=request.created_at or now,
        )
        self._pending_permissions[req.permission_id] = req

        item_id = new_item_id()
        self._perm_item_ids[req.permission_id] = item_id
        self._upsert_item(TranscriptItem(
            item_id=item_id,
            kind='permission',
            created_at=now,
            text=req.title,
            permission=req,
        ))
        self._emit(
            self._session_id,
            PermissionRequestedMuxEvent(
                item_id=item_id,
                request=req,
            ),
        )
        self.on_state_changed(SessionState.WAITING_PERMISSION)

    def on_permission_resolved(
            self,
            permission_id: str,
            decision: PermissionDecision,
    ) -> None:
        self._touch()
        req = self._pending_permissions.pop(permission_id, None)
        if req is None:
            return

        if (item_id := self._perm_item_ids.get(permission_id)) is not None:
            if (idx := self._item_indices.get(item_id)) is not None:
                label = 'allowed' if decision.allow else 'denied'
                if decision.option_id:
                    for opt in req.options:
                        if opt.option_id == decision.option_id:
                            label = opt.label
                            break
                self._items[idx] = dc.replace(
                    self._items[idx],
                    permission_resolved=label,
                )

        self._emit(
            self._session_id,
            PermissionResolvedMuxEvent(
                permission_id=permission_id,
                option_id=decision.option_id,
                allow=decision.allow,
                source=decision.source,
            ),
        )

        if not self._pending_permissions and self._state == SessionState.WAITING_PERMISSION:
            self.on_state_changed(SessionState.BUSY)

    def on_usage_update(
            self,
            usage: TokenUsage,
            *,
            cumulative: bool = False,
    ) -> None:
        self._touch()
        if cumulative:
            self._usage = usage
        else:
            self._usage = self._usage.add(usage)
        if usage.model:
            self._model = usage.model
        self._emit(self._session_id, UsageUpdateMuxEvent(usage=self._usage))

    def on_screen_update(self, snapshot: ScreenSnapshot) -> None:
        self._screen = snapshot
        self._updated_at = time.time()
        self._emit(self._session_id, ScreenUpdatedMuxEvent(screen=snapshot))

    def on_turn_end(
            self,
            *,
            turn_id: str | None = None,
            stop_reason: str = 'end_turn',
            final_text: str | None = None,
            error: str | None = None,
    ) -> None:
        self._touch()
        self._finalize_streaming_items()
        tid = turn_id or self._active_turn_id or new_item_id()
        self._active_turn_id = None

        computed_text = final_text
        if computed_text is None:
            assistant_texts = [
                it.text
                for it in self._items[self._turn_start_item_idx:]
                if it.kind == 'assistant' and it.text.strip()
            ]
            if assistant_texts:
                computed_text = '\n\n'.join(assistant_texts)

        self._emit(
            self._session_id,
            TurnEndMuxEvent(
                turn_id=tid,
                stop_reason=stop_reason,
                final_text=computed_text,
                error=error,
            ),
        )

        if self._state in (SessionState.BUSY, SessionState.WAITING_PERMISSION):
            if error is not None and stop_reason == 'error':
                self.on_state_changed(SessionState.IDLE, error=error)
            else:
                self.on_state_changed(SessionState.IDLE)

    def on_notice(
            self,
            text: str,
            *,
            level: ta.Literal['info', 'warning', 'error'] = 'info',
    ) -> None:
        now = self._touch()
        item_id = new_item_id()
        self._upsert_item(TranscriptItem(
            item_id=item_id,
            kind='notice',
            created_at=now,
            text=text,
            level=level,
        ))
        self._emit(
            self._session_id,
            NoticeMuxEvent(
                item_id=item_id,
                level=level,
                text=text,
            ),
        )
