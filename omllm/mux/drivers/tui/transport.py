import abc
import typing as ta

from omcore import dataclasses as dc
from omcore import lang


##


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class CapturedPane(lang.Final):
    """Point-in-time capture returned by transports like tmux that manage their own virtual terminal."""

    ansi_screen: str
    plain_history_lines: ta.Sequence[str]
    cursor_row: int = 0
    cursor_col: int = 0
    in_alt_screen: bool = False
    title: str | None = None
    dead: bool = False
    exit_code: int | None = None


class TuiTransport(lang.Abstract):
    """Low-level interactive terminal transport (`TmuxTuiTransport` or `PtyTuiTransport`)."""

    @property
    @abc.abstractmethod
    def streams_raw_bytes(self) -> bool:
        """True if `on_output` delivers a live byte stream; False if `capture_pane()` must be polled."""

        raise NotImplementedError

    @abc.abstractmethod
    def start(
            self,
            *,
            on_output: ta.Callable[[bytes], None],
            on_exit: ta.Callable[[int | None], None],
    ) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def send_bytes(self, data: bytes) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def send_text(self, text: str, *, bracketed_paste: bool = False) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def send_enter(self) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def send_interrupt(self) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def resize(self, rows: int, cols: int) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def capture_pane(self) -> ta.Awaitable[CapturedPane | None]:
        raise NotImplementedError

    @abc.abstractmethod
    def attach_command(self) -> ta.Sequence[str] | None:
        raise NotImplementedError

    @abc.abstractmethod
    def stop(self) -> ta.Awaitable[None]:
        raise NotImplementedError
