# @om-lite
# ruff: noqa: PYI034 SLF001 UP006 UP007 UP037 UP045
import abc
import dataclasses as dc
import enum
import os
import os.path
import types
import typing as ta

from omcore.lite.abstract import Abstract

from ..configs.models import SignalScope
from ..configs.snapshots import DesiredInstanceSpec
from ..utils.identities import HealthCheckId
from ..utils.identities import InstanceId
from ..utils.identities import RunId


##


class OwnedProcessStatus(enum.Enum):
    SPAWNING = 'spawning'
    RUNNING = 'running'
    EXIT_OBSERVED = 'exit_observed'
    REAPED = 'reaped'


class OwnedProcessPurpose(enum.Enum):
    SERVICE = 'service'
    HEALTH_COMMAND = 'health_command'
    SELF_UPDATE_PROBE = 'self_update_probe'


class ProcessOutputChannel(enum.Enum):
    STDOUT = 'stdout'
    STDERR = 'stderr'


class ProcessError(Exception):
    pass


class ProcessOwnershipError(ProcessError):
    pass


class ProcessSpawnError(ProcessError):
    pass


class ChildPidProvider(Abstract):
    @abc.abstractmethod
    def child_pids(self) -> ta.Sequence[int]:
        raise NotImplementedError


class SystemChildPidProvider(ChildPidProvider):
    def child_pids(self) -> ta.Sequence[int]:
        if not os.path.isdir('/proc/self/task'):
            return ()
        path = f'/proc/self/task/{os.getpid()}/children'
        try:
            with open(path, encoding='utf-8') as children_file:
                raw = children_file.read()
        except OSError:
            return ()
        return tuple(int(value) for value in raw.split() if value.isdigit() and int(value) > 0)


@dc.dataclass(frozen=True)
class ResolvedIdentity:
    uid: ta.Optional[int]
    gid: ta.Optional[int]
    groups: ta.Optional[ta.Sequence[int]]
    user_name: ta.Optional[str]
    home: ta.Optional[str]


@dc.dataclass(frozen=True)
class ChildContext:
    run_id: RunId
    instance_id: InstanceId
    spec: DesiredInstanceSpec
    identity: ResolvedIdentity
    environment: ta.Mapping[str, str]


class ChildModifier:
    @property
    def modifier_order(self) -> int:
        return 50

    def parent_prepare(self, context: ChildContext) -> None:
        pass

    def parent_spawned(self, context: ChildContext, pid: int) -> None:
        pass

    def parent_spawn_failed(self, context: ChildContext) -> None:
        pass

    def parent_retired(self, context: ChildContext) -> None:
        pass

    def preserved_fds(self, context: ChildContext) -> ta.Sequence[int]:
        return ()

    def reserved_child_fds(self, context: ChildContext) -> ta.Sequence[int]:
        return ()

    def child_environment(self, context: ChildContext) -> ta.Mapping[str, str]:
        return {}

    def before_identity(self, context: ChildContext) -> None:
        pass

    def after_identity(self, context: ChildContext) -> None:
        pass


ChildModifiers = ta.NewType('ChildModifiers', ta.Sequence[ChildModifier])


@dc.dataclass()
class PreparedProcessFds:
    stdin_child_fd: ta.Optional[int]
    stdout_child_fd: ta.Optional[int]
    stdout_parent_fd: ta.Optional[int]
    stderr_child_fd: ta.Optional[int]
    stderr_parent_fd: ta.Optional[int]
    exec_error_parent_fd: int
    exec_error_child_fd: int

    def all_fds(self) -> ta.Sequence[int]:
        return tuple({
            fd
            for fd in (
                self.stdin_child_fd,
                self.stdout_child_fd,
                self.stdout_parent_fd,
                self.stderr_child_fd,
                self.stderr_parent_fd,
                self.exec_error_parent_fd,
                self.exec_error_child_fd,
            )
            if fd is not None
        })


@dc.dataclass(frozen=True)
class PreparedProcess:
    run_id: RunId
    instance_id: InstanceId
    spec: DesiredInstanceSpec
    identity: ResolvedIdentity
    environment: ta.Mapping[str, str]
    fds: PreparedProcessFds
    max_fd: int
    isolate_session: bool


