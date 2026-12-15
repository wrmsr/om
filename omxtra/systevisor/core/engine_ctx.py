# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from ..configs.models import RestartConfig
from ..configs.snapshots import DesiredInstanceSpec
from ..utils.identities import RunId
from ..utils.identities import UnitName
from .effects import EngineEffect
from .effects import ScheduleDeadlineEffect
from .events import Event
from .events import EventKind
from .state import CollectionState
from .state import EngineState
from .state import InstanceState
from .states import DeadlineKind
from .states import DesiredOrigin
from .states import DesiredState
from .states import ProcessState


##


ENGINE_LIVE_PROCESS_STATES = frozenset({
    ProcessState.STARTING,
    ProcessState.RUNNING,
    ProcessState.STOPPING,
})

ENGINE_TERMINAL_PROCESS_STATES = frozenset({
    ProcessState.STOPPED,
    ProcessState.EXITED,
    ProcessState.FATAL,
})

# Desires worked out afresh on every reconciliation, as against ones an operator or a health check put there to stay.
ENGINE_RECOMPUTED_ORIGINS = frozenset({
    DesiredOrigin.CONFIG,
    DesiredOrigin.COLLECTION,
    DesiredOrigin.DEPENDENCY,
    DesiredOrigin.FOLLOW,
})

# Reasons for being inactive that mean someone or something decided so, as against simply not having been asked for.
ENGINE_DELIBERATE_ORIGINS = frozenset({
    DesiredOrigin.MANUAL,
    DesiredOrigin.COLLECTION,
    DesiredOrigin.HEALTH,
    DesiredOrigin.SHUTDOWN,
})

ENGINE_HELD_REASON_SUFFIXES = (':stopped', ':failed')


class EngineContext:
    """Shared mutable state and effect/event buffer used by Engine collaborators during a single step."""

    def __init__(self, state: EngineState) -> None:
        super().__init__()

        self.state = state
        self.effects: ta.List[EngineEffect] = []
        self.events: ta.List[Event] = []
        self.quiesced: bool = False

    def reset_step_buffers(self) -> None:
        self.effects = []
        self.events = []

    @staticmethod
    def active_spec(instance: InstanceState) -> DesiredInstanceSpec:
        """The spec the currently live run was launched (or live-updated) under."""

        return instance.applied_spec if instance.applied_spec is not None else instance.desired_spec

    def emit_event(
            self,
            kind: EventKind,
            now: float,
            *,
            instance: ta.Optional[InstanceState] = None,
            run_id: ta.Optional[RunId] = None,
            request_id: ta.Optional[str] = None,
            data: ta.Optional[ta.Mapping[str, ta.Any]] = None,
    ) -> None:
        self.state.event_sequence += 1
        self.events.append(Event(
            sequence=self.state.event_sequence,
            at=now,
            kind=kind,
            instance_id=instance.instance_id if instance is not None else None,
            run_id=run_id if run_id is not None else (instance.run_id if instance is not None else None),
            request_id=request_id,
            data=dict(data or {}),
        ))

    def emit_collection_event(
            self,
            kind: EventKind,
            collection: CollectionState,
            now: float,
            *,
            request_id: ta.Optional[str] = None,
            data: ta.Optional[ta.Mapping[str, ta.Any]] = None,
    ) -> None:
        event_data: ta.Dict[str, ta.Any] = {'collection': collection.name}
        event_data.update(data or {})
        self.emit_event(kind, now, request_id=request_id, data=event_data)

    def transition(
            self,
            instance: InstanceState,
            process_state: ProcessState,
            now: float,
            reason: str,
    ) -> None:
        if instance.process_state is process_state:
            return
        previous = instance.process_state
        instance.process_state = process_state
        self.emit_event(
            EventKind.STATE_CHANGED,
            now,
            instance=instance,
            data={'from': previous.value, 'to': process_state.value, 'reason': reason},
        )

    def change_desired(
            self,
            instance: InstanceState,
            desired_state: DesiredState,
            desired_origin: DesiredOrigin,
            now: float,
            *,
            request_id: ta.Optional[str] = None,
            resume_manual: bool = False,
    ) -> None:
        previous = instance.desired_state
        previous_origin = instance.desired_origin
        instance.desired_state = desired_state
        instance.desired_origin = desired_origin
        instance.resume_manual = resume_manual
        if previous is not desired_state or previous_origin is not desired_origin:
            self.emit_event(
                EventKind.DESIRED_CHANGED,
                now,
                instance=instance,
                request_id=request_id,
                data={
                    'from': previous.value,
                    'to': desired_state.value,
                    'origin': desired_origin.value,
                },
            )

    def reject_command(self, message: str, now: float, request_id: ta.Optional[str]) -> None:
        self.emit_event(
            EventKind.COMMAND_REJECTED,
            now,
            request_id=request_id,
            data={'message': message},
        )

    def find_run(self, run_id: RunId) -> ta.Optional[InstanceState]:
        for instance in self.state.instances.values():
            if instance.run_id == run_id:
                return instance
        return None

    def stale_fact(self, fact_name: str, run_id: ta.Optional[RunId], now: float) -> None:
        self.emit_event(
            EventKind.STALE_FACT_IGNORED,
            now,
            run_id=run_id,
            data={'fact': fact_name},
        )

    def instances_for_unit(self, unit_name: UnitName) -> ta.Sequence[InstanceState]:
        return tuple(
            instance
            for instance in self.state.instances.values()
            if instance.unit_name == unit_name
        )

    def clear_run(self, instance: InstanceState) -> None:
        instance.run_id = None
        instance.applied_spec = None
        instance.spawn_confirmed = False
        instance.started_at = None
        instance.ready = False
        instance.start_stable = False
        instance.deadline_id = None
        instance.deadline_kind = None
        instance.deadline_at = None
        for health in instance.health.values():
            health.scheduled_deadline_id = None
            health.next_check_at = None
            health.in_flight_check_id = None

    def schedule_deadline(
            self,
            instance: InstanceState,
            kind: DeadlineKind,
            deadline_at: float,
    ) -> None:
        deadline_id = self.state.next_deadline_id
        self.state.next_deadline_id += 1
        instance.deadline_id = deadline_id
        instance.deadline_kind = kind
        instance.deadline_at = deadline_at
        self.effects.append(ScheduleDeadlineEffect(
            deadline_id=deadline_id,
            deadline_at=deadline_at,
            kind=kind,
            instance_id=instance.instance_id,
            run_id=instance.run_id,
        ))

    def update_blocked_reason(
            self,
            instance: InstanceState,
            blocked_reason: ta.Optional[str],
            now: float,
    ) -> None:
        if instance.blocked_reason == blocked_reason:
            return
        previous = instance.blocked_reason
        instance.blocked_reason = blocked_reason
        if blocked_reason is None:
            self.emit_event(
                EventKind.DEPENDENCY_UNBLOCKED,
                now,
                instance=instance,
                data={'previous': previous},
            )
        else:
            self.emit_event(
                EventKind.DEPENDENCY_BLOCKED,
                now,
                instance=instance,
                data={'dependency': blocked_reason},
            )

    @staticmethod
    def backoff_delay(restart: RestartConfig, attempt: int) -> float:
        try:
            delay = restart.backoff_initial_secs * restart.backoff_multiplier ** (attempt - 1)
        except OverflowError:
            return restart.backoff_max_secs
        return min(delay, restart.backoff_max_secs)
