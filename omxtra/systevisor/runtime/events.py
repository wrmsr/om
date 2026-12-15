# @om-lite
# ruff: noqa: SLF001 UP006 UP007 UP037 UP045
import collections
import dataclasses as dc
import enum
import json
import typing as ta

from ..handoff.spi import HandoffEventSink
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..utils.io import atomic_write_text


##


@dc.dataclass(frozen=True)
class BusEvent:
    sequence: int
    at: float
    topic: str
    payload: ta.Any


@dc.dataclass(frozen=True)
class EventBatch:
    events: ta.Sequence[BusEvent]
    dropped_count: int


@dc.dataclass(frozen=True)
class EventCallbackFailure:
    subscription_id: int
    exception: Exception


@dc.dataclass(frozen=True)
class EventBusState:
    state_schema_version: int
    journal_capacity: int
    next_sequence: int
    journal: ta.Sequence[BusEvent]


class EventStream:
    def __init__(self, subscription_id: int, capacity: int) -> None:
        super().__init__()

        if capacity < 1:
            raise ValueError(capacity)
        self._subscription_id = subscription_id
        self._capacity = capacity
        self._events: ta.Deque[BusEvent] = collections.deque()
        self._dropped_count = 0
        self._closed = False

    @property
    def subscription_id(self) -> int:
        return self._subscription_id

    @property
    def closed(self) -> bool:
        return self._closed

    def close(self) -> None:
        self._closed = True
        self._events.clear()

    def _publish(self, event: BusEvent) -> None:
        if self._closed:
            return
        if len(self._events) >= self._capacity:
            self._events.popleft()
            self._dropped_count += 1
        self._events.append(event)

    def read(self, max_events: ta.Optional[int] = None) -> EventBatch:
        if max_events is not None and max_events < 1:
            raise ValueError(max_events)
        count = len(self._events) if max_events is None else min(len(self._events), max_events)
        events = tuple(self._events.popleft() for _ in range(count))
        dropped_count = self._dropped_count
        self._dropped_count = 0
        return EventBatch(events=events, dropped_count=dropped_count)


class EventSubscription:
    def __init__(self, event_bus: 'EventBus', subscription_id: int) -> None:
        super().__init__()

        self._event_bus = event_bus
        self._subscription_id = subscription_id
        self._closed = False

    @property
    def subscription_id(self) -> int:
        return self._subscription_id

    def close(self) -> None:
        if not self._closed:
            self._event_bus.unsubscribe(self._subscription_id)
            self._closed = True


def _event_bus_to_jsonable(value: ta.Any) -> ta.Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, enum.Enum):
        return value.value
    if dc.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _event_bus_to_jsonable(getattr(value, field.name))
            for field in dc.fields(value)
        }
    if isinstance(value, ta.Mapping):
        return {str(k): _event_bus_to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_event_bus_to_jsonable(item) for item in value]
    return repr(value)


