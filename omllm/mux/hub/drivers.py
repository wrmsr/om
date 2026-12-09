import abc
import typing as ta

from omcore import lang

from ..types.messages import PermissionDecision
from ..types.messages import PermissionRequest
from ..types.messages import PlanStep
from ..types.messages import TokenUsage
from ..types.messages import ToolCallRecord
from ..types.screen import ScreenSnapshot
from ..types.specs import SessionSpec
from ..types.states import SessionState
from ..types.states import TurnSource


##


class DriverCallbacks(lang.Abstract):
    """Sink passed by `MuxSession` to a `SessionDriver` for emitting normalized session updates."""

    @abc.abstractmethod
    def on_state_changed(
            self,
            state: SessionState,
            *,
            error: str | None = None,
            attach_command: ta.Sequence[str] | None = None,
    ) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def on_user_message(
            self,
            text: str,
            *,
            source: TurnSource = 'external',
    ) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def on_turn_start(self, *, turn_id: str | None = None) -> str:
        raise NotImplementedError

    @abc.abstractmethod
    def on_assistant_delta(
            self,
            text: str,
            *,
            item_id: str | None = None,
    ) -> str:
        raise NotImplementedError

    @abc.abstractmethod
    def on_assistant_complete(
            self,
            text: str,
            *,
            item_id: str | None = None,
    ) -> str:
        raise NotImplementedError

    @abc.abstractmethod
    def on_thought_delta(
            self,
            text: str,
            *,
            item_id: str | None = None,
    ) -> str:
        raise NotImplementedError

    @abc.abstractmethod
    def on_tool_call(self, record: ToolCallRecord) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def on_plan_update(self, steps: ta.Sequence[PlanStep]) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def on_permission_request(self, request: PermissionRequest) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def on_permission_resolved(
            self,
            permission_id: str,
            decision: PermissionDecision,
    ) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def on_usage_update(
            self,
            usage: TokenUsage,
            *,
            cumulative: bool = False,
    ) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def on_screen_update(self, snapshot: ScreenSnapshot) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def on_turn_end(
            self,
            *,
            turn_id: str | None = None,
            stop_reason: str = 'end_turn',
            final_text: str | None = None,
            error: str | None = None,
    ) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def on_notice(
            self,
            text: str,
            *,
            level: ta.Literal['info', 'warning', 'error'] = 'info',
    ) -> None:
        raise NotImplementedError


class SessionDriver(lang.Abstract):
    """Drives one persistent harness process without restarting it between user prompts."""

    @abc.abstractmethod
    def start(self) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def send_prompt(self, text: str) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def cancel(self) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def respond_permission(
            self,
            permission_id: str,
            decision: PermissionDecision,
    ) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def send_raw_input(self, data: str) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def resize(self, rows: int, cols: int) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def get_screen(self) -> ScreenSnapshot | None:
        raise NotImplementedError

    @abc.abstractmethod
    def get_attach_command(self) -> ta.Sequence[str] | None:
        raise NotImplementedError

    @abc.abstractmethod
    def stop(self) -> ta.Awaitable[None]:
        raise NotImplementedError


class DriverFactory(lang.Abstract):
    """Creates a concrete `SessionDriver` for a given `SessionSpec`."""

    @abc.abstractmethod
    def create(
            self,
            session_id: str,
            spec: SessionSpec,
            callbacks: DriverCallbacks,
    ) -> SessionDriver:
        raise NotImplementedError
