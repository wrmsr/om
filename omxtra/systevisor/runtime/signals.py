# @om-lite
# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import os
import signal
import typing as ta

from omcore.io.fdio.handlers import FdioHandler


##


_SIGNALS_DEFAULT_SIGNALS = (
    signal.SIGCHLD,
    signal.SIGTERM,
    signal.SIGINT,
    signal.SIGHUP,
    signal.SIGQUIT,
    signal.SIGUSR1,
    signal.SIGUSR2,
)


def _signals_python_handler(signal_number: int, frame: ta.Any) -> None:
    pass


@dc.dataclass(frozen=True)
class ReceivedSignal:
    signal_number: int


class SignalFdioHandler(FdioHandler):
    def __init__(
            self,
            callback: ta.Callable[[ReceivedSignal], None],
            signal_numbers: ta.Iterable[int] = (),
    ) -> None:
        super().__init__()

        self._callback = callback
        self._signal_numbers = tuple(dict.fromkeys((*_SIGNALS_DEFAULT_SIGNALS, *signal_numbers)))
        self._read_fd, self._write_fd = os.pipe()
        os.set_blocking(self._read_fd, False)
        os.set_blocking(self._write_fd, False)
        os.set_inheritable(self._read_fd, False)
        os.set_inheritable(self._write_fd, False)
        self._previous_handlers: ta.Dict[int, ta.Any] = {}
        self._previous_wakeup_fd: ta.Optional[int] = None
        self._installed = False
        self._closed = False

    def fd(self) -> int:
        return self._read_fd

    @property
    def closed(self) -> bool:
        return self._closed

    def install(self) -> None:
        if self._closed:
            raise RuntimeError('signal handler is closed')
        if self._installed:
            raise RuntimeError('signal handler is already installed')
        previous_wakeup_fd = signal.set_wakeup_fd(self._write_fd, warn_on_full_buffer=False)
        try:
            for signal_number in self._signal_numbers:
                self._previous_handlers[signal_number] = signal.getsignal(signal_number)
                signal.signal(signal_number, _signals_python_handler)
        except BaseException:  # noqa: BLE001
            for signal_number, previous_handler in self._previous_handlers.items():
                signal.signal(signal_number, previous_handler)
            self._previous_handlers.clear()
            signal.set_wakeup_fd(previous_wakeup_fd)
            raise
        self._previous_wakeup_fd = previous_wakeup_fd
        self._installed = True

    def reconfigure(self, signal_numbers: ta.Iterable[int]) -> None:
        configured = tuple(dict.fromkeys((*_SIGNALS_DEFAULT_SIGNALS, *signal_numbers)))
        if not self._installed:
            self._signal_numbers = configured
            return
        previous_numbers = set(self._signal_numbers)
        configured_numbers = set(configured)
        installed: ta.List[int] = []
        try:
            for signal_number in configured_numbers - previous_numbers:
                self._previous_handlers[signal_number] = signal.getsignal(signal_number)
                signal.signal(signal_number, _signals_python_handler)
                installed.append(signal_number)
        except BaseException:  # noqa: BLE001
            for signal_number in installed:
                signal.signal(signal_number, self._previous_handlers.pop(signal_number))
            raise
        for signal_number in previous_numbers - configured_numbers:
            signal.signal(signal_number, self._previous_handlers.pop(signal_number))
        self._signal_numbers = configured

    def readable(self) -> bool:
        return self._installed and not self._closed

    def on_readable(self) -> None:
        burst = bytearray()
        while not self._closed:
            try:
                data = os.read(self._read_fd, 4096)
            except BlockingIOError:
                break
            if not data:
                break
            burst.extend(data)
        # Coalesce duplicate signal numbers in a single burst (e.g. storm of SIGCHLD) while preserving first-seen order.
        for signal_number in dict.fromkeys(burst):
            if self._closed:
                return
            self._callback(ReceivedSignal(signal_number))

    def close(self) -> None:
        if self._closed:
            return
        if self._installed:
            for signal_number, previous_handler in self._previous_handlers.items():
                signal.signal(signal_number, previous_handler)
            previous_wakeup_fd = self._previous_wakeup_fd
            if previous_wakeup_fd is None:
                raise RuntimeError('installed signal handler lost its previous wakeup fd')
            signal.set_wakeup_fd(previous_wakeup_fd)
            self._previous_handlers.clear()
            self._previous_wakeup_fd = None
            self._installed = False
        os.close(self._read_fd)
        os.close(self._write_fd)
        self._closed = True
