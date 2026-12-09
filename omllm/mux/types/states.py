import enum
import typing as ta

from omcore import marshal as msh


##


class SessionState(enum.StrEnum):
    CREATED = 'created'
    STARTING = 'starting'
    IDLE = 'idle'
    BUSY = 'busy'
    WAITING_PERMISSION = 'waiting_permission'
    STOPPING = 'stopping'
    STOPPED = 'stopped'
    ERROR = 'error'

    @property
    def is_live(self) -> bool:
        return self in (
            SessionState.STARTING,
            SessionState.IDLE,
            SessionState.BUSY,
            SessionState.WAITING_PERMISSION,
        )

    @property
    def is_terminal(self) -> bool:
        return self in (
            SessionState.STOPPED,
            SessionState.ERROR,
        )


msh.global_config_registry().update(
    SessionState,
    msh.MarshalVia(msh.EnumValueMarshaler(SessionState)),
    msh.UnmarshalVia(msh.EnumValueUnmarshaler(SessionState)),
)


DriverKind: ta.TypeAlias = ta.Literal[
    'acp',
    'tmux',
    'pty',
]


HarnessKind: ta.TypeAlias = ta.Literal[
    'claude',
    'codex',
    'pi',
    'generic',
]


TurnSource: ta.TypeAlias = ta.Literal[
    'web',
    'tui',
    'telegram',
    'api',
    'external',
]


ToolStatus: ta.TypeAlias = ta.Literal[
    'pending',
    'in_progress',
    'completed',
    'failed',
    'cancelled',
]


PermissionOptionKind: ta.TypeAlias = ta.Literal[
    'allow_once',
    'allow_always',
    'reject_once',
    'reject_always',
    'custom',
]
