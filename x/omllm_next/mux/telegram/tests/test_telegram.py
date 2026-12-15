import asyncio
import time

from omcore.formats.json import all as json
from omcore.http import asgi

from ...drivers.factory import StandardDriverFactory
from ...hub.hub import MuxHub
from ...server.serving import MuxHttpServer
from ...server.serving import bind_mux_server_socket
from ...server.serving import get_mux_server_socket_address
from ...types.states import SessionState
from ..bridge import TelegramBridgeConfig
from ..bridge import TelegramMuxBridge
from ..client import FakeTelegramApiClient
from ..client import HttpTelegramApiClient
from ..formatting import split_telegram_text
from ..protocol import TgCallbackQuery
from ..protocol import TgChat
from ..protocol import TgInlineKeyboardButton
from ..protocol import TgInlineKeyboardMarkup
from ..protocol import TgMessage
from ..protocol import TgUpdate
from ..protocol import TgUser


##


async def _wait_for(pred, timeout_s: float = 10.) -> None:
    deadline = time.monotonic() + timeout_s
    while not pred():
        if time.monotonic() > deadline:
            raise TimeoutError('Condition timed out')
        await asyncio.sleep(0.03)


def test_telegram_bridge_end_to_end_commands_reply_routing_and_inline_approvals(tmp_path):
    async def run():
        hub = MuxHub(driver_factory=StandardDriverFactory())
        tg = FakeTelegramApiClient()
        bridge = TelegramMuxBridge(
            hub=hub,
            client=tg,
            config=TelegramBridgeConfig(
                allowed_chat_ids=(1001,),
                allowed_user_ids=(42,),
                notify_chat_id=1001,
                default_cwd=str(tmp_path),
                poll_timeout_s=1,
            ),
        )

        await bridge.start()
        try:
            # Unauthorized user/chat is silently ignored
            tg.push_user_text(chat_id=9999, user_id=42, text='/sessions')
            tg.push_user_text(chat_id=1001, user_id=777, text='/sessions')
            await asyncio.sleep(0.1)
            assert len(tg.sent_messages) == 0

            # Launch two harnesses remotely via Telegram /new
            tg.push_user_text(chat_id=1001, user_id=42, text='/new fake-claude-acp claude-tg')
            await _wait_for(lambda: len(hub.list_sessions()) == 1)

            tg.push_user_text(chat_id=1001, user_id=42, text='/new fake-codex-acp codex-tg')
            await _wait_for(lambda: len(hub.list_sessions()) == 2)

            # /sessions lists both
            before = len(tg.sent_messages)
            tg.push_user_text(chat_id=1001, user_id=42, text='/sessions')
            await _wait_for(lambda: len(tg.sent_messages) > before)
            assert 'claude-tg' in tg.sent_messages[-1].text
            assert 'codex-tg' in tg.sent_messages[-1].text

            # Target claude-tg explicitly with @claude-tg while codex-tg is active!
            tg.push_user_text(chat_id=1001, user_id=42, text='@claude-tg edit auth token verification')
            await _wait_for(lambda: any('hmac.compare_digest' in m.text for m in tg.sent_messages))

            # Find the Telegram notification message ID for claude-tg and REPLY directly to it!
            notif_msg = next(m for m in tg.sent_messages if 'hmac.compare_digest' in m.text)
            tg.push_user_text(
                chat_id=1001,
                user_id=42,
                text='please run pytest with approve',
                reply_to_message_id=notif_msg.message_id,
            )

            # Wait for Telegram inline-keyboard approval card!
            await _wait_for(
                lambda: any(m.reply_markup is not None for m in tg.sent_messages),
            )
            perm_msg = next(m for m in tg.sent_messages if m.reply_markup is not None)
            assert perm_msg.reply_markup is not None
            allow_btn = perm_msg.reply_markup.inline_keyboard[0][0]

            # Click inline Allow button via TgCallbackQuery!
            tg.push_update(TgUpdate(
                update_id=999,
                callback_query=TgCallbackQuery(
                    id='cb-1',
                    from_user=TgUser(id=42, username='tester'),
                    data=allow_btn.callback_data,
                    message=TgMessage(message_id=perm_msg.message_id, chat=TgChat(id=1001)),
                ),
            ))

            await _wait_for(lambda: len(tg.edited_messages) >= 1)
            await _wait_for(lambda: any('12 passed' in m.text for m in tg.sent_messages))
            assert hub.get_session('claude-tg').summary.state == SessionState.IDLE
            assert any(cb_id == 'cb-1' for cb_id, _ in tg.answered_callbacks)

            # Check /tail command
            before_tail = len(tg.sent_messages)
            tg.push_user_text(chat_id=1001, user_id=42, text='/tail claude-tg')
            await _wait_for(lambda: len(tg.sent_messages) > before_tail)
            assert 'Tail: claude-tg' in tg.sent_messages[-1].text

        finally:
            await bridge.stop()
            await hub.aclose()

    asyncio.run(run())


