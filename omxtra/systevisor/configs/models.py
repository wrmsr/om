# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import enum
import typing as ta

from omcore.lite.dataclasses import install_dataclass_kw_only_init


##


class UnitKind(enum.Enum):
    SERVICE = 'service'
    ONESHOT = 'oneshot'


class RestartMode(enum.Enum):
    NEVER = 'never'
    UNEXPECTED = 'unexpected'
    ALWAYS = 'always'


class SignalScope(enum.Enum):
    PROCESS = 'process'
    SESSION = 'session'


class StdinMode(enum.Enum):
    DEVNULL = 'devnull'
    INHERIT = 'inherit'
    FILE = 'file'


class OutputMode(enum.Enum):
    CAPTURE = 'capture'
    FILE = 'file'
    INHERIT = 'inherit'
    DEVNULL = 'devnull'
    STDOUT = 'stdout'


class DependencyCondition(enum.Enum):
    STARTED = 'started'
    RUNNING = 'running'
    READY = 'ready'
    COMPLETED = 'completed'


class DependencyFollow(enum.Enum):
    STOP = 'stop'
    RESTART = 'restart'
    FAILURE = 'failure'


class HealthRole(enum.Enum):
    STARTUP = 'startup'
    READINESS = 'readiness'
    LIVENESS = 'liveness'


class HealthProbeKind(enum.Enum):
    PROCESS = 'process'
    TCP = 'tcp'
    HTTP = 'http'
    COMMAND = 'command'
    LOG_ACTIVITY = 'log_activity'


class HealthRecovery(enum.Enum):
    NONE = 'none'
    RESTART = 'restart'
    STOP = 'stop'


class ScheduleActionKind(enum.Enum):
    START = 'start'
    STOP = 'stop'
    RESTART = 'restart'
    SHUTDOWN = 'shutdown'


class ScheduleTargetKind(enum.Enum):
    UNIT = 'unit'
    COLLECTION = 'collection'
    INSTANCE = 'instance'


class ScheduleMissedPolicy(enum.Enum):
    SKIP = 'skip'
    LATEST = 'latest'
    ALL = 'all'


