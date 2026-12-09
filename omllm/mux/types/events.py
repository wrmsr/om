"""
Closed family of multiplexer events streamed over the hub event bus, persisted to JSONL, and forwarded over SSE to the
Web UI, remote TUI clients, and Telegram bridge.
"""
import typing as ta

from omcore import dataclasses as dc
from omcore import lang
from omcore import marshal as msh

from .messages import PermissionRequest
from .messages import PlanStep
from .messages import SessionSummary
from .messages import TokenUsage
from .messages import ToolDiff
from .screen import ScreenSnapshot
from .states import SessionState
from .states import ToolStatus
from .states import TurnSource


##


def _mux_event_options(cls):
    return msh.update_object_options(
        field_defaults=msh.FieldOptions(omit_if=lang.is_none),
    )(cls)


@msh.set_polymorphic(
    type_tagging=msh.FieldTypeTagging('type'),
    naming='snake',
    suffix_stripping='required',
)
@dc.dataclass(frozen=True)
class MuxEvent(lang.Abstract, lang.Sealed):
    pass


##
# Session lifecycle


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class SessionCreatedMuxEvent(MuxEvent):
    summary: SessionSummary


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class SessionStateMuxEvent(MuxEvent):
    state: SessionState
    previous_state: SessionState
    error: str | None = None
    attach_command: ta.Sequence[str] | None = None


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class SessionRemovedMuxEvent(MuxEvent):
    pass


##
# Conversation & turn lifecycle


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class UserMessageMuxEvent(MuxEvent):
    item_id: str
    text: str
    source: TurnSource = 'web'


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class TurnStartMuxEvent(MuxEvent):
    turn_id: str


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class AssistantStartMuxEvent(MuxEvent):
    item_id: str


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class AssistantDeltaMuxEvent(MuxEvent):
    item_id: str
    text: str


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class AssistantEndMuxEvent(MuxEvent):
    item_id: str
    text: str | None = None


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class ThoughtDeltaMuxEvent(MuxEvent):
    item_id: str
    text: str


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class TurnEndMuxEvent(MuxEvent):
    turn_id: str
    stop_reason: str = 'end_turn'
    final_text: str | None = None
    error: str | None = None


##
# Tools, plans, permissions, usage


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class ToolCallMuxEvent(MuxEvent):
    item_id: str
    tool_call_id: str
    name: str
    title: str
    kind: str = 'other'
    status: ToolStatus = 'pending'
    raw_input: str | None = None
    raw_output: str | None = None
    diffs: ta.Sequence[ToolDiff] = ()
    locations: ta.Sequence[str] = ()
    is_error: bool = False


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class PlanUpdateMuxEvent(MuxEvent):
    steps: ta.Sequence[PlanStep]


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class PermissionRequestedMuxEvent(MuxEvent):
    item_id: str
    request: PermissionRequest


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class PermissionResolvedMuxEvent(MuxEvent):
    permission_id: str
    option_id: str | None = None
    allow: bool = False
    source: TurnSource = 'web'


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class UsageUpdateMuxEvent(MuxEvent):
    usage: TokenUsage


##
# Screen & system


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class ScreenUpdatedMuxEvent(MuxEvent):
    screen: ScreenSnapshot


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class NoticeMuxEvent(MuxEvent):
    item_id: str
    level: ta.Literal['info', 'warning', 'error'] = 'info'
    text: str


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class ShutdownMuxEvent(MuxEvent):
    pass


##


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_mux_event_options
class MuxEventEnvelope(lang.Final):
    seq: int
    ts: float
    session_id: str | None = None
    event: MuxEvent
