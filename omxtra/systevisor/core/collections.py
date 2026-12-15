# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from ..configs.models import DependencyCondition
from ..configs.models import DependencyFollow
from ..configs.models import HealthRole
from ..configs.models import UnitKind
from ..configs.snapshots import ConfigSnapshot
from ..configs.snapshots import DesiredInstanceSpec
from ..utils.identities import CollectionName
from ..utils.identities import InstanceId
from ..utils.identities import UnitName
from .engine_ctx import ENGINE_DELIBERATE_ORIGINS
from .engine_ctx import ENGINE_HELD_REASON_SUFFIXES
from .engine_ctx import ENGINE_LIVE_PROCESS_STATES
from .engine_ctx import ENGINE_RECOMPUTED_ORIGINS
from .engine_ctx import ENGINE_TERMINAL_PROCESS_STATES
from .engine_ctx import EngineContext
from .events import EventKind
from .state import CollectionState
from .state import InstanceState
from .states import CollectionStatus
from .states import DesiredOrigin
from .states import DesiredState
from .states import HealthStatus
from .states import ProcessState


##


class EngineCollections:
    """Dependency graph reconciliation, ordering, restart propagation, and collection status tracking."""

    def __init__(self, ctx: EngineContext) -> None:
        super().__init__()

        self._ctx = ctx

    # A note on `priority`, because it is easy to assume it does more than it does.
    #
    # `priority` decides the order in which units are *considered* within a single step, and nothing else: lower
    # priorities are spawned first by `start_order`, higher priorities are signalled first by `stop_order`. It is
    # never waited on. Every unit that is free to start is started in the same step, and every unit that is free to
    # stop is signalled in the same step, however far apart their priorities are.
    #
    # Anything that must be waited on is a dependency - `requires`, `wants`, `after`, `before` - and it is the
    # dependency graph that makes one unit wait for another to start or to exit. Priority only breaks ties among
    # units the graph leaves unordered.

    def stop_order(self) -> ta.Sequence[InstanceState]:
        return tuple(sorted(
            self._ctx.state.instances.values(),
            key=lambda instance: (
                -instance.desired_spec.unit.priority,
                instance.unit_name,
                -instance.slot,
            ),
        ))

    def start_order(self) -> ta.Sequence[InstanceState]:
        return tuple(sorted(
            self._ctx.state.instances.values(),
            key=lambda instance: (
                instance.desired_spec.unit.priority,
                instance.unit_name,
                instance.slot,
            ),
        ))

    def configured_desired_from_snapshot(
            self,
            spec: DesiredInstanceSpec,
            snapshot: ta.Optional[ConfigSnapshot],
    ) -> ta.Tuple[DesiredState, DesiredOrigin]:
        state = self._ctx.state
        if state.shutting_down:
            return DesiredState.INACTIVE, DesiredOrigin.SHUTDOWN
        override = state.unit_desired_overrides.get(spec.unit_name)
        if override is not None:
            return (
                DesiredState.ACTIVE if override else DesiredState.INACTIVE,
                DesiredOrigin.MANUAL,
            )

        active_collection = False
        if snapshot is not None:
            for collection_name, config in snapshot.config.collections.items():
                if spec.unit_name not in config.units:
                    continue
                collection = state.collections.get(CollectionName(collection_name))
                if collection is None:
                    continue
                if (
                        not collection.desired_active and
                        collection.desired_origin in {
                            DesiredOrigin.MANUAL,
                            DesiredOrigin.COLLECTION_FAILURE,
                        }
                ):
                    return DesiredState.INACTIVE, DesiredOrigin.COLLECTION
                active_collection = active_collection or collection.desired_active

        if active_collection:
            return DesiredState.ACTIVE, DesiredOrigin.COLLECTION
        if state.startup_collection is not None:
            return DesiredState.INACTIVE, DesiredOrigin.CONFIG
        return (
            DesiredState.ACTIVE if spec.unit.autostart else DesiredState.INACTIVE,
            DesiredOrigin.CONFIG,
        )

    def sync_collections(self, snapshot: ConfigSnapshot, now: float) -> None:
        state = self._ctx.state
        previous_names = set(state.collections)
        desired_names = {CollectionName(name) for name in snapshot.config.collections}
        for name in sorted(desired_names - previous_names):
            config = snapshot.config.collections[name]
            selected = state.startup_collection == name
            desired_active = selected or (state.startup_collection is None and config.autostart)
            collection = CollectionState(
                name=name,
                desired_active=desired_active,
                desired_origin=(
                    DesiredOrigin.MANUAL if selected else DesiredOrigin.CONFIG
                ),
                activation_sequence=1 if desired_active else 0,
            )
            state.collections[name] = collection
            self._ctx.emit_collection_event(
                EventKind.COLLECTION_ADDED,
                collection,
                now,
                data={'desired_active': desired_active},
            )

        for name in sorted(desired_names & previous_names):
            collection = state.collections[name]
            if collection.desired_origin is DesiredOrigin.CONFIG:
                config = snapshot.config.collections[name]
                collection.desired_active = (
                    state.startup_collection == name or
                    (state.startup_collection is None and config.autostart)
                )

        for name in sorted(previous_names - desired_names):
            collection = state.collections.pop(name)
            self._ctx.emit_collection_event(EventKind.COLLECTION_REMOVED, collection, now)

    def followers(self, follow: DependencyFollow) -> ta.Mapping[UnitName, ta.AbstractSet[UnitName]]:
        result: ta.Dict[UnitName, ta.Set[UnitName]] = {}
        for instance in self._ctx.state.instances.values():
            for name, requirement in instance.desired_spec.unit.dependencies.requires.items():
                if follow in requirement.follow:
                    result.setdefault(UnitName(name), set()).add(instance.unit_name)
        return result

    def propagate_restart(self, unit_names: ta.Iterable[UnitName], now: float) -> None:
        pending = list(unit_names)
        if not pending:
            return
        followers = self.followers(DependencyFollow.RESTART)
        seen = set(pending)
        while pending:
            requirement_name = pending.pop(0)
            for follower_name in sorted(followers.get(requirement_name, ())):
                if follower_name in seen:
                    continue
                seen.add(follower_name)
                followed = False
                for instance in self._ctx.instances_for_unit(follower_name):
                    if (
                            instance.desired_state is DesiredState.ACTIVE and
                            instance.process_state in {ProcessState.STARTING, ProcessState.RUNNING}
                    ):
                        instance.restart_requested = True
                        followed = True
                        self._ctx.emit_event(
                            EventKind.RESTART_FOLLOWED,
                            now,
                            instance=instance,
                            data={'requirement': requirement_name},
                        )
                if followed:
                    pending.append(follower_name)

    def reconcile_dependency_desires(self, snapshot: ConfigSnapshot, now: float) -> None:
        """
        Settles what every instance is wanted to be doing. Three things bear on it beyond the instance's own base
        desire: an active unit claims the units it requires or wants; a unit whose requirement is down on purpose, or
        has failed, is held down if it follows that; and a held unit claims nothing. Holds only ever accumulate, so
        this settles.
        """

        state = self._ctx.state
        instances = [
            instance
            for instance in state.instances.values()
            if instance.desired_state is not DesiredState.REMOVED
        ]
        by_unit: ta.Dict[UnitName, ta.List[InstanceState]] = {}
        base: ta.Dict[InstanceId, ta.Tuple[DesiredState, DesiredOrigin]] = {}
        for instance in instances:
            by_unit.setdefault(instance.unit_name, []).append(instance)
            if instance.desired_origin not in ENGINE_RECOMPUTED_ORIGINS:
                base[instance.instance_id] = (instance.desired_state, instance.desired_origin)
            elif instance.desired_origin is DesiredOrigin.FOLLOW and instance.resume_manual:
                base[instance.instance_id] = (DesiredState.ACTIVE, DesiredOrigin.MANUAL)
            else:
                base[instance.instance_id] = self.configured_desired_from_snapshot(instance.desired_spec, snapshot)

        overrides = state.unit_desired_overrides
        failed_units = {
            unit_name
            for unit_name, unit_instances in by_unit.items()
            if any(self.member_failure(instance) is not None for instance in unit_instances)
        }
        hard_claims: ta.Set[UnitName] = set()
        soft_claims: ta.Set[UnitName] = set()

        def wanted(instance: InstanceState) -> ta.Tuple[DesiredState, DesiredOrigin]:
            desired, origin = base[instance.instance_id]
            if (
                    desired is not DesiredState.ACTIVE and
                    instance.desired_origin in ENGINE_RECOMPUTED_ORIGINS and
                    overrides.get(instance.unit_name) is not False
            ):
                if instance.unit_name in hard_claims or (
                        instance.unit_name in soft_claims and
                        origin is DesiredOrigin.CONFIG
                ):
                    return DesiredState.ACTIVE, DesiredOrigin.DEPENDENCY
            return desired, origin

        def unit_wanted(unit_name: UnitName) -> bool:
            return any(wanted(instance)[0] is DesiredState.ACTIVE for instance in by_unit.get(unit_name, ()))

        held: ta.Dict[UnitName, str] = {}

        def down_on_purpose(unit_name: UnitName) -> bool:
            if unit_name in held:
                return True
            return any(
                wanted(instance)[0] is not DesiredState.ACTIVE and
                base[instance.instance_id][1] in ENGINE_DELIBERATE_ORIGINS
                for instance in by_unit.get(unit_name, ())
            )

        while True:
            hard_claims.clear()
            soft_claims.clear()
            pending = sorted(unit_name for unit_name in by_unit if unit_name not in held and unit_wanted(unit_name))
            claiming = set(pending)
            while pending:
                unit = snapshot.config.units.get(pending.pop(0))
                if unit is None:
                    continue
                edges = [
                    (UnitName(name), DependencyFollow.STOP in requirement.follow)
                    for name, requirement in unit.dependencies.requires.items()
                ]
                edges.extend((UnitName(name), False) for name in unit.dependencies.wants)
                for dependency, follows_stop in edges:
                    if overrides.get(dependency) is False:
                        continue
                    (soft_claims if follows_stop else hard_claims).add(dependency)
                    if dependency not in claiming and dependency not in held and unit_wanted(dependency):
                        claiming.add(dependency)
                        pending.append(dependency)

            newly_held: ta.Dict[UnitName, str] = {}
            for unit_name in sorted(by_unit):
                unit = snapshot.config.units.get(unit_name)
                if unit_name in held or unit is None or not unit_wanted(unit_name):
                    continue
                for name, requirement in sorted(unit.dependencies.requires.items()):
                    dependency = UnitName(name)
                    if DependencyFollow.STOP in requirement.follow and down_on_purpose(dependency):
                        newly_held[unit_name] = f'{name}:stopped'
                        break
                    if DependencyFollow.FAILURE in requirement.follow and dependency in failed_units:
                        newly_held[unit_name] = f'{name}:failed'
                        break
            if not newly_held:
                break
            held.update(newly_held)

        for instance in instances:
            desired_state, desired_origin = wanted(instance)
            held_reason = held.get(instance.unit_name)
            resume_manual = False
            if held_reason is not None and desired_state is DesiredState.ACTIVE:
                resume_manual = desired_origin is DesiredOrigin.MANUAL
                desired_state, desired_origin = DesiredState.INACTIVE, DesiredOrigin.FOLLOW
            else:
                held_reason = None

            previous_desired_state = instance.desired_state
            if (
                    (desired_state, desired_origin) != (instance.desired_state, instance.desired_origin) or
                    resume_manual != instance.resume_manual
            ):
                self._ctx.change_desired(instance, desired_state, desired_origin, now, resume_manual=resume_manual)
            if (
                    previous_desired_state is not DesiredState.ACTIVE and
                    desired_state is DesiredState.ACTIVE and
                    instance.process_state in {ProcessState.EXITED, ProcessState.FATAL}
            ):
                instance.start_failures = 0
                instance.unstable_restarts = 0
                instance.completed_successfully = False
                self._ctx.transition(instance, ProcessState.STOPPED, now, 'configured_reactivation')

            if held_reason is not None:
                self._ctx.update_blocked_reason(instance, held_reason, now)
            elif instance.blocked_reason is not None and instance.blocked_reason.endswith(
                    ENGINE_HELD_REASON_SUFFIXES,
            ):
                self._ctx.update_blocked_reason(instance, None, now)

    def dependency_condition_met(
            self,
            dependency_name: str,
            condition: DependencyCondition,
    ) -> bool:
        instances = self._ctx.instances_for_unit(UnitName(dependency_name))
        if not instances:
            return False
        if condition is DependencyCondition.STARTED:
            return all(instance.process_state in {
                ProcessState.STARTING,
                ProcessState.RUNNING,
            } for instance in instances)
        if condition is DependencyCondition.RUNNING:
            return all(instance.process_state is ProcessState.RUNNING for instance in instances)
        if condition is DependencyCondition.READY:
            return all(
                instance.process_state is ProcessState.RUNNING and instance.ready
                for instance in instances
            )
        if condition is DependencyCondition.COMPLETED:
            return all(
                instance.process_state is ProcessState.EXITED and instance.completed_successfully
                for instance in instances
            )
        raise TypeError(condition)

    def ordering_dependency_settled(self, dependency_name: str) -> bool:
        instances = self._ctx.instances_for_unit(UnitName(dependency_name))
        return bool(instances) and all(
            (
                instance.desired_state is not DesiredState.ACTIVE and
                instance.process_state in ENGINE_TERMINAL_PROCESS_STATES
            ) or instance.process_state in {
                ProcessState.RUNNING,
                ProcessState.EXITED,
                ProcessState.FATAL,
            }
            for instance in instances
        )

    def blocking_dependency(self, instance: InstanceState) -> ta.Optional[str]:
        dependencies = instance.desired_spec.unit.dependencies
        for dependency_name, requirement in sorted(dependencies.requires.items()):
            if not self.dependency_condition_met(dependency_name, requirement.condition):
                return f'{dependency_name}:{requirement.condition.value}'

        ordering_names = set(dependencies.wants)
        ordering_names.update(dependencies.after)
        snapshot = self._ctx.state.snapshot
        if snapshot is not None:
            for other_name, other_unit in snapshot.config.units.items():
                if instance.unit_name in other_unit.dependencies.before:
                    ordering_names.add(other_name)
        for dependency_name in sorted(ordering_names):
            if not self.ordering_dependency_settled(dependency_name):
                return f'{dependency_name}:ordering'
        return None

    def restarting_follower(
            self,
            instance: InstanceState,
            restart_followers: ta.Mapping[UnitName, ta.AbstractSet[UnitName]],
    ) -> ta.Optional[str]:
        for follower_name in sorted(restart_followers.get(instance.unit_name, ())):
            if any(
                    follower.restart_requested and follower.process_state in ENGINE_LIVE_PROCESS_STATES
                    for follower in self._ctx.instances_for_unit(follower_name)
            ):
                return f'{follower_name}:restarting'
        return None

    def stop_dependents(self) -> ta.Mapping[UnitName, ta.AbstractSet[UnitName]]:
        # Use each live instance's active (applied) spec so stopping a process after reload or removal still orders
        # shutdown by the dependency topology under which it was started.
        dependents: ta.Dict[UnitName, ta.Set[UnitName]] = {}
        for instance in self._ctx.state.instances.values():
            dependencies = self._ctx.active_spec(instance).unit.dependencies
            for name in (*dependencies.requires, *dependencies.wants, *dependencies.after):
                dependents.setdefault(UnitName(name), set()).add(instance.unit_name)
            for name in dependencies.before:
                dependents.setdefault(instance.unit_name, set()).add(UnitName(name))
        return dependents

    def members(self, collection_name: CollectionName) -> ta.Sequence[InstanceState]:
        snapshot = self._ctx.state.snapshot
        if snapshot is None:
            return ()
        config = snapshot.config.collections.get(collection_name)
        if config is None:
            return ()
        unit_names = frozenset(config.units)
        return tuple(
            instance
            for instance in self._ctx.state.instances.values()
            if instance.unit_name in unit_names
        )

    @staticmethod
    def member_failure(instance: InstanceState) -> ta.Optional[str]:
        if instance.process_state is ProcessState.FATAL:
            return 'fatal'
        if (
                instance.desired_state is DesiredState.INACTIVE and
                instance.desired_origin is DesiredOrigin.HEALTH
        ):
            return 'health_stop'
        if instance.process_state is ProcessState.EXITED:
            if (
                    instance.desired_spec.unit.kind is UnitKind.ONESHOT and
                    instance.completed_successfully
            ):
                return None
            return 'terminal_exit'
        return None

    def apply_failures(self, now: float) -> None:
        snapshot = self._ctx.state.snapshot
        if snapshot is None:
            return
        changed = False
        for name, collection in self._ctx.state.collections.items():
            config = snapshot.config.collections.get(name)
            if config is None or not config.stop_together or not collection.desired_active:
                continue
            failure = next((
                (instance, reason)
                for instance in self.members(name)
                if (reason := self.member_failure(instance)) is not None
            ), None)
            if failure is None:
                continue
            instance, reason = failure
            collection.desired_active = False
            collection.desired_origin = DesiredOrigin.COLLECTION_FAILURE
            collection.failure_instance_id = instance.instance_id
            collection.failure_reason = reason
            self._ctx.emit_collection_event(
                EventKind.COLLECTION_STOP_TOGETHER,
                collection,
                now,
                data={'instance_id': instance.instance_id, 'reason': reason},
            )
            self._ctx.emit_collection_event(
                EventKind.COLLECTION_DESIRED_CHANGED,
                collection,
                now,
                data={'from': True, 'to': False, 'origin': 'collection_failure'},
            )
            changed = True
        if changed:
            self.reconcile_dependency_desires(snapshot, now)

    @staticmethod
    def member_ready(instance: InstanceState) -> bool:
        if instance.desired_spec.unit.kind is UnitKind.ONESHOT:
            return (
                instance.process_state is ProcessState.EXITED and
                instance.completed_successfully
            )
        return instance.process_state is ProcessState.RUNNING and instance.ready

    @staticmethod
    def member_degraded(instance: InstanceState) -> bool:
        return (
            instance.process_state is ProcessState.RUNNING and
            not instance.ready and
            any(
                health.role is HealthRole.READINESS and
                health.status is HealthStatus.FAILING
                for health in instance.health.values()
            )
        )

    def collection_status(self, collection: CollectionState) -> CollectionStatus:
        members = self.members(collection.name)
        if collection.failure_reason is not None:
            return CollectionStatus.FAILED
        if not collection.desired_active:
            if any(
                    instance.desired_origin is DesiredOrigin.COLLECTION and
                    instance.process_state in ENGINE_LIVE_PROCESS_STATES
                    for instance in members
            ):
                return CollectionStatus.STOPPING
            return CollectionStatus.INACTIVE
        if any(self.member_failure(instance) is not None for instance in members):
            return CollectionStatus.DEGRADED
        if any(self.member_degraded(instance) for instance in members):
            return CollectionStatus.DEGRADED
        if members and all(self.member_ready(instance) for instance in members):
            return CollectionStatus.READY
        return CollectionStatus.STARTING

    def refresh_statuses(self, now: float) -> None:
        for collection in self._ctx.state.collections.values():
            status = self.collection_status(collection)
            if status is collection.status:
                continue
            previous = collection.status
            collection.status = status
            self._ctx.emit_collection_event(
                EventKind.COLLECTION_STATUS_CHANGED,
                collection,
                now,
                data={'from': previous.value, 'to': status.value},
            )
