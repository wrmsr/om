import asyncio
import os.path

import pytest

from ...drivers.factory import StandardDriverFactory
from ...hub.hub import MuxHub
from ...server.api import MuxApiHandlers
from ...server.app import MuxHttpApp
from ...server.security import MuxAuthToken
from ...server.security import MuxRequestGuard
from ...server.security import build_allowed_hosts
from ...server.serving import MuxHttpServer
from ...server.serving import bind_mux_server_socket
from ...server.serving import get_mux_server_socket_address
from ..static import MuxWebStaticHandler
from .marionette import ENTER_KEY
from .marionette import find_firefox
from .marionette import headless_firefox


##


@pytest.mark.slow
@pytest.mark.skipif(find_firefox() is None, reason='firefox not installed')
def test_web_ui_multi_session_end_to_end(tmp_path):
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
        static = MuxWebStaticHandler(token=tok, no_auth=False)
        app = MuxHttpApp(api=api, guard=guard, static_handler=static)
        srv = MuxHttpServer(app=app, sock=sock)

        await srv.start()
        try:
            # Start 3 simultaneous sessions: Claude ACP, Codex PTY+JSONL, Blackbox PTY
            await hub.create_from_preset('fake-claude-acp', name='claude-auth', cwd=str(tmp_path))
            await hub.create_from_preset('fake-codex-pty', name='codex-tests', cwd=str(tmp_path))
            await hub.create_from_preset('fake-blackbox-pty', name='blackbox-exp', cwd=str(tmp_path))

            # Trigger an approval prompt on codex-tests so attention strip & badge render too
            await hub.send_prompt('codex-tests', 'approve run tests', source='telegram')

            url = f'{addr.url}/?token={tok.value}'
            screenshot_path = os.path.join(str(tmp_path), 'mux_web.png')

            def drive_browser():
                with headless_firefox(width=1280, height=860) as m:
                    m.navigate(url)
                    # Wait for SSE live connection and all 3 sessions rendered in sidebar
                    m.wait_js('return document.querySelectorAll(".session-card").length === 3')
                    m.wait_js('return document.getElementById("conn-pill").dataset.state === "live"')

                    # Send a diff-producing prompt to claude-auth via the composer!
                    m.send_keys('.composer-input', 'fix and edit auth token verification' + ENTER_KEY)
                    m.wait_js(
                        'return document.getElementById("transcript").innerText.includes("hmac.compare_digest")',
                    )
                    # Wait for the attention strip from codex-tests pending approval
                    m.wait_js('return !document.getElementById("attention-strip").classList.contains("hidden")')

                    m.screenshot(screenshot_path)

                    # Approve codex-tests directly from the attention strip Allow button!
                    m.click('#attention-strip .btn-primary')
                    m.wait_js('return document.getElementById("attention-strip").classList.contains("hidden")')

                    # Switch to blackbox-exp and verify live Terminal Split view works!
                    m.click('.session-card:nth-child(3)')
                    m.wait_js('return document.querySelector(".ws-title").textContent === "blackbox-exp"')
                    m.click('.segmented button:nth-child(2)')
                    m.wait_js('return document.querySelector(".term-grid").innerText.includes("blackbox>")')

            await asyncio.to_thread(drive_browser)
            assert os.path.exists(screenshot_path) and os.path.getsize(screenshot_path) > 5000

        finally:
            await srv.stop()
            await hub.aclose()

    asyncio.run(run())