class EventBus(HandoffParticipant, HandoffEventSink):
    def __init__(self, journal_capacity: int = 4096) -> None:
        super().__init__()

        if journal_capacity < 1:
            raise ValueError(journal_capacity)
        self._journal: ta.Deque[BusEvent] = collections.deque(maxlen=journal_capacity)
        self._callbacks: ta.Dict[int, ta.Callable[[BusEvent], None]] = {}
        self._streams: ta.Dict[int, EventStream] = {}
        self._next_subscription_id = 1
        self._next_sequence = 1

    @property
    def handoff_section(self) -> str:
        return 'events'

    @property
    def handoff_order(self) -> int:
        return 75

    @property
    def handoff_critical(self) -> bool:
        return False

    @property
    def next_sequence(self) -> int:
        return self._next_sequence

    @property
    def journal_capacity(self) -> int:
        return ta.cast(int, self._journal.maxlen)

    def set_journal_capacity(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError(capacity)
        if capacity != self._journal.maxlen:
            self._journal = collections.deque(self._journal, maxlen=capacity)

    def journal(self, after_sequence: int = 0) -> ta.Sequence[BusEvent]:
        return tuple(event for event in self._journal if event.sequence > after_sequence)

    def snapshot_state(self) -> EventBusState:
        return EventBusState(
            state_schema_version=1,
            journal_capacity=self.journal_capacity,
            next_sequence=self._next_sequence,
            journal=tuple(self._journal),
        )

    def rehydrate(self, state: EventBusState) -> None:
        if self._journal or self._callbacks or self._streams or self._next_sequence != 1:
            raise RuntimeError('event bus can only be rehydrated before use')
        if state.state_schema_version != 1:
            raise ValueError(f'unsupported event bus schema: {state.state_schema_version}')
        if state.journal_capacity < 1 or state.next_sequence < 1:
            raise ValueError('invalid event bus handoff state')
        previous_sequence = 0
        for event in state.journal:
            if event.sequence <= previous_sequence or event.sequence >= state.next_sequence:
                raise ValueError('invalid event journal sequence')
            previous_sequence = event.sequence
        if len(state.journal) > state.journal_capacity:
            raise ValueError('event journal exceeds its capacity')
        self._journal = collections.deque(state.journal, maxlen=state.journal_capacity)
        self._next_sequence = state.next_sequence

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        sidecar_name: ta.Optional[str] = None
        if not ctx.probe and self._journal:
            lines: ta.List[str] = []
            for event in self._journal:
                try:
                    encoded = json.dumps(
                        {
                            'sequence': event.sequence,
                            'at': event.at,
                            'topic': event.topic,
                            'payload': _event_bus_to_jsonable(event.payload),
                        },
                        ensure_ascii=False,
                        allow_nan=False,
                    )
                    lines.append(encoded)
                except (TypeError, ValueError):
                    continue
            if lines:
                sidecar_name = 'events.ndjson'
                try:
                    atomic_write_text(ctx.sidecar_path(sidecar_name), '\n'.join(lines) + '\n', mode=0o600)
                except OSError:
                    sidecar_name = None
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=False,
            data={
                'journal_capacity': self.journal_capacity,
                'next_sequence': self._next_sequence,
                'sidecar': sidecar_name,
            },
        )

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if section is None:
            return
        try:
            capacity = max(1, int(section.data.get('journal_capacity', self.journal_capacity)))
            next_seq = max(1, int(section.data.get('next_sequence', 1)))
        except (TypeError, ValueError):
            return
        self._journal = collections.deque(maxlen=capacity)
        self._next_sequence = max(self._next_sequence, next_seq)
        sidecar_name = section.data.get('sidecar')
        if isinstance(sidecar_name, str) and sidecar_name:
            try:
                with open(ctx.sidecar_path(sidecar_name), encoding='utf-8') as handle:
                    for line in handle:
                        line = line.strip()
                        if not line:
                            continue
                        obj = json.loads(line)
                        if isinstance(obj, dict) and isinstance(obj.get('topic'), str):
                            self._journal.append(BusEvent(
                                sequence=int(obj['sequence']),
                                at=float(obj['at']),
                                topic=obj['topic'],
                                payload=obj.get('payload'),
                            ))
            except (OSError, ValueError, KeyError, TypeError):
                pass

    def subscribe_callback(
            self,
            callback: ta.Callable[[BusEvent], None],
    ) -> EventSubscription:
        subscription_id = self._allocate_subscription_id()
        self._callbacks[subscription_id] = callback
        return EventSubscription(self, subscription_id)

    def subscribe_stream(self, capacity: int = 1024) -> EventStream:
        subscription_id = self._allocate_subscription_id()
        stream = EventStream(subscription_id, capacity)
        self._streams[subscription_id] = stream
        return stream

    def _allocate_subscription_id(self) -> int:
        subscription_id = self._next_subscription_id
        self._next_subscription_id += 1
        return subscription_id

    def unsubscribe(self, subscription_id: int) -> None:
        self._callbacks.pop(subscription_id, None)
        stream = self._streams.pop(subscription_id, None)
        if stream is not None:
            stream.close()

    def publish(
            self,
            topic: str,
            payload: ta.Any,
            at: float,
    ) -> ta.Tuple[BusEvent, ta.Sequence[EventCallbackFailure]]:
        if not topic:
            raise ValueError(topic)
        event = BusEvent(
            sequence=self._next_sequence,
            at=at,
            topic=topic,
            payload=payload,
        )
        self._next_sequence += 1
        self._journal.append(event)
        for subscription_id, stream in tuple(self._streams.items()):
            if stream.closed:
                self._streams.pop(subscription_id, None)
            else:
                stream._publish(event)

        failures: ta.List[EventCallbackFailure] = []
        for subscription_id, callback in tuple(self._callbacks.items()):
            try:
                callback(event)
            except Exception as exc:  # noqa: BLE001
                self._callbacks.pop(subscription_id, None)
                failures.append(EventCallbackFailure(subscription_id, exc))
        return event, tuple(failures)
