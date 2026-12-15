import typing as ta

from omcore import dataclasses as dc

from ..hub.hub import HubSnapshot
from ..types.events import AssistantDeltaMuxEvent
from ..types.events import AssistantEndMuxEvent
from ..types.events import AssistantStartMuxEvent
from ..types.events import MuxEventEnvelope
from ..types.events import NoticeMuxEvent
from ..types.events import PermissionRequestedMuxEvent
from ..types.events import PermissionResolvedMuxEvent
from ..types.events import PlanUpdateMuxEvent
from ..types.events import ScreenUpdatedMuxEvent
from ..types.events import SessionCreatedMuxEvent
from ..types.events import SessionRemovedMuxEvent
from ..types.events import SessionStateMuxEvent
from ..types.events import ShutdownMuxEvent
from ..types.events import ThoughtDeltaMuxEvent
from ..types.events import ToolCallMuxEvent
from ..types.events import TurnEndMuxEvent
from ..types.events import UsageUpdateMuxEvent
from ..types.events import UserMessageMuxEvent
from ..types.messages import PermissionRequest
from ..types.messages import SessionDetail
from ..types.messages import SessionSummary
from ..types.messages import ToolCallRecord
from ..types.messages import TranscriptItem
from ..types.screen import ScreenSnapshot
from ..types.specs import HarnessPreset
from ..types.states import SessionState


##


@dc.dataclass()
class TuiSessionRecord:
    summary: SessionSummary
    items: list[TranscriptItem] = dc.field(default_factory=list)
    item_indices: dict[str, int] = dc.field(default_factory=dict)
    screen: ScreenSnapshot | None = None
    loaded: bool = False
    unread: int = 0
    scroll_from_bottom: int = 0

    def upsert_item(self, item: TranscriptItem) -> None:
        if (idx := self.item_indices.get(item.item_id)) is not None:
            self.items[idx] = item
        else:
            self.item_indices[item.item_id] = len(self.items)
            self.items.append(item)


