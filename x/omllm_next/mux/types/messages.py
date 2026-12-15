import typing as ta

from omcore import dataclasses as dc
from omcore import lang
from omcore import marshal as msh

from .screen import ScreenSnapshot
from .specs import SessionSpec
from .states import PermissionOptionKind
from .states import SessionState
from .states import ToolStatus
from .states import TurnSource


##


def _msg_marshal_options(cls):
    return msh.update_object_options(
        field_defaults=msh.FieldOptions(omit_if=lang.is_none),
    )(cls)


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_msg_marshal_options
class TokenUsage(lang.Final):
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0
    model: str | None = None

    def add(self, other: TokenUsage) -> TokenUsage:
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cache_creation_tokens=self.cache_creation_tokens + other.cache_creation_tokens,
            model=other.model or self.model,
        )


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_msg_marshal_options
class ToolDiff(lang.Final):
    path: str
    old_text: str | None = None
    new_text: str


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_msg_marshal_options
class ToolCallRecord(lang.Final):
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
@_msg_marshal_options
class PlanStep(lang.Final):
    content: str
    status: ta.Literal['pending', 'in_progress', 'completed'] = 'pending'
    priority: ta.Literal['high', 'medium', 'low'] = 'medium'


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_msg_marshal_options
class PermissionOption(lang.Final):
    option_id: str
    label: str
    kind: PermissionOptionKind = 'custom'
    key: str | None = None


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_msg_marshal_options
class PermissionRequest(lang.Final):
    permission_id: str
    session_id: str
    title: str
    description: str | None = None
    tool_name: str | None = None
    tool_call_id: str | None = None
    preview: str | None = None
    options: ta.Sequence[PermissionOption] = ()
    created_at: float = 0.


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_msg_marshal_options
class PermissionDecision(lang.Final):
    option_id: str | None = None
    allow: bool = False
    source: TurnSource = 'web'


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_msg_marshal_options
class TranscriptItem(lang.Final):
    item_id: str
    kind: ta.Literal['user', 'assistant', 'thought', 'tool', 'notice', 'permission']
    created_at: float
    text: str = ''
    source: TurnSource | None = None
    streaming: bool = False
    tool: ToolCallRecord | None = None
    permission: PermissionRequest | None = None
    permission_resolved: str | None = None
    level: str | None = None


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_msg_marshal_options
class SessionSummary(lang.Final):
    session_id: str
    name: str
    spec: SessionSpec
    state: SessionState
    created_at: float
    updated_at: float
    last_activity_at: float
    model: str | None = None
    usage: TokenUsage = dc.field(default_factory=TokenUsage)
    pending_permissions: ta.Sequence[PermissionRequest] = ()
    plan: ta.Sequence[PlanStep] = ()
    attach_command: ta.Sequence[str] | None = None
    error: str | None = None
    item_count: int = 0
    has_screen: bool = False


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_msg_marshal_options
class SessionDetail(lang.Final):
    summary: SessionSummary
    items: ta.Sequence[TranscriptItem] = ()
    screen: ScreenSnapshot | None = None
