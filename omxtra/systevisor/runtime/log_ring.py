# @om-lite
# ruff: noqa: UP006 UP007 UP037 UP045
import dataclasses as dc
import enum
import os
import re
import typing as ta

from omcore.io.fdio.handlers import FdioHandler

from ..configs.models import OutputConfig
from ..utils.identities import InstanceId
from ..utils.identities import RunId


##


_LOG_RING_ANSI_ESCAPE_RE = re.compile(
    rb'(?:\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\))',
)


def strip_ansi_bytes(data: bytes) -> bytes:
    return _LOG_RING_ANSI_ESCAPE_RE.sub(b'', data)


class LogStream(enum.Enum):
    STDOUT = 'stdout'
    STDERR = 'stderr'


@dc.dataclass(frozen=True)
class LogRead:
    requested_offset: int
    start_offset: int
    end_offset: int
    data: bytes
    gap_bytes: int


@dc.dataclass(frozen=True)
class LogChunkEvent:
    run_id: RunId
    instance_id: InstanceId
    stream: LogStream
    start_offset: int
    end_offset: int
    data: bytes


@dc.dataclass(frozen=True)
class LogChannelInfo:
    run_id: RunId
    instance_id: InstanceId
    stream: LogStream
    start_offset: int
    end_offset: int
    retired: bool


@dc.dataclass(frozen=True)
class LogChannelState:
    state_schema_version: int
    run_id: RunId
    instance_id: InstanceId
    stream: LogStream
    config: OutputConfig
    data: bytes
    end_offset: int
    retired: bool
    created_at: float
    last_activity_at: ta.Optional[float]


class ByteRingBuffer:
    def __init__(self, capacity: int) -> None:
        super().__init__()

        if capacity < 0:
            raise ValueError(capacity)
        self._capacity = capacity
        self._buffer = bytearray()
        self._end_offset = 0

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def start_offset(self) -> int:
        return self._end_offset - len(self._buffer)

    @property
    def end_offset(self) -> int:
        return self._end_offset

    def append(self, data: bytes) -> ta.Tuple[int, int]:
        start_offset = self._end_offset
        self._end_offset += len(data)
        if self._capacity == 0:
            self._buffer.clear()
        elif len(data) >= self._capacity:
            self._buffer[:] = data[-self._capacity:]
        else:
            self._buffer.extend(data)
            excess = len(self._buffer) - self._capacity
            if excess > 0:
                del self._buffer[:excess]
        return start_offset, self._end_offset

    def resize(self, capacity: int) -> None:
        if capacity < 0:
            raise ValueError(capacity)
        self._capacity = capacity
        if capacity == 0:
            self._buffer.clear()
        elif len(self._buffer) > capacity:
            del self._buffer[:-capacity]

    def read(self, offset: int, max_bytes: ta.Optional[int] = None) -> LogRead:
        if offset < 0:
            raise ValueError(offset)
        if max_bytes is not None and max_bytes < 0:
            raise ValueError(max_bytes)
        available_start = self.start_offset
        effective_start = min(max(offset, available_start), self._end_offset)
        gap_bytes = max(0, available_start - offset)
        index = effective_start - available_start
        data = bytes(self._buffer[index:])
        if max_bytes is not None:
            data = data[:max_bytes]
        return LogRead(
            requested_offset=offset,
            start_offset=effective_start,
            end_offset=effective_start + len(data),
            data=data,
            gap_bytes=gap_bytes,
        )

    def snapshot(self) -> ta.Tuple[bytes, int]:
        return bytes(self._buffer), self._end_offset

    def rehydrate(self, data: bytes, end_offset: int) -> None:
        if self._end_offset or self._buffer:
            raise RuntimeError('ring buffer can only be rehydrated before use')
        if end_offset < len(data) or len(data) > self._capacity:
            raise ValueError('invalid ring buffer handoff state')
        self._buffer[:] = data
        self._end_offset = end_offset


class ProcessOutputFdioHandler(FdioHandler):
    def __init__(
            self,
            fd: int,
            run_id: RunId,
            stream: LogStream,
            callback: ta.Callable[[bytes], None],
            on_closed: ta.Optional[ta.Callable[[], None]] = None,
    ) -> None:
        super().__init__()

        self._fd = fd
        self._run_id = run_id
        self._stream = stream
        self._callback = callback
        self._on_closed = on_closed
        self._closed = False

    def fd(self) -> int:
        return self._fd

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def run_id(self) -> RunId:
        return self._run_id

    @property
    def stream(self) -> LogStream:
        return self._stream

    def close(self) -> None:
        if not self._closed:
            os.close(self._fd)
            self._closed = True
            if self._on_closed is not None:
                self._on_closed()

    def readable(self) -> bool:
        return not self._closed

    def on_readable(self) -> None:
        while not self._closed:
            try:
                data = os.read(self._fd, 64 * 1024)
            except BlockingIOError:
                return
            if not data:
                self.close()
                return
            self._callback(data)

    def on_error(self, exc: ta.Optional[BaseException] = None) -> None:
        if not isinstance(exc, OSError):
            super().on_error(exc)
        self.close()
