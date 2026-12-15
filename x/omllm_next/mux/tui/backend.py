import abc
import asyncio
import contextlib
import typing as ta

from omcore import lang
from omcore.logs import all as logs

from ..hub.hub import HubSnapshot
from ..hub.hub import MuxHub
from ..server.client import MuxHttpClient
from ..types.events import MuxEventEnvelope
from ..types.messages import PermissionDecision
from ..types.messages import SessionDetail
from ..types.messages import SessionSummary


log = logs.get_module_logger(globals())


##


class TuiBackend(lang.Abstract):
    """
    Async data/control seam for `omllm.mux.tui`.

    Implemented both directly against an in-process `MuxHub` (`DirectHubTuiBackend`) and remotely over HTTP/SSE
    (`RemoteHttpTuiBackend`) so the TUI can attach to a running daemon just like `tmux attach`.
    """

    @abc.abstractmethod
    def get_state(self) -> ta.Awaitable[HubSnapshot]:
        raise NotImplementedError

    @abc.abstractmethod
    def get_session(self, session_id: str) -> ta.Awaitable[SessionDetail]:
        raise NotImplementedError

    @abc.abstractmethod
    def create_session(
            self,
            *,
            preset: str,
            name: str | None = None,
            cwd: str | None = None,
    ) -> ta.Awaitable[SessionSummary]:
        raise NotImplementedError

    @abc.abstractmethod
    def send_prompt(self, session_id: str, text: str) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def cancel_session(self, session_id: str) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def respond_permission(
            self,
            session_id: str,
            permission_id: str,
            decision: PermissionDecision,
    ) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def send_raw_input(self, session_id: str, data: str) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def stop_session(self, session_id: str) -> ta.Awaitable[SessionSummary]:
        raise NotImplementedError

    @abc.abstractmethod
    def remove_session(self, session_id: str) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def start_event_pump(
            self,
            *,
            after: int,
            on_event: ta.Callable[[MuxEventEnvelope], None],
    ) -> ta.Awaitable[ta.Callable[[], ta.Awaitable[None]]]:
        raise NotImplementedError


class DirectHubTuiBackend(TuiBackend):
    def __init__(self, hub: MuxHub, *, default_cwd: str = '.') -> None:
        super().__init__()

        self._hub = hub
        self._default_cwd = default_cwd

    async def get_state(self) -> HubSnapshot:
        return self._hub.snapshot()

    async def get_session(self, session_id: str) -> SessionDetail:
        return self._hub.get_session(session_id)

    async def create_session(
            self,
            *,
            preset: str,
            name: str | None = None,
            cwd: str | None = None,
    ) -> SessionSummary:
        return await self._hub.create_from_preset(
            preset,
            name=name,
            cwd=cwd or self._default_cwd,
        )

    async def send_prompt(self, session_id: str, text: str) -> None:
        await self._hub.send_prompt(session_id, text, source='tui')

    async def cancel_session(self, session_id: str) -> None:
        await self._hub.cancel_session(session_id)

    async def respond_permission(
            self,
            session_id: str,
            permission_id: str,
            decision: PermissionDecision,
    ) -> None:
        await self._hub.respond_permission(session_id, permission_id, decision)

    async def send_raw_input(self, session_id: str, data: str) -> None:
        await self._hub.send_raw_input(session_id, data)

    async def stop_session(self, session_id: str) -> SessionSummary:
        return await self._hub.stop_session(session_id)

    async def remove_session(self, session_id: str) -> None:
        await self._hub.remove_session(session_id)

    async def start_event_pump(
            self,
            *,
            after: int,
            on_event: ta.Callable[[MuxEventEnvelope], None],
    ) -> ta.Callable[[], ta.Awaitable[None]]:
        for env in self._hub.event_log.since(after):
            on_event(env)
        unsub = self._hub.subscribe(on_event)

        async def stop() -> None:
            unsub()

        return stop


class RemoteHttpTuiBackend(TuiBackend):
    def __init__(self, client: MuxHttpClient, *, default_cwd: str | None = None) -> None:
        super().__init__()

        self._client = client
        self._default_cwd = default_cwd

    async def get_state(self) -> HubSnapshot:
        return await self._client.get_state()

    async def get_session(self, session_id: str) -> SessionDetail:
        return await self._client.get_session(session_id)

    async def create_session(
            self,
            *,
            preset: str,
            name: str | None = None,
            cwd: str | None = None,
    ) -> SessionSummary:
        return await self._client.create_session(
            preset=preset,
            name=name,
            cwd=cwd or self._default_cwd,
        )

    async def send_prompt(self, session_id: str, text: str) -> None:
        await self._client.send_prompt(session_id, text, source='tui')

    async def cancel_session(self, session_id: str) -> None:
        await self._client.cancel_session(session_id)

    async def respond_permission(
            self,
            session_id: str,
            permission_id: str,
            decision: PermissionDecision,
    ) -> None:
        await self._client.respond_permission(session_id, permission_id, decision)

    async def send_raw_input(self, session_id: str, data: str) -> None:
        await self._client.send_raw_input(session_id, data)

    async def stop_session(self, session_id: str) -> SessionSummary:
        return await self._client.stop_session(session_id)

    async def remove_session(self, session_id: str) -> None:
        await self._client.remove_session(session_id)

    async def start_event_pump(
            self,
            *,
            after: int,
            on_event: ta.Callable[[MuxEventEnvelope], None],
    ) -> ta.Callable[[], ta.Awaitable[None]]:
        cursor = after

        async def _pump() -> None:
            nonlocal cursor
            backoff = 0.5
            while True:
                try:
                    async for env in self._client.stream_events(after=cursor):
                        cursor = max(cursor, env.seq)
                        on_event(env)
                        backoff = 0.5
                except asyncio.CancelledError:
                    return
                except Exception as e:  # noqa: BLE001
                    log.debug('Remote TUI SSE stream interrupted, reconnecting: %r', e)
                    await asyncio.sleep(backoff)
                    backoff = min(5., backoff * 2)

        task = asyncio.create_task(_pump())

        async def stop() -> None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

        return stop
