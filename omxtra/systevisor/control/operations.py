# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import enum
import typing as ta

from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffOperationSink
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..runtime.events import EventBus
from ..utils.clocks import Clock


##


class OperationStatus(enum.Enum):
    PENDING = 'pending'
    SUCCEEDED = 'succeeded'
    REJECTED = 'rejected'
    FAILED = 'failed'


@dc.dataclass()
class Operation:
    operation_id: str
    kind: str
    target: ta.Optional[str]
    created_at: float
    status: OperationStatus = OperationStatus.PENDING
    completed_at: ta.Optional[float] = None
    message: ta.Optional[str] = None
    data: ta.Mapping[str, ta.Any] = dc.field(default_factory=dict)


@dc.dataclass(frozen=True)
class OperationStoreState:
    state_schema_version: int
    capacity: int
    next_id: int
    operations: ta.Sequence[Operation]


class OperationStore(HandoffParticipant, HandoffOperationSink):
    def __init__(
            self,
            event_bus: EventBus,
            clock: Clock,
            capacity: int = 4096,
    ) -> None:
        super().__init__()

        if capacity < 1:
            raise ValueError(capacity)
        self._event_bus = event_bus
        self._clock = clock
        self._capacity = capacity
        self._operations: ta.Dict[str, Operation] = {}
        self._next_id = 1

    @property
    def handoff_section(self) -> str:
        return 'operations'

    @property
    def handoff_order(self) -> int:
        return 90

    @property
    def handoff_critical(self) -> bool:
        return False

    def create_operation(self, kind: str, target: str) -> str:
        return self.create(kind, target).operation_id

    def finish_operation(
            self,
            operation_id: str,
            status: str,
            *,
            message: ta.Optional[str] = None,
            data: ta.Optional[ta.Mapping[str, ta.Any]] = None,
    ) -> None:
        operation = self._operations.get(operation_id)
        if operation is None:
            return
        self.finish(operation, OperationStatus(status), message=message, data=data)

    def handoff_blockers(self) -> ta.Sequence[str]:
        return tuple(
            f'operation {op.operation_id} ({op.kind}) is pending'
            for op in self._operations.values()
            if op.status is OperationStatus.PENDING and op.kind != 'manager.self_update'
        )

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=False,
            data={
                'capacity': self._capacity,
                'next_id': self._next_id,
                'operations': [
                    {
                        'operation_id': op.operation_id,
                        'kind': op.kind,
                        'target': op.target,
                        'created_at': op.created_at,
                        'status': op.status.value,
                        'completed_at': op.completed_at,
                        'message': op.message,
                        'data': dict(op.data),
                    }
                    for op in self._operations.values()
                ],
            },
        )

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if section is None:
            return
        data = section.data
        raw_ops = data.get('operations')
        if not isinstance(raw_ops, ta.Sequence) or isinstance(raw_ops, (str, bytes)):
            return
        capacity = max(1, int(data.get('capacity', self._capacity)))
        next_id = max(1, int(data.get('next_id', 1)))
        restored: ta.List[Operation] = []
        for item in raw_ops:
            if not isinstance(item, ta.Mapping):
                continue
            try:
                raw_data = item.get('data')
                restored.append(Operation(
                    operation_id=str(item['operation_id']),
                    kind=str(item['kind']),
                    target=None if item.get('target') is None else str(item['target']),
                    created_at=float(item.get('created_at', 0.)),
                    status=OperationStatus(str(item.get('status', OperationStatus.FAILED.value))),
                    completed_at=None if item.get('completed_at') is None else float(item['completed_at']),
                    message=None if item.get('message') is None else str(item['message']),
                    data=dict(raw_data) if isinstance(raw_data, ta.Mapping) else {},
                ))
            except (KeyError, TypeError, ValueError):
                continue
        self.rehydrate(OperationStoreState(
            state_schema_version=1,
            capacity=max(capacity, len(restored)),
            next_id=next_id,
            operations=tuple(restored),
        ))

    def create(self, kind: str, target: ta.Optional[str] = None) -> Operation:
        operation_id = f'op-{self._next_id:08d}'
        self._next_id += 1
        operation = Operation(
            operation_id=operation_id,
            kind=kind,
            target=target,
            created_at=self._clock.monotonic(),
        )
        self._operations[operation_id] = operation
        self._trim()
        self._event_bus.publish('operation.created', operation, self._clock.monotonic())
        return operation

    def _trim(self) -> None:
        while len(self._operations) > self._capacity:
            for operation_id, operation in self._operations.items():
                if operation.status is not OperationStatus.PENDING:
                    del self._operations[operation_id]
                    break
            else:
                break

    def finish(
            self,
            operation: Operation,
            status: OperationStatus,
            *,
            message: ta.Optional[str] = None,
            data: ta.Optional[ta.Mapping[str, ta.Any]] = None,
    ) -> None:
        if operation.status is not OperationStatus.PENDING:
            return
        if status is OperationStatus.PENDING:
            raise ValueError(status)
        operation.status = status
        operation.completed_at = self._clock.monotonic()
        operation.message = message
        operation.data = dict(data or {})
        self._event_bus.publish('operation.completed', operation, self._clock.monotonic())

    def get(self, operation_id: str) -> ta.Optional[Operation]:
        return self._operations.get(operation_id)

    def list(self) -> ta.Sequence[Operation]:
        return tuple(self._operations.values())

    def snapshot_state(self) -> OperationStoreState:
        return OperationStoreState(
            state_schema_version=1,
            capacity=self._capacity,
            next_id=self._next_id,
            operations=tuple(self._operations.values()),
        )

    def rehydrate(self, state: OperationStoreState) -> None:
        if self._operations or self._next_id != 1:
            raise RuntimeError('operation store can only be rehydrated before use')
        if state.state_schema_version != 1:
            raise ValueError(f'unsupported operation store schema: {state.state_schema_version}')
        if state.capacity < 1 or state.next_id < 1 or len(state.operations) > state.capacity:
            raise ValueError('invalid operation store handoff state')
        operations: ta.Dict[str, Operation] = {}
        for operation in state.operations:
            if operation.operation_id in operations:
                raise ValueError(f'duplicate operation id: {operation.operation_id}')
            operations[operation.operation_id] = operation
        self._capacity = state.capacity
        self._next_id = state.next_id
        self._operations = operations
