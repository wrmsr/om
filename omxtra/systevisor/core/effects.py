# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import typing as ta

from ..configs.models import HealthProbeConfig
from ..configs.models import SignalScope
from ..configs.snapshots import DesiredInstanceSpec
from ..utils.identities import HealthCheckId
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from .states import DeadlineKind
from .states import SignalReason


##


class EngineEffect:
    pass


@dc.dataclass(frozen=True)
class SpawnProcessEffect(EngineEffect):
    run_id: RunId
    instance_id: InstanceId
    spec: DesiredInstanceSpec


@dc.dataclass(frozen=True)
class SignalProcessEffect(EngineEffect):
    run_id: RunId
    signal: str
    scope: SignalScope
    reason: SignalReason


@dc.dataclass(frozen=True)
class ScheduleDeadlineEffect(EngineEffect):
    deadline_id: int
    deadline_at: float
    kind: DeadlineKind
    instance_id: InstanceId
    run_id: ta.Optional[RunId]


@dc.dataclass(frozen=True)
class ApplyLiveConfigEffect(EngineEffect):
    run_id: RunId
    instance_id: InstanceId
    spec: DesiredInstanceSpec
    changed_paths: ta.Sequence[str]


@dc.dataclass(frozen=True)
class RunHealthProbeEffect(EngineEffect):
    check_id: HealthCheckId
    run_id: RunId
    instance_id: InstanceId
    probe: HealthProbeConfig
    spec: DesiredInstanceSpec
