# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import enum
import typing as ta

from ..configs.models import ScheduleActionConfig
from ..configs.models import ScheduleActionKind
from ..configs.models import ScheduleTargetKind
from ..configs.models import UnitKind
from ..core.events import Event
from ..core.events import EventKind
from ..core.inputs import RestartInstanceCommand
from ..core.inputs import SetCollectionDesiredCommand
from ..core.inputs import SetInstanceDesiredCommand
from ..core.inputs import SetUnitDesiredCommand
from ..core.inputs import ShutdownCommand
from ..core.state import InstanceState
from ..core.states import CollectionStatus
from ..core.states import DesiredState
from ..core.states import ProcessState
from ..runtime.coordinator import RuntimeCoordinator
from ..runtime.events import BusEvent
from ..runtime.events import EventSubscription
from ..scheduling.sink import ScheduleTriggerSink
from ..utils.identities import CollectionName
from ..utils.identities import InstanceId
from ..utils.identities import UnitName
from .configs import ConfigController
from .operations import Operation
from .operations import OperationStatus
from .operations import OperationStore


##


class ControlGoalKind(enum.Enum):
    START = 'start'
    STOP = 'stop'
    RESTART = 'restart'
    SHUTDOWN = 'shutdown'


@dc.dataclass(frozen=True)
class ControlGoal:
    kind: ControlGoalKind
    instance_ids: ta.Sequence[InstanceId]
    initial_run_ids: ta.Mapping[InstanceId, ta.Optional[int]] = dc.field(default_factory=dict)
    collection_name: ta.Optional[CollectionName] = None


