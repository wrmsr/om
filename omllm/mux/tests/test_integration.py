import asyncio
import os.path
import time

from omcore import inject as inj

from ..hub.hub import MuxHub
from ..hub.inject import HubConfig
from ..inject import MuxAppConfig
from ..inject import bind_mux
from ..server.client import MuxHttpClient
from ..server.inject import ServerConfig
from ..server.security import MuxAuthToken
from ..server.serving import MuxHttpServer
from ..server.serving import MuxServerAddress
from ..telegram.bridge import TelegramBridgeConfig
from ..telegram.bridge import TelegramMuxBridge
from ..telegram.client import FakeTelegramApiClient
from ..tui.app import MuxTuiApp
from ..tui.backend import RemoteHttpTuiBackend
from ..types.states import SessionState


##


async def _wait_until(pred, *, timeout_s: float = 10.) -> None:
    deadline = time.monotonic() + timeout_s
    while not pred():
        if time.monotonic() > deadline:
            raise TimeoutError('Condition did not become true in time')
        await asyncio.sleep(0.03)


def test_full_multiplexer_stack_di_web_remote_tui_and_telegram(tmp_path):
    """
    End-to-end test proving all three peer frontends (HTTP/Web API, Remote TUI attached over HTTP/SSE, and Telegram
    bridge) concurrently drive multiple live harnesses (Claude ACP + Blackbox PTY) wired through `omcore.inject`.
    """

    async def run():
        cfg = MuxAppConfig(
            hub=HubConfig(store_dir=os.path.join(str(tmp_path), 'store')),
            server=ServerConfig(
                host='127.0.0.1',
                port=0,
                no_auth=False,
                default_cwd=str(tmp_path),
            ),
            enable_web=True,
        )

        async with inj.create_asyncio_managed_injector(bind_mux(cfg)) as injector:
            hub = await injector[MuxHub]
            srv = await injector[MuxHttpServer]
            addr = await injector[MuxServerAddress]
            tok = await injector[MuxAuthToken]

            tg_client = FakeTelegramApiClient()
            tg_bridge = TelegramMuxBridge(
                hub=hub,
                client=tg_client,
                config=TelegramBridgeConfig(
                    allowed_chat_ids=(500,),
                    allowed_user_ids=(7,),
                    notify_chat_id=500,
                    default_cwd=str(tmp_path),
                    poll_timeout_s=1,
                ),
            )

            await srv.start()
            await tg_bridge.start()

            remote_client = MuxHttpClient(addr.url, token=tok.value)
            tui_backend = RemoteHttpTuiBackend(remote_client, default_cwd=str(tmp_path))
            tui_app = MuxTuiApp(tui_backend)

            stop_pump = None
            try:
                # 1. Create two simultaneous sessions through the HTTP API (Web UI path)
                s1 = await remote_client.create_session(
                    preset='fake-claude-acp',
                    name='claude-core',
                    cwd=str(tmp_path),
                )
                s2 = await remote_client.create_session(
                    preset='fake-blackbox-pty',
                    name='blackbox-ui',
                    cwd=str(tmp_path),
                )
                assert s1.state == SessionState.IDLE
                assert s2.state == SessionState.IDLE

                # 2. Attach Remote TUI over HTTP + SSE to the running server
                await tui_app.refresh_initial()
                stop_pump = await tui_backend.start_event_pump(
                    after=tui_app.state.last_seq,
                    on_event=tui_app.on_event_envelope,
                )

                # 3. Drive `claude-core` from Telegram while driving `blackbox-ui` from Remote TUI!
                tg_client.push_user_text(chat_id=500, user_id=7, text='@claude-core edit auth token check')
                await tui_backend.send_prompt(s2.session_id, 'inspect blackbox memory')

                # Verify Telegram received the summarized completion from claude-core
                await _wait_until(lambda: any('hmac.compare_digest' in m.text for m in tg_client.sent_messages))

                # Verify Remote TUI received BOTH sessions' live updates over SSE!
                def _tui_has_patch() -> bool:
                    rec = tui_app.state.selected_record()
                    return rec is not None and any(
                        it.kind == 'assistant' and 'hmac.compare_digest' in it.text
                        for it in rec.items
                    )

                await _wait_until(_tui_has_patch)
                await _wait_until(
                    lambda: any(
                        it.kind == 'assistant' and 'inspect blackbox memory' in it.text
                        for it in hub.get_session('blackbox-ui').items
                    ),
                )

                # Verify Remote TUI renders the Telegram-sourced user prompt cleanly!
                frame_text = '\n'.join(ln.text for ln in tui_app.render(120, 34).lines)
                assert 'claude-core' in frame_text
                assert 'blackbox-ui' in frame_text
                assert '[telegram]' in frame_text
                assert 'hmac.compare_digest' in frame_text

            finally:
                if stop_pump is not None:
                    await stop_pump()
                await tg_bridge.stop()
                await srv.stop()
                await hub.aclose()

    asyncio.run(run())
