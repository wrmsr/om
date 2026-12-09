import asyncio
import contextlib

import pytest

from ...drivers.factory import StandardDriverFactory
from ...hub.hub import MuxHub
from ...types.errors import MuxError
from ...types.events import AssistantDeltaMuxEvent
from ...types.events import TurnEndMuxEvent
from ...types.states import SessionState
from ..api import MuxApiHandlers
from ..app import MuxHttpApp
from ..client import MuxHttpClient
from ..security import MuxAuthToken
from ..security import MuxRequestGuard
from ..security import build_allowed_hosts
from ..serving import MuxHttpServer
from ..serving import bind_mux_server_socket
from ..serving import get_mux_server_socket_address


##


def test_http_server_rest_sse_and_auth(tmp_path):
    async def run():
        hub = MuxHub(driver_factory=StandardDriverFactory())
        sock = bind_mux_server_socket('127.0.0.1', 0)
        addr = get_mux_server_socket_address(sock)
        tok = MuxAuthToken.generate()
        guard = MuxRequestGuard(
            token=tok,
            allowed_hosts=build_allowed_hosts(addr.host, addr.port),
            no_auth=False,
        )
        api = MuxApiHandlers(hub, default_cwd=str(tmp_path), auth_required=True)
        app = MuxHttpApp(api=api, guard=guard)
        srv = MuxHttpServer(app=app, sock=sock)

        await srv.start()
        try:
            # Unauthenticated client gets 403
            bad_client = MuxHttpClient(addr.url, token=tok.value + '-bad')
            with pytest.raises(MuxError, match='HTTP 403'):
                await bad_client.get_state()

            client = MuxHttpClient(addr.url, token=tok.value)
            state0 = await client.get_state()
            assert len(state0.sessions) == 0
            assert len(state0.presets) > 0

            # Start SSE stream in background
            received = []
            turn_done = asyncio.Event()

            async def consume_sse():
                async for env in client.stream_events(after=0):
                    received.append(env)
                    if isinstance(env.event, TurnEndMuxEvent):
                        turn_done.set()
                        return

            sse_task = asyncio.create_task(consume_sse())
            await asyncio.sleep(0.05)

            created = await client.create_session(
                preset='fake-claude-acp',
                name='web-claude',
                cwd=str(tmp_path),
            )
            assert created.state == SessionState.IDLE

            await client.send_prompt('web-claude', 'edit auth token handling', source='web')
            await asyncio.wait_for(turn_done.wait(), timeout=10.)
            await asyncio.wait_for(sse_task, timeout=2.)

            assert any(isinstance(e.event, AssistantDeltaMuxEvent) for e in received)

            detail = await client.get_session('web-claude')
            assert detail.summary.state == SessionState.IDLE
            assert any(it.kind == 'assistant' and 'hmac.compare_digest' in it.text for it in detail.items)

            await client.remove_session('web-claude')
            assert len((await client.get_state()).sessions) == 0

        finally:
            await srv.stop()
            await hub.aclose()
            with contextlib.suppress(Exception):
                pass

    asyncio.run(run())
