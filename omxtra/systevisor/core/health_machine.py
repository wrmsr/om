# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from ..configs.models import HealthProbeConfig
from ..configs.models import HealthRecovery
from ..configs.models import HealthRole
from ..configs.snapshots import digest_config_object
from ..utils.identities import HealthCheckId
from ..utils.identities import UnitName
from .effects import RunHealthProbeEffect
from .effects import ScheduleDeadlineEffect
from .engine_ctx import EngineContext
from .events import EventKind
from .inputs import HealthProbeResultFact
from .state import HealthProbeState
from .state import InstanceState
from .states import DeadlineKind
from .states import DesiredOrigin
from .states import DesiredState
from .states import HealthStatus
from .states import ProcessState


##


class EngineHealthMachine:
    """Pure state transitions for startup, readiness, and liveness health probes."""

    def __init__(
            self,
            ctx: EngineContext,
            *,
            propagate_restart: ta.Callable[[ta.Iterable[UnitName], float], None],
    ) -> None:
        super().__init__()

        self._ctx = ctx
        self._propagate_restart = propagate_restart

    @staticmethod
    def new_probe_state(probe: HealthProbeConfig) -> HealthProbeState:
        return HealthProbeState(
            name=probe.name,
            role=probe.role,
            config_digest=digest_config_object(probe, type(probe)),
        )

    def reset_for_run(self, instance: InstanceState) -> None:
        instance.start_stable = False
        instance.ready = False
        instance.health = {
            probe.name: self.new_probe_state(probe)
            for probe in instance.desired_spec.unit.health
        }

    def sync_config(self, instance: InstanceState, now: float) -> None:
        health: ta.Dict[str, HealthProbeState] = {}
        for probe in instance.desired_spec.unit.health:
            config_digest = digest_config_object(probe, type(probe))
            previous = instance.health.get(probe.name)
            if previous is not None and previous.config_digest == config_digest:
                health[probe.name] = previous
            else:
                health[probe.name] = self.new_probe_state(probe)
        instance.health = health

        if instance.process_state is ProcessState.STARTING and instance.spawn_confirmed:
            self.schedule_role(instance, HealthRole.STARTUP, now)
            self.maybe_mark_running(instance, now)
        elif instance.process_state is ProcessState.RUNNING:
            self.schedule_role(instance, HealthRole.READINESS, now)
            self.schedule_role(instance, HealthRole.LIVENESS, now)
            self.update_readiness(instance, now)

    @staticmethod
    def probe_config(instance: InstanceState, name: str) -> HealthProbeConfig:
        return next(probe for probe in instance.desired_spec.unit.health if probe.name == name)

    @staticmethod
    def role_active(instance: InstanceState, role: HealthRole) -> bool:
        if role is HealthRole.STARTUP:
            return instance.process_state is ProcessState.STARTING
        return instance.process_state is ProcessState.RUNNING

    def schedule_role(
            self,
            instance: InstanceState,
            role: HealthRole,
            now: float,
    ) -> None:
        if self._ctx.quiesced:
            return
        for probe in instance.desired_spec.unit.health:
            if probe.role is not role:
                continue
            health = instance.health[probe.name]
            if health.scheduled_deadline_id is None and health.in_flight_check_id is None:
                self.schedule_probe(instance, health, now + probe.initial_delay_secs)

    def schedule_probe(
            self,
            instance: InstanceState,
            health: HealthProbeState,
            deadline_at: float,
    ) -> None:
        if self._ctx.quiesced:
            return
        deadline_id = self._ctx.state.next_deadline_id
        self._ctx.state.next_deadline_id += 1
        health.scheduled_deadline_id = deadline_id
        health.next_check_at = deadline_at
        self._ctx.effects.append(ScheduleDeadlineEffect(
            deadline_id=deadline_id,
            deadline_at=deadline_at,
            kind=DeadlineKind.HEALTH_PROBE,
            instance_id=instance.instance_id,
            run_id=instance.run_id,
        ))

    def rearm_after_resume(self, now: float) -> None:
        """Schedule fresh health probe deadlines for all live instances after a self-update resume or unquiesce."""

        if self._ctx.quiesced:
            return
        for instance in self._ctx.state.instances.values():
            if instance.run_id is None:
                continue
            if instance.process_state is ProcessState.STARTING and instance.spawn_confirmed:
                self.schedule_role(instance, HealthRole.STARTUP, now)
            elif instance.process_state is ProcessState.RUNNING:
                for probe in instance.desired_spec.unit.health:
                    if probe.role not in (HealthRole.READINESS, HealthRole.LIVENESS):
                        continue
                    health = instance.health.get(probe.name)
                    if health is None:
                        health = self.new_probe_state(probe)
                        instance.health[probe.name] = health
                    if health.scheduled_deadline_id is None and health.in_flight_check_id is None:
                        self.schedule_probe(instance, health, now + probe.interval_secs)

    @staticmethod
    def all_startup_passing(instance: InstanceState) -> bool:
        startup = tuple(
            health
            for health in instance.health.values()
            if health.role is HealthRole.STARTUP
        )
        return not startup or all(health.status is HealthStatus.PASSING for health in startup)

    def mark_running(self, instance: InstanceState, now: float) -> None:
        instance.deadline_id = None
        instance.deadline_kind = None
        instance.deadline_at = None
        instance.start_failures = 0
        self._ctx.transition(instance, ProcessState.RUNNING, now, 'startup_ready')
        self.schedule_role(instance, HealthRole.READINESS, now)
        self.schedule_role(instance, HealthRole.LIVENESS, now)
        self.update_readiness(instance, now)

    def maybe_mark_running(self, instance: InstanceState, now: float) -> None:
        if (
                instance.process_state is ProcessState.STARTING and
                instance.spawn_confirmed and
                instance.start_stable and
                self.all_startup_passing(instance)
        ):
            self.mark_running(instance, now)

    def update_readiness(self, instance: InstanceState, now: float) -> None:
        readiness = tuple(
            health
            for health in instance.health.values()
            if health.role is HealthRole.READINESS
        )
        ready = (
            instance.process_state is ProcessState.RUNNING and
            (not readiness or all(health.status is HealthStatus.PASSING for health in readiness))
        )
        if ready == instance.ready:
            return
        instance.ready = ready
        self._ctx.emit_event(
            EventKind.READINESS_CHANGED,
            now,
            instance=instance,
            data={'ready': ready},
        )

    def on_deadline(
            self,
            instance: InstanceState,
            health: HealthProbeState,
            now: float,
    ) -> None:
        health.scheduled_deadline_id = None
        health.next_check_at = None
        if self._ctx.quiesced:
            return
        if instance.run_id is None or not self.role_active(instance, health.role):
            self._ctx.stale_fact('health_probe_deadline', instance.run_id, now)
            return

        check_id = HealthCheckId(self._ctx.state.next_health_check_id)
        self._ctx.state.next_health_check_id += 1
        health.in_flight_check_id = check_id
        health.last_started_at = now
        if health.status is HealthStatus.UNKNOWN:
            health.status = HealthStatus.PENDING
        probe = self.probe_config(instance, health.name)
        self._ctx.emit_event(
            EventKind.HEALTH_PROBE_STARTED,
            now,
            instance=instance,
            data={'check_id': check_id, 'probe': health.name, 'role': health.role.value},
        )
        self._ctx.effects.append(RunHealthProbeEffect(
            check_id=check_id,
            run_id=instance.run_id,
            instance_id=instance.instance_id,
            probe=probe,
            spec=instance.desired_spec,
        ))

    def on_probe_result(self, fact: HealthProbeResultFact, now: float) -> None:
        instance = self._ctx.find_run(fact.run_id)
        match = None if instance is None else next((
            health
            for health in instance.health.values()
            if health.in_flight_check_id == fact.check_id
        ), None)
        if instance is None or match is None or not self.role_active(instance, match.role):
            self._ctx.stale_fact('health_probe_result', fact.run_id, now)
            return

        health = match
        health.in_flight_check_id = None
        health.last_completed_at = now
        health.last_message = fact.message
        health.last_data = dict(fact.data)
        probe = self.probe_config(instance, health.name)
        previous_status = health.status
        if fact.success:
            health.consecutive_successes += 1
            health.consecutive_failures = 0
            health.last_success_at = now
            if health.consecutive_successes >= probe.success_threshold:
                health.status = HealthStatus.PASSING
                health.recovery_applied = False
        else:
            health.consecutive_failures += 1
            health.consecutive_successes = 0
            if health.consecutive_failures >= probe.failure_threshold:
                health.status = HealthStatus.FAILING

        self._ctx.emit_event(
            EventKind.HEALTH_PROBE_RESULT,
            now,
            instance=instance,
            data={
                'check_id': fact.check_id,
                'probe': health.name,
                'success': fact.success,
                'message': fact.message,
                'consecutive_successes': health.consecutive_successes,
                'consecutive_failures': health.consecutive_failures,
            },
        )
        if health.status is not previous_status:
            self._ctx.emit_event(
                EventKind.HEALTH_CHANGED,
                now,
                instance=instance,
                data={
                    'probe': health.name,
                    'from': previous_status.value,
                    'to': health.status.value,
                },
            )

        if health.role is HealthRole.STARTUP:
            self.maybe_mark_running(instance, now)
        elif health.role is HealthRole.READINESS:
            self.update_readiness(instance, now)

        recovered = self._apply_recovery(instance, health, probe.recovery, now)
        if not recovered and self.role_active(instance, health.role):
            self.schedule_probe(instance, health, now + probe.interval_secs)

    def _apply_recovery(
            self,
            instance: InstanceState,
            health: HealthProbeState,
            recovery: HealthRecovery,
            now: float,
    ) -> bool:
        if (
                health.status is not HealthStatus.FAILING or
                health.recovery_applied or
                recovery is HealthRecovery.NONE
        ):
            return False
        health.recovery_applied = True
        self._ctx.emit_event(
            EventKind.HEALTH_RECOVERY_REQUESTED,
            now,
            instance=instance,
            data={'probe': health.name, 'recovery': recovery.value},
        )
        if recovery is HealthRecovery.RESTART:
            instance.restart_requested = True
            instance.health_restart_requested = True
            instance.health_restart_is_startup = health.role is HealthRole.STARTUP
            self._propagate_restart((instance.unit_name,), now)
        elif recovery is HealthRecovery.STOP:
            self._ctx.change_desired(
                instance,
                DesiredState.INACTIVE,
                DesiredOrigin.HEALTH,
                now,
            )
        else:
            raise TypeError(recovery)
        return True
