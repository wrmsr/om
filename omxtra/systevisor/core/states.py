import enum


##


class ProcessState(enum.Enum):
    STOPPED = 'stopped'
    STARTING = 'starting'
    RUNNING = 'running'
    BACKOFF = 'backoff'
    STOPPING = 'stopping'
    EXITED = 'exited'
    FATAL = 'fatal'
    UNKNOWN = 'unknown'


class DesiredState(enum.Enum):
    ACTIVE = 'active'
    INACTIVE = 'inactive'
    REMOVED = 'removed'


class DesiredOrigin(enum.Enum):
    CONFIG = 'config'
    COLLECTION = 'collection'
    COLLECTION_FAILURE = 'collection_failure'
    DEPENDENCY = 'dependency'
    MANUAL = 'manual'
    SHUTDOWN = 'shutdown'
    HEALTH = 'health'
    FOLLOW = 'follow'


class DeadlineKind(enum.Enum):
    START_STABLE = 'start_stable'
    BACKOFF = 'backoff'
    STOP_ESCALATION = 'stop_escalation'
    HEALTH_PROBE = 'health_probe'


class HealthStatus(enum.Enum):
    UNKNOWN = 'unknown'
    PENDING = 'pending'
    PASSING = 'passing'
    FAILING = 'failing'


class CollectionStatus(enum.Enum):
    INACTIVE = 'inactive'
    STARTING = 'starting'
    READY = 'ready'
    STOPPING = 'stopping'
    DEGRADED = 'degraded'
    FAILED = 'failed'


class UnitChangeKind(enum.Enum):
    NONE = 'none'
    LIVE = 'live'
    RESTART = 'restart'


class SignalReason(enum.Enum):
    STOP = 'stop'
    RESTART = 'restart'
    REMOVE = 'remove'
    SHUTDOWN = 'shutdown'
    ESCALATE = 'escalate'
    FORWARD = 'forward'