class ControlService(ScheduleTriggerSink):
    def __init__(
            self,
            coordinator: RuntimeCoordinator,
            config_controller: ConfigController,
            operations: OperationStore,
    ) -> None:
        super().__init__()

        self._coordinator = coordinator
        self._config_controller = config_controller
        self._operations = operations
        self._goals: ta.Dict[str, ControlGoal] = {}
        self._last_exited_run_ids: ta.Dict[InstanceId, int] = {}
        self._event_subscription: EventSubscription = (
            coordinator.event_bus.subscribe_callback(self._on_event)
        )

    @property
    def operations(self) -> OperationStore:
        return self._operations

    @property
    def coordinator(self) -> RuntimeCoordinator:
        return self._coordinator

    def is_operation_pending(self, operation_id: str) -> bool:
        operation = self._operations.get(operation_id)
        return operation is not None and operation.status is OperationStatus.PENDING

    def trigger_schedule_action(self, action: ScheduleActionConfig) -> str:
        if action.kind is ScheduleActionKind.SHUTDOWN:
            return self.shutdown().operation_id
        target = ta.cast(str, action.target)
        target_kind = ta.cast(ScheduleTargetKind, action.target_kind)
        if action.kind is ScheduleActionKind.RESTART:
            op = (
                self.restart_unit(target)
                if target_kind is ScheduleTargetKind.UNIT else
                self.restart_instance(target)
            )
            return op.operation_id
        active = action.kind is ScheduleActionKind.START
        if target_kind is ScheduleTargetKind.UNIT:
            return self.set_unit(target, active).operation_id
        if target_kind is ScheduleTargetKind.COLLECTION:
            return self.set_collection(target, active).operation_id
        return self.set_instance(target, active).operation_id

    def _instances_for_unit(self, unit_name: str) -> ta.Sequence[InstanceId]:
        return tuple(
            instance.instance_id
            for instance in self._coordinator.engine.state.instances.values()
            if instance.unit_name == unit_name
        )

    def _instances_for_collection(self, collection_name: str) -> ta.Sequence[InstanceId]:
        snapshot = self._coordinator.engine.state.snapshot
        if snapshot is None or collection_name not in snapshot.config.collections:
            return ()
        unit_names = set(snapshot.config.collections[collection_name].units)
        return tuple(
            instance.instance_id
            for instance in self._coordinator.engine.state.instances.values()
            if instance.unit_name in unit_names
        )

    def _create_goal(
            self,
            operation: Operation,
            kind: ControlGoalKind,
            instance_ids: ta.Sequence[InstanceId],
            *,
            collection_name: ta.Optional[CollectionName] = None,
    ) -> None:
        state = self._coordinator.engine.state
        self._goals[operation.operation_id] = ControlGoal(
            kind=kind,
            instance_ids=tuple(instance_ids),
            initial_run_ids={
                instance_id: state.instances[instance_id].run_id
                for instance_id in instance_ids
                if instance_id in state.instances
            },
            collection_name=collection_name,
        )

    def set_unit(self, unit_name: str, active: bool) -> Operation:
        operation = self._operations.create(f'unit.{"start" if active else "stop"}', unit_name)
        self._create_goal(
            operation,
            ControlGoalKind.START if active else ControlGoalKind.STOP,
            self._instances_for_unit(unit_name),
        )
        self._coordinator.submit(SetUnitDesiredCommand(
            UnitName(unit_name),
            active,
            operation.operation_id,
        ))
        self._refresh(operation.operation_id)
        return operation

    def set_collection(self, collection_name: str, active: bool) -> Operation:
        operation = self._operations.create(
            f'collection.{"start" if active else "stop"}',
            collection_name,
        )
        self._create_goal(
            operation,
            ControlGoalKind.START if active else ControlGoalKind.STOP,
            self._instances_for_collection(collection_name),
            collection_name=CollectionName(collection_name),
        )
        self._coordinator.submit(SetCollectionDesiredCommand(
            CollectionName(collection_name),
            active,
            operation.operation_id,
        ))
        self._refresh(operation.operation_id)
        return operation

    def set_instance(self, instance_id: str, active: bool) -> Operation:
        typed_instance_id = InstanceId(instance_id)
        operation = self._operations.create(f'instance.{"start" if active else "stop"}', instance_id)
        self._create_goal(
            operation,
            ControlGoalKind.START if active else ControlGoalKind.STOP,
            (typed_instance_id,),
        )
        self._coordinator.submit(SetInstanceDesiredCommand(
            typed_instance_id,
            active,
            operation.operation_id,
        ))
        self._refresh(operation.operation_id)
        return operation

    def restart_instance(self, instance_id: str) -> Operation:
        typed_instance_id = InstanceId(instance_id)
        operation = self._operations.create('instance.restart', instance_id)
        self._create_goal(operation, ControlGoalKind.RESTART, (typed_instance_id,))
        self._coordinator.submit(RestartInstanceCommand(
            typed_instance_id,
            operation.operation_id,
        ))
        self._refresh(operation.operation_id)
        return operation

    def restart_unit(self, unit_name: str) -> Operation:
        instance_ids = self._instances_for_unit(unit_name)
        operation = self._operations.create('unit.restart', unit_name)
        if not instance_ids:
            self._operations.finish(
                operation,
                OperationStatus.REJECTED,
                message=f'unknown unit: {unit_name}',
            )
            return operation
        self._create_goal(operation, ControlGoalKind.RESTART, instance_ids)
        for instance_id in instance_ids:
            self._coordinator.submit(RestartInstanceCommand(
                instance_id,
                operation.operation_id,
            ))
        self._refresh(operation.operation_id)
        return operation

    def shutdown(self) -> Operation:
        operation = self._operations.create('manager.shutdown')
        self._create_goal(
            operation,
            ControlGoalKind.SHUTDOWN,
            tuple(self._coordinator.engine.state.instances),
        )
        self._coordinator.submit(ShutdownCommand(operation.operation_id))
        self._refresh(operation.operation_id)
        return operation

    def check_config(self) -> Operation:
        operation = self._operations.create('config.check')
        result = self._config_controller.check(operation.operation_id)
        self._operations.finish(
            operation,
            OperationStatus.SUCCEEDED if result.attempt.valid else OperationStatus.REJECTED,
            message=None if result.attempt.valid else 'configuration is invalid',
            data={'attempt_sequence': result.attempt.sequence},
        )
        return operation

    def reload_config(self) -> Operation:
        operation = self._operations.create('config.reload')
        result = self._config_controller.reload(operation.operation_id)
        self._operations.finish(
            operation,
            OperationStatus.SUCCEEDED if result.attempt.applied else OperationStatus.REJECTED,
            message=None if result.attempt.applied else 'configuration is invalid',
            data={
                'attempt_sequence': result.attempt.sequence,
                'digest': result.attempt.digest,
            },
        )
        return operation

    def _on_event(self, event: BusEvent) -> None:
        if event.topic != 'engine' or not isinstance(event.payload, Event):
            return
        engine_event = event.payload
        if (
                engine_event.kind is EventKind.PROCESS_EXITED and
                engine_event.instance_id is not None and
                engine_event.run_id is not None
        ):
            self._last_exited_run_ids[engine_event.instance_id] = engine_event.run_id
            if engine_event.data.get('from_state') == 'running' and not engine_event.data.get('expected'):
                self._fail_starts(engine_event)
        if (
                engine_event.kind is EventKind.COMMAND_REJECTED and
                engine_event.request_id is not None
        ):
            operation = self._operations.get(engine_event.request_id)
            if operation is not None:
                self._operations.finish(
                    operation,
                    OperationStatus.REJECTED,
                    message=str(engine_event.data.get('message', 'command rejected')),
                )
                self._goals.pop(operation.operation_id, None)
        for operation_id in tuple(self._goals):
            self._refresh(operation_id)

    def _fail_starts(self, exited: Event) -> None:
        # A run which got as far as running and then died without meeting the goal is that attempt's answer. The unit's
        # own restart policy may well try again, but by the time anyone looks the instance is already on its way back
        # up, and an operation left to wait for a state it cannot observe would never finish.
        instance_id = exited.instance_id
        if instance_id is None:
            return
        for operation_id, goal in tuple(self._goals.items()):
            if goal.collection_name is not None or instance_id not in goal.instance_ids:
                continue
            if goal.kind is ControlGoalKind.RESTART:
                if exited.run_id == goal.initial_run_ids.get(instance_id):
                    continue
            elif goal.kind is not ControlGoalKind.START:
                continue
            operation = self._operations.get(operation_id)
            if operation is not None and operation.status is OperationStatus.PENDING:
                self._operations.finish(
                    operation,
                    OperationStatus.FAILED,
                    message=(
                        f'{instance_id} exited with status {exited.data.get("return_code")} '
                        f'before the operation completed'
                    ),
                )
            self._goals.pop(operation_id, None)

    def _goal_instances(self, goal: ControlGoal) -> ta.Sequence[InstanceState]:
        state = self._coordinator.engine.state
        return tuple(
            state.instances[instance_id]
            for instance_id in goal.instance_ids
            if instance_id in state.instances
        )

    @staticmethod
    def _start_succeeded(instance: InstanceState) -> bool:
        if instance.desired_spec.unit.kind is UnitKind.ONESHOT:
            return (
                instance.process_state is ProcessState.EXITED and
                instance.completed_successfully
            )
        return instance.process_state is ProcessState.RUNNING and instance.ready

    def _refresh(self, operation_id: str) -> None:
        operation = self._operations.get(operation_id)
        goal = self._goals.get(operation_id)
        if operation is None or goal is None or operation.status is not OperationStatus.PENDING:
            self._goals.pop(operation_id, None)
            return
        instances = self._goal_instances(goal)
        if len(instances) != len(goal.instance_ids):
            if goal.kind not in (ControlGoalKind.STOP, ControlGoalKind.SHUTDOWN):
                self._operations.finish(
                    operation,
                    OperationStatus.FAILED,
                    message='one or more target instances no longer exist',
                )
                self._goals.pop(operation_id, None)
                return

        if goal.collection_name is not None:
            collection = self._coordinator.engine.state.collections.get(goal.collection_name)
            if collection is None:
                self._operations.finish(
                    operation,
                    OperationStatus.FAILED,
                    message='target collection no longer exists',
                )
                self._goals.pop(operation_id, None)
                return
            if goal.kind is ControlGoalKind.START:
                if collection.status is CollectionStatus.READY:
                    self._operations.finish(operation, OperationStatus.SUCCEEDED)
                    self._goals.pop(operation_id, None)
                elif collection.status is CollectionStatus.FAILED:
                    self._operations.finish(
                        operation,
                        OperationStatus.FAILED,
                        message=collection.failure_reason or 'collection failed during startup',
                    )
                    self._goals.pop(operation_id, None)
                elif collection.status is CollectionStatus.DEGRADED and any(
                        instance.process_state in (ProcessState.FATAL, ProcessState.EXITED) and
                        not self._start_succeeded(instance)
                        for instance in instances
                ):
                    self._operations.finish(
                        operation,
                        OperationStatus.FAILED,
                        message='one or more collection members failed during startup',
                    )
                    self._goals.pop(operation_id, None)
                return
            if goal.kind is ControlGoalKind.STOP:
                if collection.status is CollectionStatus.INACTIVE:
                    self._operations.finish(operation, OperationStatus.SUCCEEDED)
                    self._goals.pop(operation_id, None)
                return

        succeeded = False
        failed_message: ta.Optional[str] = None
        if goal.kind is ControlGoalKind.START:
            succeeded = all(self._start_succeeded(instance) for instance in instances)
            if any(instance.process_state in (
                    ProcessState.FATAL,
                    ProcessState.EXITED,
            ) and not self._start_succeeded(instance) for instance in instances):
                failed_message = 'one or more instances terminated before startup completed'
        elif goal.kind in (ControlGoalKind.STOP, ControlGoalKind.SHUTDOWN):
            succeeded = all(
                instance.desired_state is not DesiredState.ACTIVE and instance.run_id is None
                for instance in instances
            )
        elif goal.kind is ControlGoalKind.RESTART:
            succeeded = bool(instances) and all(
                self._start_succeeded(instance) and
                (
                    self._last_exited_run_ids.get(instance.instance_id)
                    if instance.desired_spec.unit.kind is UnitKind.ONESHOT
                    else instance.run_id
                ) is not None and
                (
                    self._last_exited_run_ids.get(instance.instance_id)
                    if instance.desired_spec.unit.kind is UnitKind.ONESHOT
                    else instance.run_id
                ) != goal.initial_run_ids.get(instance.instance_id)
                for instance in instances
            )
            if any(
                    instance.process_state is ProcessState.FATAL or
                    (
                        instance.process_state is ProcessState.EXITED and
                        not self._start_succeeded(instance) and
                        self._last_exited_run_ids.get(instance.instance_id) != goal.initial_run_ids.get(instance.instance_id)  # noqa: E501
                    )
                    for instance in instances
            ):
                failed_message = 'restarted instance terminated before becoming ready'

        if succeeded:
            self._operations.finish(operation, OperationStatus.SUCCEEDED)
            self._goals.pop(operation_id, None)
        elif failed_message is not None:
            self._operations.finish(operation, OperationStatus.FAILED, message=failed_message)
            self._goals.pop(operation_id, None)

    def close(self) -> None:
        self._event_subscription.close()
        self._goals.clear()
        self._last_exited_run_ids.clear()