class TuiState:
    """Pure synchronous state store for the peer `omllm.mux` TUI (independent of Web UI)."""

    def __init__(self) -> None:
        super().__init__()

        self._sessions: dict[str, TuiSessionRecord] = {}
        self._presets: list[HarnessPreset] = []
        self._selected_id: str | None = None
        self._last_seq = 0

        self.show_screen_peek = False
        self.show_help = False
        self.show_new_modal = False
        self.new_modal_idx = 0
        self.raw_input_mode = False
        self.toast: str | None = None
        self.shutdown = False
        self.spinner_frame = 0

    @property
    def last_seq(self) -> int:
        return self._last_seq

    @property
    def presets(self) -> ta.Sequence[HarnessPreset]:
        return self._presets

    @property
    def selected_id(self) -> str | None:
        return self._selected_id

    def ordered_sessions(self) -> list[TuiSessionRecord]:
        return list(self._sessions.values())

    def selected_record(self) -> TuiSessionRecord | None:
        if self._selected_id is None:
            return None
        return self._sessions.get(self._selected_id)

    def all_pending_permissions(self) -> list[tuple[str, str, PermissionRequest]]:
        out: list[tuple[str, str, PermissionRequest]] = []
        for rec in self._sessions.values():
            for perm in rec.summary.pending_permissions:
                out.append((rec.summary.session_id, rec.summary.name, perm))
        return out

    def select(self, session_id: str | None) -> None:
        self._selected_id = session_id
        if session_id is not None and (rec := self._sessions.get(session_id)) is not None:
            rec.unread = 0

    def select_index(self, idx: int) -> str | None:
        recs = self.ordered_sessions()
        if 0 <= idx < len(recs):
            sid = recs[idx].summary.session_id
            self.select(sid)
            return sid
        return None

    def select_delta(self, delta: int) -> str | None:
        recs = self.ordered_sessions()
        if not recs:
            return None
        cur_idx = 0
        for i, rec in enumerate(recs):
            if rec.summary.session_id == self._selected_id:
                cur_idx = i
                break
        nxt = (cur_idx + delta) % len(recs)
        sid = recs[nxt].summary.session_id
        self.select(sid)
        return sid

    def apply_snapshot(self, snap: HubSnapshot) -> None:
        self._last_seq = max(self._last_seq, snap.last_seq)
        self._presets = list(snap.presets)

        keep: set[str] = set()
        for s in snap.sessions:
            keep.add(s.session_id)
            if (rec := self._sessions.get(s.session_id)) is not None:
                rec.summary = s
            else:
                self._sessions[s.session_id] = TuiSessionRecord(summary=s)

        for sid in list(self._sessions):
            if sid not in keep:
                self._sessions.pop(sid, None)

        if self._selected_id not in self._sessions:
            self._selected_id = next(iter(self._sessions), None)

    def apply_detail(self, detail: SessionDetail) -> None:
        sid = detail.summary.session_id
        indices = {it.item_id: i for i, it in enumerate(detail.items)}
        existing = self._sessions.get(sid)
        unread = existing.unread if (existing is not None and sid != self._selected_id) else 0
        scroll = existing.scroll_from_bottom if existing is not None else 0
        self._sessions[sid] = TuiSessionRecord(
            summary=detail.summary,
            items=list(detail.items),
            item_indices=indices,
            screen=detail.screen,
            loaded=True,
            unread=unread,
            scroll_from_bottom=scroll,
        )

    def apply_envelope(self, env: MuxEventEnvelope) -> None:
        if env.seq <= self._last_seq:
            return
        self._last_seq = env.seq
        ev = env.event
        sid = env.session_id

        if isinstance(ev, ShutdownMuxEvent):
            self.shutdown = True
            return

        if isinstance(ev, SessionCreatedMuxEvent):
            if ev.summary.session_id not in self._sessions:
                self._sessions[ev.summary.session_id] = TuiSessionRecord(
                    summary=ev.summary,
                    loaded=True,
                )
            if self._selected_id is None:
                self._selected_id = ev.summary.session_id
            return

        if isinstance(ev, SessionRemovedMuxEvent) and sid is not None:
            self._sessions.pop(sid, None)
            if self._selected_id == sid:
                self._selected_id = next(iter(self._sessions), None)
            return

        if sid is None or (rec := self._sessions.get(sid)) is None:
            return

        is_selected = sid == self._selected_id

        if isinstance(ev, SessionStateMuxEvent):
            err = ev.error
            if err is None and ev.state != SessionState.IDLE:
                err = rec.summary.error
            rec.summary = dc.replace(
                rec.summary,
                state=ev.state,
                error=err,
                attach_command=ev.attach_command or rec.summary.attach_command,
                updated_at=env.ts,
            )
            return

        if isinstance(ev, UserMessageMuxEvent):
            rec.upsert_item(TranscriptItem(
                item_id=ev.item_id,
                kind='user',
                created_at=env.ts,
                text=ev.text,
                source=ev.source,
            ))
            return

        if isinstance(ev, AssistantStartMuxEvent):
            rec.upsert_item(TranscriptItem(
                item_id=ev.item_id,
                kind='assistant',
                created_at=env.ts,
                text='',
                streaming=True,
            ))
            return

        if isinstance(ev, AssistantDeltaMuxEvent):
            if (idx := rec.item_indices.get(ev.item_id)) is not None:
                cur = rec.items[idx]
                rec.items[idx] = dc.replace(cur, text=cur.text + ev.text, streaming=True)
            else:
                rec.upsert_item(TranscriptItem(
                    item_id=ev.item_id,
                    kind='assistant',
                    created_at=env.ts,
                    text=ev.text,
                    streaming=True,
                ))
            return

        if isinstance(ev, AssistantEndMuxEvent):
            if (idx := rec.item_indices.get(ev.item_id)) is not None:
                cur = rec.items[idx]
                rec.items[idx] = dc.replace(cur, text=ev.text if ev.text is not None else cur.text, streaming=False)
            elif ev.text:
                rec.upsert_item(TranscriptItem(
                    item_id=ev.item_id,
                    kind='assistant',
                    created_at=env.ts,
                    text=ev.text,
                    streaming=False,
                ))
            if not is_selected:
                rec.unread += 1
            return

        if isinstance(ev, ThoughtDeltaMuxEvent):
            if (idx := rec.item_indices.get(ev.item_id)) is not None:
                cur = rec.items[idx]
                rec.items[idx] = dc.replace(cur, text=cur.text + ev.text, streaming=True)
            else:
                rec.upsert_item(TranscriptItem(
                    item_id=ev.item_id,
                    kind='thought',
                    created_at=env.ts,
                    text=ev.text,
                    streaming=True,
                ))
            return

        if isinstance(ev, ToolCallMuxEvent):
            rec.upsert_item(TranscriptItem(
                item_id=ev.item_id,
                kind='tool',
                created_at=env.ts,
                tool=ToolCallRecord(
                    tool_call_id=ev.tool_call_id,
                    name=ev.name,
                    title=ev.title,
                    kind=ev.kind,
                    status=ev.status,
                    raw_input=ev.raw_input,
                    raw_output=ev.raw_output,
                    diffs=ev.diffs,
                    locations=ev.locations,
                    is_error=ev.is_error,
                ),
            ))
            return

        if isinstance(ev, PlanUpdateMuxEvent):
            rec.summary = dc.replace(rec.summary, plan=ev.steps)
            return

        if isinstance(ev, PermissionRequestedMuxEvent):
            cur_perms = [p for p in rec.summary.pending_permissions if p.permission_id != ev.request.permission_id]
            cur_perms.append(ev.request)
            rec.summary = dc.replace(rec.summary, pending_permissions=tuple(cur_perms))
            rec.upsert_item(TranscriptItem(
                item_id=ev.item_id,
                kind='permission',
                created_at=env.ts,
                text=ev.request.title,
                permission=ev.request,
            ))
            if not is_selected:
                rec.unread += 1
            return

        if isinstance(ev, PermissionResolvedMuxEvent):
            cur_perms = [p for p in rec.summary.pending_permissions if p.permission_id != ev.permission_id]
            rec.summary = dc.replace(rec.summary, pending_permissions=tuple(cur_perms))
            for i, it in enumerate(rec.items):
                if it.kind == 'permission' and it.permission and it.permission.permission_id == ev.permission_id:
                    rec.items[i] = dc.replace(it, permission_resolved='allowed' if ev.allow else 'denied')
                    break
            return

        if isinstance(ev, UsageUpdateMuxEvent):
            rec.summary = dc.replace(rec.summary, usage=ev.usage, model=ev.usage.model or rec.summary.model)
            return

        if isinstance(ev, ScreenUpdatedMuxEvent):
            rec.screen = ev.screen
            rec.summary = dc.replace(rec.summary, has_screen=True)
            return

        if isinstance(ev, NoticeMuxEvent):
            rec.upsert_item(TranscriptItem(
                item_id=ev.item_id,
                kind='notice',
                created_at=env.ts,
                text=ev.text,
                level=ev.level,
            ))
            return

        if isinstance(ev, TurnEndMuxEvent) and not is_selected:
            rec.unread += 1