class ScheduleConcurrencyPolicy(enum.Enum):
    ALLOW = 'allow'
    SKIP = 'skip'


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class NamespaceConfig:
    mount: bool = False
    ipc: bool = False
    uts: bool = False
    network: bool = False
    cgroup: bool = False
    hostname: ta.Optional[str] = None


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class CgroupConfig:
    enabled: bool = False
    cpu_weight: ta.Optional[int] = None
    cpu_quota_usec: ta.Optional[int] = None
    cpu_period_usec: int = 100_000
    memory_low_bytes: ta.Optional[int] = None
    memory_high_bytes: ta.Optional[int] = None
    memory_max_bytes: ta.Optional[int] = None
    pids_max: ta.Optional[int] = None


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class UnitResourcesConfig:
    observe: bool = True
    cgroup: CgroupConfig = dc.field(default_factory=CgroupConfig)
    namespaces: NamespaceConfig = dc.field(default_factory=NamespaceConfig)
    inherited_sockets: ta.Sequence[str] = ()


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class ExecConfig:
    argv: ta.Sequence[str] = ()
    executable: ta.Optional[str] = None
    working_directory: ta.Optional[str] = None
    umask: ta.Optional[int] = None
    environment: ta.Mapping[str, str] = dc.field(default_factory=dict)
    inherit_environment: bool = True


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class IdentityConfig:
    user: ta.Optional[str] = None
    uid: ta.Optional[int] = None
    group: ta.Optional[str] = None
    gid: ta.Optional[int] = None
    supplementary_groups: ta.Sequence[str] = ()
    init_groups: bool = True
    set_home: bool = False


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class RestartConfig:
    mode: RestartMode = RestartMode.UNEXPECTED
    expected_exit_codes: ta.Sequence[int] = (0,)
    start_secs: float = 1.
    start_retries: int = 3
    backoff_initial_secs: float = 1.
    backoff_multiplier: float = 2.
    backoff_max_secs: float = 60.


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class StopConfig:
    signal: str = 'TERM'
    timeout_secs: float = 10.
    kill_signal: str = 'KILL'
    scope: SignalScope = SignalScope.PROCESS
    kill_scope: ta.Optional[SignalScope] = None


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class UnitSignalsConfig:
    forward: ta.Mapping[str, str] = dc.field(default_factory=dict)
    scope: SignalScope = SignalScope.PROCESS


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class InputConfig:
    mode: StdinMode = StdinMode.DEVNULL
    file: ta.Optional[str] = None


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class OutputConfig:
    mode: OutputMode = OutputMode.CAPTURE
    file: ta.Optional[str] = None
    append: bool = True
    max_bytes: int = 50 * 1024 * 1024
    backups: int = 10
    back_buffer_bytes: int = 1024 * 1024
    emit_events: bool = False
    syslog: bool = False
    strip_ansi: ta.Optional[bool] = None


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class StdioConfig:
    stdin: InputConfig = dc.field(default_factory=InputConfig)
    stdout: OutputConfig = dc.field(default_factory=OutputConfig)
    stderr: OutputConfig = dc.field(default_factory=OutputConfig)
    redirect_stderr: bool = False


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class RequirementConfig:
    condition: DependencyCondition
    follow: ta.Sequence[DependencyFollow] = ()


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class DependenciesConfig:
    requires: ta.Mapping[str, RequirementConfig] = dc.field(default_factory=dict)
    wants: ta.Sequence[str] = ()
    after: ta.Sequence[str] = ()
    before: ta.Sequence[str] = ()


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class HealthProbeConfig:
    name: str
    role: HealthRole
    kind: HealthProbeKind = HealthProbeKind.PROCESS
    initial_delay_secs: float = 0.
    interval_secs: float = 10.
    timeout_secs: float = 3.
    success_threshold: int = 1
    failure_threshold: int = 3
    recovery: HealthRecovery = HealthRecovery.NONE
    argv: ta.Sequence[str] = ()
    url: ta.Optional[str] = None
    method: str = 'GET'
    expected_statuses: ta.Sequence[int] = (200,)
    host: ta.Optional[str] = None
    port: ta.Optional[int] = None
    channel: ta.Optional[str] = None
    max_quiet_secs: ta.Optional[float] = None


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class UnitConfig:
    exec: ExecConfig
    kind: UnitKind = UnitKind.SERVICE
    replicas: int = 1
    replica_start: int = 0
    autostart: bool = True
    # Orders units within a step and is never waited on - see the note on priority in the engine.
    priority: int = 999
    identity: IdentityConfig = dc.field(default_factory=IdentityConfig)
    restart: RestartConfig = dc.field(default_factory=RestartConfig)
    stop: StopConfig = dc.field(default_factory=StopConfig)
    signals: UnitSignalsConfig = dc.field(default_factory=UnitSignalsConfig)
    stdio: StdioConfig = dc.field(default_factory=StdioConfig)
    dependencies: DependenciesConfig = dc.field(default_factory=DependenciesConfig)
    health: ta.Sequence[HealthProbeConfig] = ()
    resources: UnitResourcesConfig = dc.field(default_factory=UnitResourcesConfig)
    tags: ta.Sequence[str] = ()


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class CollectionConfig:
    units: ta.Sequence[str]
    autostart: bool = False
    stop_together: bool = True
    description: ta.Optional[str] = None


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class ScheduleActionConfig:
    kind: ScheduleActionKind
    target_kind: ta.Optional[ScheduleTargetKind] = None
    target: ta.Optional[str] = None


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class ScheduleConfig:
    cron: str
    action: ScheduleActionConfig
    enabled: bool = True
    timezone: str = 'UTC'
    missed: ScheduleMissedPolicy = ScheduleMissedPolicy.SKIP
    max_catch_up: int = 1
    concurrency: ScheduleConcurrencyPolicy = ScheduleConcurrencyPolicy.SKIP


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class ManagerLogConfig:
    level: str = 'INFO'
    file: ta.Optional[str] = None
    max_bytes: int = 50 * 1024 * 1024
    backups: int = 10
    stderr: bool = True
    journald: bool = False


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class ObservationConfig:
    enabled: bool = True
    interval_secs: float = 5.
    retained_runs: int = 128
    emit_events: bool = False


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class CgroupManagerConfig:
    root: ta.Optional[str] = None


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class SelfUpdateConfig:
    enabled: bool = True
    probe_timeout_secs: float = 10.
    quiesce_timeout_secs: float = 10.
    response_grace_secs: float = .1


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class ManagerConfig:
    identifier: str = 'systevisor'
    foreground: bool = True
    user: ta.Optional[str] = None
    group: ta.Optional[str] = None
    umask: int = 0o22
    working_directory: ta.Optional[str] = None
    pid_file: ta.Optional[str] = None
    state_directory: ta.Optional[str] = None
    child_log_directory: ta.Optional[str] = None
    retained_child_log_runs: int = 2
    min_fds: int = 1024
    min_procs: int = 200
    cleanup_auto_logs: bool = True
    strip_ansi: bool = False
    process_title: ta.Optional[str] = 'systevisor'
    subreaper: bool = True
    reap_unknown_children: bool = True
    log: ManagerLogConfig = dc.field(default_factory=ManagerLogConfig)
    observation: ObservationConfig = dc.field(default_factory=ObservationConfig)
    cgroups: CgroupManagerConfig = dc.field(default_factory=CgroupManagerConfig)
    self_update: SelfUpdateConfig = dc.field(default_factory=SelfUpdateConfig)


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class ApiConfig:
    unix_socket: ta.Optional[str] = None
    unix_socket_mode: int = 0o600
    tcp_host: ta.Optional[str] = None
    tcp_port: ta.Optional[int] = None
    allow_remote: bool = False
    event_backlog: int = 4096
    stream_queue_bytes: int = 1024 * 1024


@install_dataclass_kw_only_init()
@dc.dataclass(frozen=True)
class Config:
    schema_version: int = 1
    manager: ManagerConfig = dc.field(default_factory=ManagerConfig)
    api: ApiConfig = dc.field(default_factory=ApiConfig)
    units: ta.Mapping[str, UnitConfig] = dc.field(default_factory=dict)
    collections: ta.Mapping[str, CollectionConfig] = dc.field(default_factory=dict)
    schedules: ta.Mapping[str, ScheduleConfig] = dc.field(default_factory=dict)
    variables: ta.Mapping[str, ta.Any] = dc.field(default_factory=dict)
