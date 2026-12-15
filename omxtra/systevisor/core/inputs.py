# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import typing as ta

from ..configs.snapshots import ConfigSnapshot
from ..utils.identities import CollectionName
from ..utils.identities import HealthCheckId
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from ..utils.identities import UnitName


##


class EngineInput:
    pass


class EngineCommand(EngineInput):
    pass


class EngineFact(EngineInput):
    pass


@dc.dataclass(frozen=True)
class ApplySnapshotCommand(EngineCommand):
    snapshot: ConfigSnapshot
    request_id: ta.Optional[str] = None


@dc.dataclass(frozen=True)
class SetUnitDesiredCommand(EngineCommand):
    unit_name: UnitName
    active: bool
    request_id: ta.Optional[str] = None


@dc.dataclass(frozen=True)
class SetCollectionDesiredCommand(EngineCommand):
    collection_name: CollectionName
    active: bool
    request_id: ta.Optional[str] = None


@dc.dataclass(frozen=True)
class SetInstanceDesiredCommand(EngineCommand):
    instance_id: InstanceId
    active: bool
    request_id: ta.Optional[str] = None


@dc.dataclass(frozen=True)
class RestartInstanceCommand(EngineCommand):
    instance_id: InstanceId
    request_id: ta.Optional[str] = None


@dc.dataclass(frozen=True)
class ShutdownCommand(EngineCommand):
    request_id: ta.Optional[str] = None


@dc.dataclass(frozen=True)
class ForwardSignalCommand(EngineCommand):
    signal: str


@dc.dataclass(frozen=True)
class SpawnSucceededFact(EngineFact):
    run_id: RunId


@dc.dataclass(frozen=True)
class SpawnFailedFact(EngineFact):
    run_id: RunId
    message: str


@dc.dataclass(frozen=True)
class ProcessExitedFact(EngineFact):
    run_id: RunId
    return_code: int


@dc.dataclass(frozen=True)
class DeadlineReachedFact(EngineFact):
    deadline_id: int


@dc.dataclass(frozen=True)
class HealthProbeResultFact(EngineFact):
    check_id: HealthCheckId
    run_id: RunId
    success: bool
    message: ta.Optional[str] = None
    data: ta.Mapping[str, ta.Any] = dc.field(default_factory=dict)
