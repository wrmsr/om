# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from ..configs.models import DependencyFollow
from ..configs.models import HealthRole
from ..configs.models import RestartMode
from ..configs.models import UnitKind
from ..configs.snapshots import ConfigSnapshot
from ..configs.snapshots import DesiredInstanceSpec
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..handoff.spi import HandoffSectionError
from ..utils.identities import CollectionName
from ..utils.identities import InstanceId
from ..utils.identities import RunId
from ..utils.identities import UnitName
from ..utils.signals import normalize_signal_name
from .changes import UnitChange
from .changes import classify_unit_change
from .collections import EngineCollections
from .effects import ApplyLiveConfigEffect
from .effects import SignalProcessEffect
from .effects import SpawnProcessEffect
from .engine_ctx import ENGINE_LIVE_PROCESS_STATES
from .engine_ctx import ENGINE_TERMINAL_PROCESS_STATES
from .engine_ctx import EngineContext
from .events import EngineOutput
from .events import EventKind
from .health_machine import EngineHealthMachine
from .inputs import ApplySnapshotCommand
from .inputs import DeadlineReachedFact
from .inputs import EngineInput
from .inputs import ForwardSignalCommand
from .inputs import HealthProbeResultFact
from .inputs import ProcessExitedFact
from .inputs import RestartInstanceCommand
from .inputs import SetCollectionDesiredCommand
from .inputs import SetInstanceDesiredCommand
from .inputs import SetUnitDesiredCommand
from .inputs import ShutdownCommand
from .inputs import SpawnFailedFact
from .inputs import SpawnSucceededFact
from .state import CollectionState
from .state import EngineState
from .state import InstanceState
from .states import CollectionStatus
from .states import DeadlineKind
from .states import DesiredOrigin
from .states import DesiredState
from .states import HealthStatus
from .states import ProcessState
from .states import SignalReason
from .states import UnitChangeKind


##