@dc.dataclass(frozen=True)
class OwnedProcessState:
    state_schema_version: int
    run_id: RunId
    instance_id: InstanceId
    pid: int
    pidfd: ta.Optional[int]
    session_requested: bool
    session_id: ta.Optional[int]
    birth_identity: ta.Optional[str]
    status: OwnedProcessStatus
    stdout_fd: ta.Optional[int]
    stderr_fd: ta.Optional[int]
    exec_error_fd: ta.Optional[int]
    return_code: ta.Optional[int]
    signal_lease_count: int
    purpose: OwnedProcessPurpose
    health_check_id: ta.Optional[HealthCheckId]
    observe_resources: bool


@dc.dataclass()
class OwnedProcess:
    run_id: RunId
    instance_id: InstanceId
    pid: int
    pidfd: ta.Optional[int]
    session_requested: bool
    session_id: ta.Optional[int]
    birth_identity: ta.Optional[str]
    status: OwnedProcessStatus
    stdout_fd: ta.Optional[int]
    stderr_fd: ta.Optional[int]
    exec_error_fd: ta.Optional[int]
    exec_error_buffer: bytearray = dc.field(default_factory=bytearray)
    return_code: ta.Optional[int] = None
    signal_lease_count: int = 0
    exit_reported: bool = False
    purpose: OwnedProcessPurpose = OwnedProcessPurpose.SERVICE
    health_check_id: ta.Optional[HealthCheckId] = None
    child_context: ta.Optional[ChildContext] = None
    observe_resources: bool = True

    def snapshot(self) -> OwnedProcessState:
        return OwnedProcessState(
            state_schema_version=3,
            run_id=self.run_id,
            instance_id=self.instance_id,
            pid=self.pid,
            pidfd=self.pidfd,
            session_requested=self.session_requested,
            session_id=self.session_id,
            birth_identity=self.birth_identity,
            status=self.status,
            stdout_fd=self.stdout_fd,
            stderr_fd=self.stderr_fd,
            exec_error_fd=self.exec_error_fd,
            return_code=self.return_code,
            signal_lease_count=self.signal_lease_count,
            purpose=self.purpose,
            health_check_id=self.health_check_id,
            observe_resources=self.observe_resources,
        )


@dc.dataclass(frozen=True)
class ProcessSpawned:
    state: OwnedProcessState


@dc.dataclass(frozen=True)
class ProcessExecResult:
    run_id: RunId
    succeeded: bool
    message: ta.Optional[str] = None


@dc.dataclass(frozen=True)
class ObservedProcessExit:
    run_id: RunId
    instance_id: InstanceId
    return_code: int


@dc.dataclass(frozen=True)
class UnknownProcessExit:
    pid: int
    return_code: int


@dc.dataclass(frozen=True)
class ProcessRetirement:
    state: OwnedProcessState
    stdout_fd: ta.Optional[int]
    stderr_fd: ta.Optional[int]


@dc.dataclass(frozen=True)
class SignalDelivery:
    run_id: RunId
    signal: int
    scope: SignalScope
    delivered: bool


class SignalLease:
    def __init__(
            self,
            manager: ta.Any,
            process: OwnedProcess,
            *,
            allow_observed_exit: bool,
    ) -> None:
        super().__init__()

        self._manager = manager
        self._process = process
        self._allow_observed_exit = allow_observed_exit
        self._active = True

    @property
    def run_id(self) -> RunId:
        return self._process.run_id

    @property
    def active(self) -> bool:
        return self._active

    def release(self) -> None:
        if not self._active:
            raise ProcessOwnershipError('signal lease was already released')
        self._manager._release_signal_lease(self)
        self._active = False

    def __enter__(self) -> 'SignalLease':
        if not self._active:
            raise ProcessOwnershipError('signal lease is not active')
        return self

    def __exit__(
            self,
            exc_type: ta.Optional[ta.Type[BaseException]],
            exc_val: ta.Optional[BaseException],
            exc_tb: ta.Optional[types.TracebackType],
    ) -> None:
        self.release()


class ProcessSignalBackend(Abstract):
    @abc.abstractmethod
    def send_process(self, lease: SignalLease, signal_number: int) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    def send_session(self, lease: SignalLease, signal_number: int) -> bool:
        raise NotImplementedError
