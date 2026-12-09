import enum
import typing as ta

from omcore import dataclasses as dc
from omcore import lang
from omcore import marshal as msh

from .states import DriverKind
from .states import HarnessKind


##


def _spec_marshal_options(cls):
    return msh.update_object_options(
        field_defaults=msh.FieldOptions(omit_if=lang.is_none),
    )(cls)


class ContainerLifecycleMode(enum.StrEnum):
    # Attach to an already-running container (e.g. a long-lived dockerdev).
    ATTACH_EXISTING = 'attach_existing'

    # Create a dedicated container for this session and remove it on stop.
    EPHEMERAL_SESSION = 'ephemeral_session'


msh.global_config_registry().update(
    ContainerLifecycleMode,
    msh.MarshalVia(msh.EnumValueMarshaler(ContainerLifecycleMode)),
    msh.UnmarshalVia(msh.EnumValueUnmarshaler(ContainerLifecycleMode)),
)


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_spec_marshal_options
class DockerMount(lang.Final):
    source: str
    target: str
    read_only: bool = False


@msh.set_polymorphic(
    type_tagging=msh.FieldTypeTagging('type'),
    naming='snake',
    suffix_stripping='required',
)
@dc.dataclass(frozen=True)
class ExecutionTarget(lang.Abstract, lang.Sealed):
    pass


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_spec_marshal_options
class LocalExecutionTarget(ExecutionTarget, lang.Final):
    pass


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_spec_marshal_options
class DockerExecutionTarget(ExecutionTarget, lang.Final):
    # Container name or ID (for ATTACH_EXISTING, or explicit name for EPHEMERAL_SESSION).
    container: str

    # Image to create from when lifecycle_mode == EPHEMERAL_SESSION.
    image: str | None = None

    lifecycle_mode: ContainerLifecycleMode = ContainerLifecycleMode.ATTACH_EXISTING

    user: str | None = None
    workdir: str | None = None
    docker_bin: str = 'docker'

    # Host -> container bind mounts (also used by ContainerPathMapper to locate host-readable JSONL logs).
    mounts: ta.Sequence[DockerMount] = ()

    # Host env var names forwarded by name only (`-e NAME`) so secret values do not appear in argv.
    env_passthrough: ta.Sequence[str] = ()

    # Explicit KEY=VALUE container environment variables.
    env: ta.Mapping[str, str] = dc.field(default_factory=dict)

    extra_exec_flags: ta.Sequence[str] = ()
    extra_create_flags: ta.Sequence[str] = ()

    # Optional network setting for EPHEMERAL_SESSION (e.g. 'bridge', 'none').
    network: str | None = None

    # Keep ephemeral container on stop for post-mortem debugging.
    keep_container: bool = False


##


@msh.set_polymorphic(
    type_tagging=msh.FieldTypeTagging('type'),
    naming='snake',
    suffix_stripping='required',
)
@dc.dataclass(frozen=True)
class DriverConfig(lang.Abstract, lang.Sealed):
    pass


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_spec_marshal_options
class AcpDriverConfig(DriverConfig, lang.Final):
    argv: ta.Sequence[str]
    env: ta.Mapping[str, str] = dc.field(default_factory=dict)
    protocol_version: int = 1
    startup_timeout_s: float = 30.
    request_timeout_s: float = 300.
    prompt_timeout_s: float = 3600.
    # Optional existing ACP session ID to resume via session/load.
    resume_session_id: str | None = None


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_spec_marshal_options
class TuiDriverConfig(DriverConfig, lang.Final):
    argv: ta.Sequence[str]
    transport: ta.Literal['tmux', 'pty'] = 'tmux'
    env: ta.Mapping[str, str] = dc.field(default_factory=dict)

    rows: int = 40
    cols: int = 120
    term: str = 'xterm-256color'

    # Analyzer profile name: 'claude', 'codex', or 'generic'.
    analyzer: str = 'generic'

    # Optional regex overrides for generic blackbox TUI harnesses.
    prompt_pattern: str | None = None
    busy_pattern: str | None = None
    permission_pattern: str | None = None

    # Optional JSONL session log parser ('claude', 'codex', 'generic', or None for pure screen-scraping).
    log_parser: str | None = None

    # Directory (or explicit file path) where harness writes JSONL session logs (interpreted on target).
    log_root: str | None = None

    # Polling intervals & quiescence tuning.
    screen_poll_interval_s: float = 0.15
    log_poll_interval_s: float = 0.25
    quiescence_s: float = 0.6
    startup_timeout_s: float = 20.

    # Optional tmux server socket name (isolates mux sessions from user's personal tmux server when desired).
    tmux_socket: str | None = None
    tmux_bin: str = 'tmux'


##


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_spec_marshal_options
class SessionSpec(lang.Final):
    name: str
    harness: HarnessKind
    driver_kind: DriverKind
    cwd: str
    driver: DriverConfig
    target: ExecutionTarget = dc.field(default_factory=LocalExecutionTarget)
    preset: str | None = None
    model: str | None = None
    tags: ta.Sequence[str] = ()
    auto_notify: bool = True


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
@_spec_marshal_options
class HarnessPreset(lang.Final):
    name: str
    title: str
    description: str
    harness: HarnessKind
    driver_kind: DriverKind
    default_argv: ta.Sequence[str]
    analyzer: str | None = None
    log_parser: str | None = None
    default_log_root: str | None = None
    default_env: ta.Mapping[str, str] = dc.field(default_factory=dict)
    is_fake: bool = False
