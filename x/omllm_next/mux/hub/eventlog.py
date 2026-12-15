import asyncio
import time
import typing as ta

from omcore import check

from ..types.events import MuxEvent
from ..types.events import MuxEventEnvelope


EventSubscriber: ta.TypeAlias = ta.Callable[[MuxEventEnvelope], None]


##


class MuxEventLog:
    """
    Append-only, sequence-numbered event log for the entire multiplexer hub.

    Single-event-loop by design: waiters share one coalesced asyncio Future (`changed()`) so N SSE streams, the local
    TUI, and Telegram bridge wake up in O(1) without polling.
    """

    def __init__(self, *, max_entries: int = 50_000) -> None:
        super().__init__()

        check.arg(max_entries > 0)
        self._max_entries = max_entries

        self._entries: list[MuxEventEnvelope] = []
        self._last_seq = 0
        self._changed: asyncio.Future[None] | None = None
        self._subscribers: dict[int, EventSubscriber] = {}
        self._next_sub_id = 1

    @property
    def last_seq(self) -> int:
        return self._last_seq

    @property
    def entries(self) -> ta.Sequence[MuxEventEnvelope]:
        return self._entries

    def subscribe(self, fn: EventSubscriber) -> ta.Callable[[], None]:
        sub_id = self._next_sub_id
        self._next_sub_id += 1
        self._subscribers[sub_id] = fn

        def unsubscribe() -> None:
            self._subscribers.pop(sub_id, None)

        return unsubscribe

    def append(
            self,
            event: MuxEvent,
            *,
            session_id: str | None = None,
            ts: float | None = None,
    ) -> MuxEventEnvelope:
        self._last_seq += 1
        env = MuxEventEnvelope(
            seq=self._last_seq,
            ts=time.time() if ts is None else ts,
            session_id=session_id,
            event=event,
        )

        self._entries.append(env)
        if len(self._entries) > self._max_entries:
            overflow = len(self._entries) - self._max_entries
            del self._entries[:overflow]

        if (fut := self._changed) is not None and not fut.done():
            self._changed = None
            fut.set_result(None)

        for sub in list(self._subscribers.values()):
            sub(env)

        return env

    def since(
            self,
            after: int = 0,
            *,
            session_id: str | None = None,
    ) -> list[MuxEventEnvelope]:
        check.arg(after >= 0)
        if not self._entries:
            return []

        first_seq = self._entries[0].seq
        start_idx = max(0, after + 1 - first_seq)
        chunk = self._entries[start_idx:]

        if session_id is None:
            return list(chunk)

        return [
            e
            for e in chunk
            if e.session_id is None or e.session_id == session_id
        ]

    def changed(self) -> asyncio.Future[None]:
        if self._changed is None or self._changed.done():
            self._changed = asyncio.get_running_loop().create_future()
        return self._changed