def test_split_telegram_text():
    long_text = '\n'.join(f'line {i} ' + ('x' * 60) for i in range(100))
    chunks = split_telegram_text(long_text, limit=500)
    assert len(chunks) > 5
    assert all(len(c) <= 500 for c in chunks)


def test_http_telegram_api_client_wire_roundtrip():
    async def run():
        seen_calls: list[tuple[str, dict]] = []

        async def mock_tg_asgi(scope, recv, send):
            if scope['type'] == 'lifespan':
                await asgi.stub_lifespan(scope, recv, send)
                return
            raw_body = await asgi.read_body(recv)
            payload = json.loads(raw_body.decode('utf-8')) if raw_body else {}
            path = scope['path']
            method = path.rsplit('/', 1)[-1]
            seen_calls.append((method, payload))

            if method == 'getMe':
                res = {'ok': True, 'result': {'id': 7, 'is_bot': True, 'username': 'muxbot'}}
            elif method == 'sendMessage':
                res = {
                    'ok': True,
                    'result': {
                        'message_id': 55,
                        'chat': {'id': payload['chat_id'], 'type': 'private'},
                        'text': payload['text'],
                    },
                }
            elif method == 'getUpdates':
                res = {
                    'ok': True,
                    'result': [
                        {
                            'update_id': 12,
                            'message': {
                                'message_id': 88,
                                'chat': {'id': 1001, 'type': 'private'},
                                'from': {'id': 42, 'username': 'alice'},
                                'text': '/sessions',
                            },
                        },
                    ],
                }
            else:
                res = {'ok': True, 'result': True}

            await asgi.send_response(
                send,
                200,
                content_type=b'application/json',
                body=json.dumps_compact(res).encode('utf-8'),
            )

        sock = bind_mux_server_socket('127.0.0.1', 0)
        addr = get_mux_server_socket_address(sock)
        srv = MuxHttpServer(app=mock_tg_asgi, sock=sock)
        await srv.start()
        try:
            client = HttpTelegramApiClient('12345:FAKE_BOT_TOK', base_url=addr.url)
            me = await client.get_me()
            assert me.username == 'muxbot'

            sent = await client.send_message(
                1001,
                '<b>Approval</b>',
                reply_markup=TgInlineKeyboardMarkup(
                    inline_keyboard=[[TgInlineKeyboardButton(text='Allow', callback_data='p:1:0')]],
                ),
            )
            assert sent.message_id == 55

            updates = await client.get_updates(offset=1, timeout_s=1)
            assert len(updates) == 1
            assert updates[0].message is not None
            assert updates[0].message.text == '/sessions'
            assert [m for m, _ in seen_calls] == ['getMe', 'sendMessage', 'getUpdates']
        finally:
            await srv.stop()

    asyncio.run(run())
