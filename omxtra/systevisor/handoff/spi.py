# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import dataclasses as dc
import os.path
import typing as ta

from omcore.lite.abstract import Abstract


##


HANDOFF_PROTOCOL_VERSION = 1


class HandoffError(RuntimeError):
    pass


class HandoffSectionError(HandoffError):
    pass


@dc.dataclass(frozen=True)
class HandoffFdRecord:
    key: str
    fd: int
    kind: str
    meta: ta.Mapping[str, ta.Any] = dc.field(default_factory=dict)


class HandoffFdTable:
    def __init__(self, records: ta.Sequence[HandoffFdRecord] = ()) -> None:
        super().__init__()

        self._by_key: ta.Dict[str, HandoffFdRecord] = {}
        self._by_fd: ta.Dict[int, HandoffFdRecord] = {}
        for record in records:
            self.add(record)

    def add(self, record: HandoffFdRecord) -> HandoffFdRecord:
        if not record.key:
            raise HandoffError('handoff fd key must be non-empty')
        if record.fd < 0:
            raise HandoffError(f'handoff fd {record.key!r} must be non-negative: {record.fd}')
        if record.key in self._by_key:
            raise HandoffError(f'duplicate handoff fd key: {record.key!r}')
        if record.fd in self._by_fd:
            existing = self._by_fd[record.fd]
            raise HandoffError(
                f'duplicate handoff fd {record.fd}: {existing.key!r} and {record.key!r}',
            )
        self._by_key[record.key] = record
        self._by_fd[record.fd] = record
        return record

    def register(
            self,
            key: str,
            fd: int,
            *,
            kind: str,
            meta: ta.Optional[ta.Mapping[str, ta.Any]] = None,
    ) -> HandoffFdRecord:
        return self.add(HandoffFdRecord(
            key=key,
            fd=fd,
            kind=kind,
            meta=dict(meta) if meta is not None else {},
        ))

    def get(self, key: str) -> ta.Optional[HandoffFdRecord]:
        return self._by_key.get(key)

    def require(self, key: str, *, kind: ta.Optional[str] = None) -> HandoffFdRecord:
        record = self._by_key.get(key)
        if record is None:
            raise HandoffError(f'missing handoff fd: {key!r}')
        if kind is not None and record.kind != kind:
            raise HandoffError(f'handoff fd {key!r} has kind {record.kind!r}, expected {kind!r}')
        return record

    def by_kind(self, kind: str) -> ta.Tuple[HandoffFdRecord, ...]:
        return tuple(record for record in self._by_key.values() if record.kind == kind)

    def records(self) -> ta.Tuple[HandoffFdRecord, ...]:
        return tuple(self._by_key.values())

    def fd_numbers(self) -> ta.Tuple[int, ...]:
        return tuple(record.fd for record in self._by_key.values())


@dc.dataclass(frozen=True)
class HandoffSection:
    name: str
    version: int
    critical: bool
    data: ta.Mapping[str, ta.Any]


@dc.dataclass(frozen=True)
class HandoffEnvelope:
    protocol_version: int
    handoff_id: str
    mode: str
    startup_collection: ta.Optional[str]
    source_image: str
    source_digest: str
    target_image: str
    target_digest: str
    workspace_dir: str
    probe: bool
    fds: ta.Tuple[HandoffFdRecord, ...]
    sections: ta.Mapping[str, HandoffSection]
    manager_pid: int = 0
    operation_id: str = ''
    created_at: float = 0.
    resume_argv: ta.Tuple[str, ...] = ()


@dc.dataclass()
class HandoffExportContext:
    handoff_id: str
    mode: str
    startup_collection: ta.Optional[str]
    workspace_dir: str
    probe: bool
    fds: HandoffFdTable = dc.field(default_factory=HandoffFdTable)

    def sidecar_path(self, name: str) -> str:
        return os.path.join(self.workspace_dir, f'sidecar-{name}')


@dc.dataclass()
class HandoffRestoreContext:
    envelope: HandoffEnvelope
    fds: HandoffFdTable
    probe: bool = False
    rollback: bool = False
    completion_error: ta.Optional[str] = None
    shared: ta.Dict[str, ta.Any] = dc.field(default_factory=dict)

    def sidecar_path(self, name: str) -> str:
        return os.path.join(self.envelope.workspace_dir, f'sidecar-{name}')


class HandoffParticipant(Abstract):
    """
    Subsystem-owned self-update handoff hook.

    Each subsystem implements this interface, contributes itself to the HandoffParticipants injector array, and owns
    its own minimal forward-tolerant wire representation and file descriptor registrations. The selfupdate package
    itself never imports or inspects subsystem internals.
    """

    @property
    @abc.abstractmethod
    def handoff_section(self) -> str:
        raise NotImplementedError

    @property
    def handoff_order(self) -> int:
        return 50

    @property
    def handoff_critical(self) -> bool:
        return True

    def handoff_quiesce(self) -> None:
        pass

    def handoff_unquiesce(self) -> None:
        pass

    def handoff_blockers(self) -> ta.Sequence[str]:
        return ()

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        return None

    def handoff_validate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        pass

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        pass

    def handoff_post_resume(self, ctx: HandoffRestoreContext) -> None:
        pass


HandoffParticipants = ta.NewType('HandoffParticipants', ta.Sequence[HandoffParticipant])


@dc.dataclass(frozen=True)
class HandoffSubprocessExit:
    run_id: int
    return_code: ta.Optional[int]
    exec_error: ta.Optional[str] = None


class HandoffSubprocessRunner(Abstract):
    """Minimal SPI allowing self-update probing to run a managed subprocess without importing runtime/."""

    @abc.abstractmethod
    def spawn(
            self,
            argv: ta.Sequence[str],
            on_exit: ta.Callable[[HandoffSubprocessExit], None],
    ) -> int:
        raise NotImplementedError

    @abc.abstractmethod
    def kill(self, run_id: int) -> None:
        raise NotImplementedError


class HandoffOperationSink(Abstract):
    """Minimal SPI allowing self-update to create and conclude operations without importing control/."""

    @abc.abstractmethod
    def create_operation(self, kind: str, target: str) -> str:
        raise NotImplementedError

    @abc.abstractmethod
    def finish_operation(
            self,
            operation_id: str,
            status: str,
            *,
            message: ta.Optional[str] = None,
            data: ta.Optional[ta.Mapping[str, ta.Any]] = None,
    ) -> None:
        raise NotImplementedError


class HandoffEventSink(Abstract):
    """Minimal SPI allowing self-update to publish lifecycle events without importing runtime/."""

    @abc.abstractmethod
    def publish(self, topic: str, payload: ta.Any, at: float) -> ta.Any:
        raise NotImplementedError
