# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import dataclasses as dc
import enum
import os
import typing as ta

from omcore.lite.abstract import Abstract

from ..handoff.spi import HandoffError


##


class SelfUpdateError(HandoffError):
    pass


class SelfUpdatePhase(enum.Enum):
    IDLE = 'idle'
    PROBING = 'probing'
    QUIESCING = 'quiescing'
    PREPARED = 'prepared'
    EXECUTING = 'executing'
    FAILED = 'failed'


@dc.dataclass(frozen=True)
class SelfUpdateProbeResult:
    protocol_version: int
    accepted: bool
    target_digest: str
    message: ta.Optional[str] = None


@dc.dataclass(frozen=True)
class SelfUpdateState:
    state_schema_version: int
    phase: SelfUpdatePhase
    operation_id: ta.Optional[str]
    source_path: ta.Optional[str]
    source_sha256: ta.Optional[str]
    requested_at: ta.Optional[float]
    probe_run_id: ta.Optional[int]
    deadline_at: ta.Optional[float]
    message: ta.Optional[str]


class SelfUpdateExecBackend(Abstract):
    @abc.abstractmethod
    def execve(
            self,
            executable: str,
            argv: ta.Sequence[str],
            environment: ta.Mapping[str, str],
    ) -> ta.NoReturn:
        raise NotImplementedError


class PosixSelfUpdateExecBackend(SelfUpdateExecBackend):
    def execve(
            self,
            executable: str,
            argv: ta.Sequence[str],
            environment: ta.Mapping[str, str],
    ) -> ta.NoReturn:
        os.execve(executable, tuple(argv), dict(environment))
