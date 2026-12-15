# @om-lite
# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import typing as ta

from ..configs.models import HealthRole
from ..configs.snapshots import ConfigSnapshot
from ..configs.snapshots import DesiredInstanceSpec
from ..utils.identities import CollectionName
from ..utils.identities import HealthCheckId
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from ..utils.identities import UnitName
from .states import CollectionStatus
from .states import DeadlineKind
from .states import DesiredOrigin
from .states import DesiredState
from .states import HealthStatus
from .states import ProcessState


##


@dc.dataclass()
class HealthProbeState:
    name: str
    role: HealthRole
    config_digest: str
    status: HealthStatus = HealthStatus.UNKNOWN
    consecutive_successes: int = 0
    consecutive_failures: int = 0
    last_started_at: ta.Optional[float] = None
    last_completed_at: ta.Optional[float] = None
    last_success_at: ta.Optional[float] = None
    last_message: ta.Optional[str] = None
    last_data: ta.Mapping[str, ta.Any] = dc.field(default_factory=dict)
    scheduled_deadline_id: ta.Optional[int] = None
    next_check_at: ta.Optional[float] = None
    in_flight_check_id: ta.Optional[HealthCheckId] = None
    recovery_applied: bool = False


@dc.dataclass()
class CollectionState:
    name: CollectionName
    desired_active: bool
    desired_origin: DesiredOrigin
    status: CollectionStatus = CollectionStatus.INACTIVE
    activation_sequence: int = 0
    failure_instance_id: ta.Optional[InstanceId] = None
    failure_reason: ta.Optional[str] = None


@dc.dataclass()
class InstanceState:
    instance_id: InstanceId
    unit_name: UnitName
    slot: int
    desired_spec: DesiredInstanceSpec
    desired_state: DesiredState
    desired_origin: DesiredOrigin
    process_state: ProcessState = ProcessState.STOPPED
    run_id: ta.Optional[RunId] = None
    applied_spec_digest: ta.Optional[str] = None
    applied_spec: ta.Optional[DesiredInstanceSpec] = None
    spawn_confirmed: bool = False
    start_failures: int = 0
    unstable_restarts: int = 0
    started_at: ta.Optional[float] = None
    ready: bool = False
    completed_successfully: bool = False
    last_return_code: ta.Optional[int] = None
    deadline_id: ta.Optional[int] = None
    deadline_kind: ta.Optional[DeadlineKind] = None
    deadline_at: ta.Optional[float] = None
    restart_requested: bool = False
    health_restart_requested: bool = False
    health_restart_is_startup: bool = False
    resume_manual: bool = False
    blocked_reason: ta.Optional[str] = None
    start_stable: bool = False
    health: ta.MutableMapping[str, HealthProbeState] = dc.field(default_factory=dict)


@dc.dataclass()
class EngineState:
    state_schema_version: int = 4
    snapshot: ta.Optional[ConfigSnapshot] = None
    config_generation: int = 0
    instances: ta.MutableMapping[InstanceId, InstanceState] = dc.field(default_factory=dict)
    collections: ta.MutableMapping[CollectionName, CollectionState] = dc.field(default_factory=dict)
    unit_desired_overrides: ta.MutableMapping[UnitName, bool] = dc.field(default_factory=dict)
    startup_collection: ta.Optional[CollectionName] = None
    shutting_down: bool = False
    next_run_id: int = 1
    next_deadline_id: int = 1
    event_sequence: int = 0
    last_now: float = 0.
    next_health_check_id: int = 1