class Engine(HandoffParticipant):
    def __init__(self, state: ta.Optional[EngineState] = None) -> None:
        super().__init__()

        self._ctx = EngineContext(state if state is not None else EngineState())
        self._collections = EngineCollections(self._ctx)
        self._health = EngineHealthMachine(
            self._ctx,
            propagate_restart=self._collections.propagate_restart,
        )

    @property
    def state(self) -> EngineState:
        return self._ctx.state

    @property
    def handoff_section(self) -> str:
        return 'engine'

    @property
    def handoff_order(self) -> int:
        return 40

    def rehydrate(self, state: EngineState) -> None:
        if self._ctx.state != EngineState() or self._ctx.effects or self._ctx.events:
            raise RuntimeError('engine state can only be rehydrated before use')
        for instance in state.instances.values():
            if instance.run_id is not None and instance.applied_spec is None:
                instance.applied_spec = instance.desired_spec
        self._ctx.state = state

    def rearm_health_after_resume(self, now: float) -> EngineOutput:
        self._ctx.reset_step_buffers()
        self._health.rearm_after_resume(now)
        return EngineOutput(effects=tuple(self._ctx.effects), events=tuple(self._ctx.events))

    def step(self, engine_input: EngineInput, now: float) -> EngineOutput:
        if now < self._ctx.state.last_now:
            raise ValueError(now)
        self._ctx.state.last_now = now
        self._ctx.reset_step_buffers()

        if isinstance(engine_input, ApplySnapshotCommand):
            self._apply_snapshot(engine_input, now)
        elif isinstance(engine_input, SetUnitDesiredCommand):
            self._set_unit_desired(engine_input, now)
        elif isinstance(engine_input, SetCollectionDesiredCommand):
            self._set_collection_desired(engine_input, now)
        elif isinstance(engine_input, SetInstanceDesiredCommand):
            self._set_instance_desired(engine_input, now)
        elif isinstance(engine_input, RestartInstanceCommand):
            self._restart_instance(engine_input, now)
        elif isinstance(engine_input, ForwardSignalCommand):
            self._forward_signal(engine_input, now)
        elif isinstance(engine_input, ShutdownCommand):
            self._shutdown(engine_input, now)
        elif isinstance(engine_input, SpawnSucceededFact):
            self._spawn_succeeded(engine_input, now)
        elif isinstance(engine_input, SpawnFailedFact):
            self._spawn_failed(engine_input, now)
        elif isinstance(engine_input, ProcessExitedFact):
            self._process_exited(engine_input, now)
        elif isinstance(engine_input, DeadlineReachedFact):
            self._deadline_reached(engine_input, now)
        elif isinstance(engine_input, HealthProbeResultFact):
            self._health.on_probe_result(engine_input, now)
        else:
            raise TypeError(engine_input)

        self._stabilize(now)
        return EngineOutput(effects=tuple(self._ctx.effects), events=tuple(self._ctx.events))

    def _new_instance(
            self,
            spec: DesiredInstanceSpec,
            desired_state: DesiredState,
            desired_origin: DesiredOrigin,
            now: float,
    ) -> InstanceState:
        instance = InstanceState(
            instance_id=spec.instance_id,
            unit_name=spec.unit_name,
            slot=spec.slot,
            desired_spec=spec,
            desired_state=desired_state,
            desired_origin=desired_origin,
            health={
                probe.name: self._health.new_probe_state(probe)
                for probe in spec.unit.health
            },
        )
        self._ctx.state.instances[spec.instance_id] = instance
        self._ctx.emit_event(
            EventKind.INSTANCE_ADDED,
            now,
            instance=instance,
            data={'spec_digest': spec.spec_digest},
        )
        return instance

    def _apply_snapshot(self, command: ApplySnapshotCommand, now: float) -> None:
        state = self._ctx.state
        previous_snapshot = state.snapshot
        if previous_snapshot is not None and previous_snapshot.digest == command.snapshot.digest:
            state.snapshot = command.snapshot
            self._ctx.emit_event(
                EventKind.CONFIG_UNCHANGED,
                now,
                request_id=command.request_id,
                data={'digest': command.snapshot.digest, 'generation': state.config_generation},
            )
            return

        self._collections.sync_collections(command.snapshot, now)

        # Drop stale unit overrides for units no longer present in the new configuration.
        valid_units = {UnitName(name) for name in command.snapshot.config.units}
        for stale_unit in list(state.unit_desired_overrides):
            if stale_unit not in valid_units:
                del state.unit_desired_overrides[stale_unit]

        previous_ids = set(state.instances)
        desired_ids = set(command.snapshot.instances)
        added_ids = desired_ids - previous_ids
        removed_ids = previous_ids - desired_ids
        retained_ids = desired_ids & previous_ids

        for instance_id in sorted(added_ids):
            spec = command.snapshot.instances[instance_id]
            desired_state, desired_origin = self._collections.configured_desired_from_snapshot(spec, command.snapshot)
            self._new_instance(spec, desired_state, desired_origin, now)

        restarting_units: ta.Set[UnitName] = set()
        for instance_id in sorted(retained_ids):
            instance = state.instances[instance_id]
            new_spec = command.snapshot.instances[instance_id]
            change = classify_unit_change(instance.desired_spec.unit, new_spec.unit)
            instance.desired_spec = new_spec

            if instance.desired_origin in {
                    DesiredOrigin.CONFIG,
                    DesiredOrigin.COLLECTION,
            }:
                desired_state, desired_origin = self._collections.configured_desired_from_snapshot(
                    new_spec,
                    command.snapshot,
                )
                self._ctx.change_desired(instance, desired_state, desired_origin, now)

            if (
                    change.kind is UnitChangeKind.RESTART and
                    instance.desired_state is DesiredState.ACTIVE and
                    instance.process_state in {ProcessState.STARTING, ProcessState.RUNNING}
            ):
                restarting_units.add(instance.unit_name)

            self._apply_unit_change(instance, change, now)

        # Only once every retained instance carries its new spec, so that who follows whom is read from one generation.
        self._collections.propagate_restart(sorted(restarting_units), now)

        for instance_id in sorted(removed_ids):
            instance = state.instances[instance_id]
            self._ctx.change_desired(instance, DesiredState.REMOVED, DesiredOrigin.CONFIG, now)

        state.snapshot = command.snapshot
        state.config_generation += 1
        self._ctx.emit_event(
            EventKind.CONFIG_APPLIED,
            now,
            request_id=command.request_id,
            data={
                'digest': command.snapshot.digest,
                'previous_digest': previous_snapshot.digest if previous_snapshot is not None else None,
                'generation': state.config_generation,
                'added': len(added_ids),
                'removed': len(removed_ids),
                'retained': len(retained_ids),
            },
        )

    def _apply_unit_change(
            self,
            instance: InstanceState,
            change: UnitChange,
            now: float,
    ) -> None:
        if change.kind is UnitChangeKind.NONE:
            return

        if change.kind is UnitChangeKind.LIVE:
            if 'health' in change.live_paths:
                self._health.sync_config(instance, now)
            if instance.run_id is not None and instance.process_state in ENGINE_LIVE_PROCESS_STATES:
                instance.applied_spec = instance.desired_spec
                self._ctx.effects.append(ApplyLiveConfigEffect(
                    run_id=instance.run_id,
                    instance_id=instance.instance_id,
                    spec=instance.desired_spec,
                    changed_paths=change.live_paths,
                ))
                self._ctx.emit_event(
                    EventKind.PROCESS_CONFIG_UPDATED,
                    now,
                    instance=instance,
                    data={'changed_paths': tuple(change.live_paths)},
                )
            instance.applied_spec_digest = instance.desired_spec.spec_digest
            return

        # Restart-required change: preserve applied_spec on any live run so stopping/escalating uses the spawn-time
        # process/session scope and stop contract rather than the not-yet-spawned new spec!
        instance.restart_requested = instance.desired_state is DesiredState.ACTIVE
        instance.health_restart_requested = False
        instance.health_restart_is_startup = False
        instance.unstable_restarts = 0
        if (
                instance.process_state is ProcessState.BACKOFF or
                instance.process_state in ENGINE_TERMINAL_PROCESS_STATES
        ):
            instance.deadline_id = None
            instance.deadline_kind = None
            instance.deadline_at = None
            instance.run_id = None
            instance.applied_spec = None
            instance.spawn_confirmed = False
            instance.applied_spec_digest = None
            instance.start_failures = 0
            instance.completed_successfully = False
            if instance.desired_state is DesiredState.ACTIVE:
                self._ctx.transition(instance, ProcessState.STOPPED, now, 'restart_required_config')

    def _set_unit_desired(self, command: SetUnitDesiredCommand, now: float) -> None:
        state = self._ctx.state
        if state.snapshot is None or command.unit_name not in state.snapshot.config.units:
            self._ctx.reject_command(f'unknown unit: {command.unit_name}', now, command.request_id)
            return
        if command.active and state.shutting_down:
            self._ctx.reject_command('engine is shutting down', now, command.request_id)
            return

        state.unit_desired_overrides[command.unit_name] = command.active
        for instance in self._ctx.instances_for_unit(command.unit_name):
            self._set_instance_active(instance, command.active, now, command.request_id)

    def _set_collection_desired(self, command: SetCollectionDesiredCommand, now: float) -> None:
        state = self._ctx.state
        snapshot = state.snapshot
        if snapshot is None or command.collection_name not in snapshot.config.collections:
            self._ctx.reject_command(f'unknown collection: {command.collection_name}', now, command.request_id)
            return
        if command.active and state.shutting_down:
            self._ctx.reject_command('engine is shutting down', now, command.request_id)
            return

        collection = state.collections[command.collection_name]
        previous_active = collection.desired_active
        previous_origin = collection.desired_origin
        collection.desired_active = command.active
        collection.desired_origin = DesiredOrigin.MANUAL
        if command.active:
            collection.activation_sequence += 1
            collection.failure_instance_id = None
            collection.failure_reason = None
        if previous_active != command.active or previous_origin is not collection.desired_origin:
            self._ctx.emit_collection_event(
                EventKind.COLLECTION_DESIRED_CHANGED,
                collection,
                now,
                request_id=command.request_id,
                data={'from': previous_active, 'to': command.active, 'origin': 'manual'},
            )
        self._collections.reconcile_dependency_desires(snapshot, now)

    def _set_instance_desired(self, command: SetInstanceDesiredCommand, now: float) -> None:
        instance = self._ctx.state.instances.get(command.instance_id)
        if instance is None:
            self._ctx.reject_command(f'unknown instance: {command.instance_id}', now, command.request_id)
            return
        if command.active and self._ctx.state.shutting_down:
            self._ctx.reject_command('engine is shutting down', now, command.request_id)
            return
        self._set_instance_active(instance, command.active, now, command.request_id)

    def _set_instance_active(
            self,
            instance: InstanceState,
            active: bool,
            now: float,
            request_id: ta.Optional[str],
    ) -> None:
        desired_state = DesiredState.ACTIVE if active else DesiredState.INACTIVE
        self._ctx.change_desired(instance, desired_state, DesiredOrigin.MANUAL, now, request_id=request_id)
        if active:
            instance.unstable_restarts = 0
            instance.health_restart_requested = False
            instance.health_restart_is_startup = False
        if active and instance.process_state in {ProcessState.EXITED, ProcessState.FATAL}:
            instance.start_failures = 0
            instance.completed_successfully = False
            self._ctx.transition(instance, ProcessState.STOPPED, now, 'manual_start')
        elif not active and instance.process_state in {
                ProcessState.BACKOFF,
                ProcessState.EXITED,
                ProcessState.FATAL,
        }:
            instance.deadline_id = None
            instance.deadline_kind = None
            instance.deadline_at = None
            self._ctx.transition(instance, ProcessState.STOPPED, now, 'manual_stop')

    def _restart_instance(self, command: RestartInstanceCommand, now: float) -> None:
        instance = self._ctx.state.instances.get(command.instance_id)
        if instance is None:
            self._ctx.reject_command(f'unknown instance: {command.instance_id}', now, command.request_id)
            return
        if self._ctx.state.shutting_down:
            self._ctx.reject_command('engine is shutting down', now, command.request_id)
            return
        self._ctx.change_desired(
            instance,
            DesiredState.ACTIVE,
            DesiredOrigin.MANUAL,
            now,
            request_id=command.request_id,
        )
        instance.restart_requested = True
        instance.health_restart_requested = False
        instance.health_restart_is_startup = False
        instance.unstable_restarts = 0
        self._collections.propagate_restart((instance.unit_name,), now)
        if instance.process_state in ENGINE_TERMINAL_PROCESS_STATES or (
                instance.process_state is ProcessState.BACKOFF
        ):
            instance.deadline_id = None
            instance.deadline_kind = None
            instance.deadline_at = None
            instance.start_failures = 0
            self._ctx.transition(instance, ProcessState.STOPPED, now, 'manual_restart')

    def _shutdown(self, command: ShutdownCommand, now: float) -> None:
        state = self._ctx.state
        if state.shutting_down:
            return
        state.shutting_down = True
        self._ctx.emit_event(EventKind.SHUTDOWN_STARTED, now, request_id=command.request_id)
        for collection in state.collections.values():
            if collection.desired_active:
                collection.desired_active = False
                collection.desired_origin = DesiredOrigin.SHUTDOWN
                self._ctx.emit_collection_event(
                    EventKind.COLLECTION_DESIRED_CHANGED,
                    collection,
                    now,
                    data={'from': True, 'to': False, 'origin': 'shutdown'},
                )
        for instance in self._collections.stop_order():
            self._ctx.change_desired(instance, DesiredState.INACTIVE, DesiredOrigin.SHUTDOWN, now)

    def _forward_signal(self, command: ForwardSignalCommand, now: float) -> None:
        incoming = normalize_signal_name(command.signal)
        for instance in sorted(self._ctx.state.instances.values(), key=lambda item: item.instance_id):
            if instance.run_id is None or instance.process_state not in ENGINE_LIVE_PROCESS_STATES:
                continue
            desired_signals = instance.desired_spec.unit.signals
            active_scope = self._ctx.active_spec(instance).unit.signals.scope
            outgoing = next((
                configured_outgoing
                for configured_incoming, configured_outgoing in desired_signals.forward.items()
                if normalize_signal_name(configured_incoming) == incoming
            ), None)
            if outgoing is None:
                continue
            outgoing = normalize_signal_name(outgoing)
            self._ctx.effects.append(SignalProcessEffect(
                run_id=instance.run_id,
                signal=outgoing,
                scope=active_scope,
                reason=SignalReason.FORWARD,
            ))
            self._ctx.emit_event(
                EventKind.SIGNAL_FORWARDED,
                now,
                instance=instance,
                data={
                    'incoming': incoming,
                    'outgoing': outgoing,
                    'scope': active_scope.value,
                },
            )

    def _spawn_succeeded(self, fact: SpawnSucceededFact, now: float) -> None:
        instance = self._ctx.find_run(fact.run_id)
        if (
                instance is None or
                instance.process_state is not ProcessState.STARTING or
                instance.spawn_confirmed
        ):
            self._ctx.stale_fact('spawn_succeeded', fact.run_id, now)
            return
        instance.spawn_confirmed = True
        instance.started_at = now
        self._health.schedule_role(instance, HealthRole.STARTUP, now)
        active_unit = self._ctx.active_spec(instance).unit
        start_secs = active_unit.restart.start_secs
        if active_unit.kind is UnitKind.ONESHOT or start_secs <= 0:
            instance.start_stable = True
            self._health.maybe_mark_running(instance, now)
        else:
            self._ctx.schedule_deadline(instance, DeadlineKind.START_STABLE, now + start_secs)

    def _spawn_failed(self, fact: SpawnFailedFact, now: float) -> None:
        instance = self._ctx.find_run(fact.run_id)
        if instance is None or instance.process_state not in {
                ProcessState.STARTING,
                ProcessState.STOPPING,
        }:
            self._ctx.stale_fact('spawn_failed', fact.run_id, now)
            return
        self._ctx.emit_event(
            EventKind.PROCESS_SPAWN_FAILED,
            now,
            instance=instance,
            data={'message': fact.message},
        )
        self._ctx.clear_run(instance)
        if instance.process_state is ProcessState.STOPPING or (
                instance.desired_state is not DesiredState.ACTIVE
        ):
            self._ctx.transition(instance, ProcessState.STOPPED, now, 'spawn_failed_while_stopping')
        else:
            self._startup_failed(instance, now, 'spawn_failed')

    def _schedule_unstable_restart(
            self,
            instance: InstanceState,
            uptime: ta.Optional[float],
            now: float,
            reason: str,
    ) -> None:
        restart = instance.desired_spec.unit.restart
        if uptime is not None and uptime >= restart.backoff_max_secs:
            instance.unstable_restarts = 0
        delay = self._ctx.backoff_delay(restart, instance.unstable_restarts) if instance.unstable_restarts else 0.
        instance.unstable_restarts += 1
        if delay <= 0:
            self._ctx.transition(instance, ProcessState.STOPPED, now, reason)
        else:
            self._ctx.transition(instance, ProcessState.BACKOFF, now, 'restart_backoff')
            self._ctx.schedule_deadline(instance, DeadlineKind.BACKOFF, now + delay)

    def _process_exited(self, fact: ProcessExitedFact, now: float) -> None:
        instance = self._ctx.find_run(fact.run_id)
        if instance is None:
            self._ctx.stale_fact('process_exited', fact.run_id, now)
            return

        previous_state = instance.process_state
        uptime = None if instance.started_at is None else now - instance.started_at
        active_unit = self._ctx.active_spec(instance).unit
        instance.last_return_code = fact.return_code
        expected = fact.return_code in active_unit.restart.expected_exit_codes
        oneshot_completed = active_unit.kind is UnitKind.ONESHOT and expected
        instance.completed_successfully = expected and (
            previous_state is ProcessState.RUNNING or oneshot_completed
        )
        self._ctx.emit_event(
            EventKind.PROCESS_EXITED,
            now,
            instance=instance,
            data={'return_code': fact.return_code, 'expected': expected, 'from_state': previous_state.value},
        )
        self._ctx.clear_run(instance)

        health_restart = instance.health_restart_requested
        health_restart_is_startup = instance.health_restart_is_startup
        instance.health_restart_requested = False
        instance.health_restart_is_startup = False

        if previous_state is ProcessState.STOPPING or (
                instance.desired_state is not DesiredState.ACTIVE
        ):
            if previous_state is ProcessState.STOPPING and health_restart and (
                    instance.desired_state is DesiredState.ACTIVE
            ):
                instance.restart_requested = False
                if health_restart_is_startup:
                    self._startup_failed(instance, now, 'startup_probe_failed')
                else:
                    self._schedule_unstable_restart(instance, uptime, now, 'health_recovery_restart')
                return
            self._ctx.transition(instance, ProcessState.STOPPED, now, 'process_stopped')
            return

        if previous_state is ProcessState.STARTING:
            if oneshot_completed:
                self._ctx.transition(instance, ProcessState.EXITED, now, 'oneshot_completed')
                return
            self._startup_failed(instance, now, 'early_exit')
            return

        self._ctx.transition(instance, ProcessState.EXITED, now, 'process_exited')
        restart_mode = instance.desired_spec.unit.restart.mode
        should_restart = (
            instance.restart_requested or
            restart_mode is RestartMode.ALWAYS or
            (restart_mode is RestartMode.UNEXPECTED and not expected)
        )
        instance.restart_requested = False
        if not should_restart:
            return

        self._schedule_unstable_restart(instance, uptime, now, 'automatic_restart')

    def _deadline_reached(self, fact: DeadlineReachedFact, now: float) -> None:
        instance = next(
            (
                candidate
                for candidate in self._ctx.state.instances.values()
                if candidate.deadline_id == fact.deadline_id
            ),
            None,
        )
        if instance is None:
            health_match = next((
                (candidate, health)
                for candidate in self._ctx.state.instances.values()
                for health in candidate.health.values()
                if health.scheduled_deadline_id == fact.deadline_id
            ), None)
            if health_match is None:
                self._ctx.stale_fact('deadline_reached', None, now)
                return
            self._health.on_deadline(health_match[0], health_match[1], now)
            return

        deadline_kind = instance.deadline_kind
        instance.deadline_id = None
        instance.deadline_kind = None
        instance.deadline_at = None
        if deadline_kind is DeadlineKind.START_STABLE:
            if instance.process_state is ProcessState.STARTING and instance.spawn_confirmed:
                instance.start_stable = True
                self._health.maybe_mark_running(instance, now)
            else:
                self._ctx.stale_fact('start_stable_deadline', instance.run_id, now)
        elif deadline_kind is DeadlineKind.BACKOFF:
            if instance.process_state is ProcessState.BACKOFF:
                self._ctx.transition(instance, ProcessState.STOPPED, now, 'backoff_elapsed')
            else:
                self._ctx.stale_fact('backoff_deadline', instance.run_id, now)
        elif deadline_kind is DeadlineKind.STOP_ESCALATION:
            if instance.process_state is ProcessState.STOPPING and instance.run_id is not None:
                stop = self._ctx.active_spec(instance).unit.stop
                self._ctx.effects.append(SignalProcessEffect(
                    run_id=instance.run_id,
                    signal=stop.kill_signal,
                    scope=stop.kill_scope or stop.scope,
                    reason=SignalReason.ESCALATE,
                ))
            else:
                self._ctx.stale_fact('stop_escalation_deadline', instance.run_id, now)
        else:
            self._ctx.stale_fact('unknown_deadline', instance.run_id, now)

    def _startup_failed(self, instance: InstanceState, now: float, reason: str) -> None:
        instance.start_failures += 1
        instance.ready = False
        if instance.start_failures > instance.desired_spec.unit.restart.start_retries:
            self._ctx.transition(instance, ProcessState.FATAL, now, 'start_retries_exhausted')
            return

        self._ctx.transition(instance, ProcessState.BACKOFF, now, reason)
        delay = self._ctx.backoff_delay(instance.desired_spec.unit.restart, instance.start_failures)
        self._ctx.schedule_deadline(instance, DeadlineKind.BACKOFF, now + delay)

    def _spawn(self, instance: InstanceState, now: float) -> None:
        run_id = RunId(self._ctx.state.next_run_id)
        self._ctx.state.next_run_id += 1
        instance.run_id = run_id
        instance.applied_spec = instance.desired_spec
        instance.applied_spec_digest = instance.desired_spec.spec_digest
        instance.spawn_confirmed = False
        instance.completed_successfully = False
        instance.last_return_code = None
        instance.restart_requested = False
        instance.health_restart_requested = False
        instance.health_restart_is_startup = False
        self._health.reset_for_run(instance)
        self._ctx.transition(instance, ProcessState.STARTING, now, 'spawn_requested')
        self._ctx.effects.append(SpawnProcessEffect(
            run_id=run_id,
            instance_id=instance.instance_id,
            spec=instance.desired_spec,
        ))

    def _signal_stop(self, instance: InstanceState, now: float) -> None:
        if instance.run_id is None:
            self._ctx.transition(instance, ProcessState.STOPPED, now, 'missing_run')
            return
        if instance.desired_state is DesiredState.REMOVED:
            reason = SignalReason.REMOVE
        elif instance.desired_origin is DesiredOrigin.SHUTDOWN:
            reason = SignalReason.SHUTDOWN
        elif instance.restart_requested:
            reason = SignalReason.RESTART
        else:
            reason = SignalReason.STOP
        self._ctx.transition(instance, ProcessState.STOPPING, now, reason.value)
        stop = self._ctx.active_spec(instance).unit.stop
        self._ctx.effects.append(SignalProcessEffect(
            run_id=instance.run_id,
            signal=stop.signal,
            scope=stop.scope,
            reason=reason,
        ))
        self._ctx.schedule_deadline(instance, DeadlineKind.STOP_ESCALATION, now + stop.timeout_secs)

    @staticmethod
    def _should_stop(instance: InstanceState) -> bool:
        return instance.desired_state is not DesiredState.ACTIVE or instance.restart_requested

    def _stop_instances(self, now: float) -> None:
        """
        Stops are ordered as the reverse of starts: a unit is signalled only once every unit which depends on it, and
        is itself on its way down, has exited.
        """

        stop_order = self._collections.stop_order()
        candidates = [
            instance
            for instance in stop_order
            if self._should_stop(instance) and instance.process_state in {
                ProcessState.STARTING,
                ProcessState.RUNNING,
            }
        ]
        for instance in stop_order:
            if self._should_stop(instance) and instance.process_state is ProcessState.BACKOFF:
                instance.deadline_id = None
                instance.deadline_kind = None
                instance.deadline_at = None
                self._ctx.transition(instance, ProcessState.STOPPED, now, 'desired_inactive')

        waiting: ta.Dict[InstanceId, ta.AbstractSet[UnitName]] = {}
        if candidates:
            dependents = self._collections.stop_dependents()
            going_down = {instance.unit_name for instance in candidates}
            going_down.update(
                instance.unit_name
                for instance in stop_order
                if instance.process_state is ProcessState.STOPPING
            )
            for instance in candidates:
                holders = (dependents.get(instance.unit_name, frozenset()) & going_down) - {instance.unit_name}
                if holders:
                    waiting[instance.instance_id] = holders

            exiting = {
                instance.unit_name
                for instance in stop_order
                if instance.process_state is ProcessState.STOPPING
            }
            exiting.update(instance.unit_name for instance in candidates if instance.instance_id not in waiting)
            progressed = True
            while progressed:
                progressed = False
                for instance in candidates:
                    if instance.unit_name not in exiting and waiting.get(instance.instance_id, frozenset()) & exiting:
                        exiting.add(instance.unit_name)
                        progressed = True
            for instance in candidates:
                if instance.instance_id in waiting and instance.unit_name not in exiting:
                    del waiting[instance.instance_id]

        for instance in stop_order:
            if instance.instance_id in waiting:
                self._ctx.update_blocked_reason(instance, f'{min(waiting[instance.instance_id])}:stopping', now)
            elif instance.blocked_reason is not None and instance.blocked_reason.endswith(':stopping'):
                self._ctx.update_blocked_reason(instance, None, now)
        for instance in candidates:
            if instance.instance_id not in waiting:
                self._signal_stop(instance, now)

    def _stabilize(self, now: float) -> None:
        state = self._ctx.state
        self._collections.apply_failures(now)
        if state.snapshot is not None:
            self._collections.reconcile_dependency_desires(state.snapshot, now)

        self._stop_instances(now)

        if not self._ctx.quiesced:
            restart_followers = (
                self._collections.followers(DependencyFollow.RESTART)
                if any(instance.restart_requested for instance in state.instances.values()) else
                {}
            )
            for instance in self._collections.start_order():
                if (
                        instance.desired_state is DesiredState.ACTIVE and
                        instance.process_state is ProcessState.STOPPED
                ):
                    blocked_reason = self._collections.blocking_dependency(instance)
                    if blocked_reason is None:
                        blocked_reason = self._collections.restarting_follower(instance, restart_followers)
                    self._ctx.update_blocked_reason(instance, blocked_reason, now)
                    if blocked_reason is None:
                        self._spawn(instance, now)

        for instance_id in sorted(state.instances):
            instance = state.instances[instance_id]
            if (
                    instance.desired_state is DesiredState.REMOVED and
                    instance.run_id is None and
                    instance.process_state in ENGINE_TERMINAL_PROCESS_STATES
            ):
                del state.instances[instance_id]
                self._ctx.emit_event(
                    EventKind.INSTANCE_REMOVED,
                    now,
                    instance=instance,
                    data={'unit_name': instance.unit_name, 'slot': instance.slot},
                )
        self._collections.refresh_statuses(now)

    # --- HandoffParticipant (minimal forward-tolerant kernel state) ---

    def handoff_quiesce(self) -> None:
        self._ctx.quiesced = True

    def handoff_unquiesce(self) -> None:
        self._ctx.quiesced = False
        for instance in self._ctx.state.instances.values():
            for probe_state in instance.health.values():
                probe_state.in_flight_check_id = None

    def handoff_blockers(self) -> ta.Sequence[str]:
        state = self._ctx.state
        issues: ta.List[str] = []
        if state.shutting_down:
            issues.append('engine is shutting down')
        for instance in state.instances.values():
            if instance.process_state in {ProcessState.STARTING, ProcessState.STOPPING}:
                issues.append(f'instance {instance.instance_id} is {instance.process_state.value}')
            if instance.restart_requested:
                issues.append(f'instance {instance.instance_id} has a pending restart')
        return tuple(issues)

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        state = self._ctx.state
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=True,
            data={
                'config_generation': state.config_generation,
                'startup_collection': state.startup_collection,
                'next_run_id': state.next_run_id,
                'event_sequence': state.event_sequence,
                'unit_desired_overrides': dict(state.unit_desired_overrides),
                'collections': {
                    str(name): {
                        'desired_active': col.desired_active,
                        'desired_origin': col.desired_origin.value,
                        'status': col.status.value,
                        'activation_sequence': col.activation_sequence,
                        'failure_instance_id': col.failure_instance_id,
                        'failure_reason': col.failure_reason,
                    }
                    for name, col in sorted(state.collections.items())
                },
                'instances': {
                    str(iid): {
                        'desired_state': inst.desired_state.value,
                        'desired_origin': inst.desired_origin.value,
                        'process_state': inst.process_state.value,
                        'run_id': inst.run_id,
                        'ready': inst.ready,
                        'completed_successfully': inst.completed_successfully,
                        'last_return_code': inst.last_return_code,
                        'resume_manual': inst.resume_manual,
                        'start_stable': inst.start_stable,
                        'blocked_reason': inst.blocked_reason,
                    }
                    for iid, inst in sorted(state.instances.items())
                },
            },
        )

    def handoff_validate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if section is None:
            raise HandoffSectionError('missing engine handoff section')
        data = section.data
        if not isinstance(data.get('instances'), ta.Mapping):
            raise HandoffSectionError('engine handoff instances must be a mapping')
        if not isinstance(data.get('next_run_id'), int) or data['next_run_id'] < 1:
            raise HandoffSectionError('engine handoff next_run_id must be a positive int')
        snapshot: ta.Optional[ConfigSnapshot] = ctx.shared.get('config_snapshot')
        if snapshot is not None:
            for iid, raw in data['instances'].items():
                if not isinstance(raw, ta.Mapping):
                    raise HandoffSectionError(f'engine handoff instance {iid!r} must be a mapping')
                if raw.get('run_id') is not None and InstanceId(str(iid)) not in snapshot.instances:
                    raise HandoffSectionError(f'live handoff instance {iid!r} is missing from candidate config')

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        self.handoff_validate(section, ctx)
        if section is None:
            raise HandoffSectionError('missing engine handoff section')
        data = section.data
        snapshot: ta.Optional[ConfigSnapshot] = ctx.shared.get('config_snapshot')
        if snapshot is None:
            raise HandoffSectionError('config snapshot must be rehydrated before engine')

        new_state = EngineState(
            snapshot=snapshot,
            config_generation=int(data.get('config_generation', 1)),
            startup_collection=(
                None if data.get('startup_collection') is None else CollectionName(str(data['startup_collection']))
            ),
            next_run_id=int(data['next_run_id']),
            event_sequence=int(data.get('event_sequence', 0)),
            unit_desired_overrides={
                UnitName(str(k)): bool(v)
                for k, v in (data.get('unit_desired_overrides') or {}).items()
                if str(k) in snapshot.config.units
            },
        )

        raw_collections = data.get('collections') or {}
        for col_name in sorted(snapshot.config.collections):
            cname = CollectionName(col_name)
            raw_col = raw_collections.get(col_name)
            if isinstance(raw_col, ta.Mapping):
                try:
                    origin = DesiredOrigin(str(raw_col.get('desired_origin', DesiredOrigin.CONFIG.value)))
                except ValueError:
                    origin = DesiredOrigin.CONFIG
                try:
                    status = CollectionStatus(str(raw_col.get('status', CollectionStatus.INACTIVE.value)))
                except ValueError:
                    status = CollectionStatus.INACTIVE
                new_state.collections[cname] = CollectionState(
                    name=cname,
                    desired_active=bool(raw_col.get('desired_active', False)),
                    desired_origin=origin,
                    status=status,
                    activation_sequence=int(raw_col.get('activation_sequence', 0)),
                    failure_instance_id=(
                        None if raw_col.get('failure_instance_id') is None else
                        InstanceId(str(raw_col['failure_instance_id']))
                    ),
                    failure_reason=(
                        None if raw_col.get('failure_reason') is None else str(raw_col['failure_reason'])
                    ),
                )
            else:
                cfg = snapshot.config.collections[col_name]
                selected = new_state.startup_collection == cname
                active = selected or (new_state.startup_collection is None and cfg.autostart)
                new_state.collections[cname] = CollectionState(
                    name=cname,
                    desired_active=active,
                    desired_origin=DesiredOrigin.MANUAL if selected else DesiredOrigin.CONFIG,
                    activation_sequence=1 if active else 0,
                )

        raw_instances = data.get('instances') or {}
        for iid, spec in sorted(snapshot.instances.items()):
            raw_inst = raw_instances.get(str(iid))
            if isinstance(raw_inst, ta.Mapping):
                try:
                    desired_state = DesiredState(str(raw_inst.get('desired_state', DesiredState.INACTIVE.value)))
                except ValueError:
                    desired_state = DesiredState.INACTIVE
                try:
                    desired_origin = DesiredOrigin(str(raw_inst.get('desired_origin', DesiredOrigin.CONFIG.value)))
                except ValueError:
                    desired_origin = DesiredOrigin.CONFIG
                try:
                    process_state = ProcessState(str(raw_inst.get('process_state', ProcessState.STOPPED.value)))
                except ValueError:
                    process_state = ProcessState.STOPPED
                raw_run_id = raw_inst.get('run_id')
                run_id = None if raw_run_id is None else RunId(int(raw_run_id))
                is_live = run_id is not None and process_state in ENGINE_LIVE_PROCESS_STATES
                ready = bool(raw_inst.get('ready', False)) and process_state is ProcessState.RUNNING
                probes = {}
                for probe in spec.unit.health:
                    pstate = self._health.new_probe_state(probe)
                    if is_live and ready and probe.role in (HealthRole.STARTUP, HealthRole.READINESS):
                        pstate.status = HealthStatus.PASSING
                    probes[probe.name] = pstate
                new_state.instances[iid] = InstanceState(
                    instance_id=iid,
                    unit_name=spec.unit_name,
                    slot=spec.slot,
                    desired_spec=spec,
                    desired_state=desired_state,
                    desired_origin=desired_origin,
                    process_state=process_state,
                    run_id=run_id,
                    applied_spec=spec if is_live else None,
                    applied_spec_digest=spec.spec_digest if is_live else None,
                    spawn_confirmed=is_live,
                    started_at=0. if is_live else None,
                    ready=ready,
                    completed_successfully=bool(raw_inst.get('completed_successfully', False)),
                    last_return_code=(
                        None if raw_inst.get('last_return_code') is None else int(raw_inst['last_return_code'])
                    ),
                    resume_manual=bool(raw_inst.get('resume_manual', False)),
                    blocked_reason=(
                        None if raw_inst.get('blocked_reason') is None else str(raw_inst['blocked_reason'])
                    ),
                    start_stable=bool(raw_inst.get('start_stable', is_live)),
                    health=probes,
                )
            else:
                new_state.instances[iid] = InstanceState(
                    instance_id=iid,
                    unit_name=spec.unit_name,
                    slot=spec.slot,
                    desired_spec=spec,
                    desired_state=DesiredState.ACTIVE if spec.unit.autostart else DesiredState.INACTIVE,
                    desired_origin=DesiredOrigin.CONFIG,
                    health={
                        probe.name: self._health.new_probe_state(probe)
                        for probe in spec.unit.health
                    },
                )

        self.rehydrate(new_state)
