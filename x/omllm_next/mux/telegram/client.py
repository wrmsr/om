"""
Zero-dependency async Telegram Bot API client built on `omcore.http.AsyncHttpClient`, plus an in-memory
`FakeTelegramApiClient` for deterministic offline testing.
"""
import abc
import asyncio
import typing as ta

from omcore import check
from omcore import dataclasses as dc
from omcore import lang
from omcore.formats.json import all as json
from omcore.http import all as http

from ..types.errors import TelegramError
from .formatting import split_telegram_text
from .protocol import TgBotCommand
from .protocol import TgChat
from .protocol import TgInlineKeyboardMarkup
from .protocol import TgMessage
from .protocol import TgUpdate
from .protocol import TgUser
from .protocol import parse_tg_message
from .protocol import parse_tg_update
from .protocol import parse_tg_user


##


class TelegramApiClient(lang.Abstract):
    @abc.abstractmethod
    def get_me(self) -> ta.Awaitable[TgUser]:
        raise NotImplementedError

    @abc.abstractmethod
    def get_updates(
            self,
            *,
            offset: int | None = None,
            timeout_s: int = 25,
            limit: int = 50,
    ) -> ta.Awaitable[list[TgUpdate]]:
        raise NotImplementedError

    @abc.abstractmethod
    def send_message(
            self,
            chat_id: int,
            text: str,
            *,
            parse_mode: str | None = 'HTML',
            reply_to_message_id: int | None = None,
            reply_markup: TgInlineKeyboardMarkup | None = None,
    ) -> ta.Awaitable[TgMessage]:
        raise NotImplementedError

    @abc.abstractmethod
    def edit_message_text(
            self,
            chat_id: int,
            message_id: int,
            text: str,
            *,
            parse_mode: str | None = 'HTML',
            reply_markup: TgInlineKeyboardMarkup | None = None,
    ) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def answer_callback_query(
            self,
            callback_query_id: str,
            *,
            text: str | None = None,
            show_alert: bool = False,
    ) -> ta.Awaitable[None]:
        raise NotImplementedError

    @abc.abstractmethod
    def set_my_commands(
            self,
            commands: ta.Sequence[TgBotCommand],
    ) -> ta.Awaitable[None]:
        raise NotImplementedError


class HttpTelegramApiClient(TelegramApiClient):
    """Real Telegram Bot API client over `omcore.http` (no external Telegram library)."""

    DEFAULT_BASE_URL = 'https://api.telegram.org'

    def __init__(
            self,
            token: str,
            *,
            base_url: str = DEFAULT_BASE_URL,
            http_client: http.AsyncHttpClient | None = None,
            default_timeout_s: float = 40.,
    ) -> None:
        super().__init__()

        self._token = check.non_empty_str(token)
        self._base_url = base_url.rstrip('/')
        self._http = http_client if http_client is not None else http.async_client()
        self._default_timeout_s = default_timeout_s

    async def _call(
            self,
            method: str,
            payload: ta.Mapping[str, ta.Any] | None = None,
            *,
            timeout_s: float | None = None,
    ) -> ta.Any:
        url = f'{self._base_url}/bot{self._token}/{method}'
        data = json.dumps_compact(payload or {}).encode('utf-8')
        req = http.HttpClientRequest(
            url,
            method='POST',
            headers={'content-type': 'application/json'},
            data=data,
            timeout_s=timeout_s if timeout_s is not None else self._default_timeout_s,
        )
        try:
            resp = await self._http.request(req)
        except Exception as e:  # noqa: BLE001
            # Never leak bot token in transport error messages.
            sanitized = str(e).replace(self._token, '<redacted>')
            raise TelegramError(f'Telegram HTTP error on {method}: {sanitized}') from None

        raw = (resp.data or b'').decode('utf-8', errors='replace')
        try:
            parsed = json.loads(raw)
        except Exception as e:
            raise TelegramError(f'Telegram invalid JSON on {method} (HTTP {resp.status}): {raw[:200]}') from e

        if not isinstance(parsed, dict) or not parsed.get('ok'):
            desc = parsed.get('description', raw[:200]) if isinstance(parsed, dict) else raw[:200]
            params = parsed.get('parameters') if isinstance(parsed, dict) else None
            retry_after = params.get('retry_after') if isinstance(params, dict) else None
            if resp.status == 429 and isinstance(retry_after, (int, float)):
                await asyncio.sleep(min(float(retry_after), 30.))
            raise TelegramError(f'Telegram API error on {method} (HTTP {resp.status}): {desc}')

        return parsed.get('result')

    async def get_me(self) -> TgUser:
        res = await self._call('getMe')
        return parse_tg_user(check.isinstance(res, dict))

    async def get_updates(
            self,
            *,
            offset: int | None = None,
            timeout_s: int = 25,
            limit: int = 50,
    ) -> list[TgUpdate]:
        payload: dict[str, ta.Any] = {
            'timeout': timeout_s,
            'limit': limit,
            'allowed_updates': ['message', 'callback_query'],
        }
        if offset is not None:
            payload['offset'] = offset
        res = await self._call('getUpdates', payload, timeout_s=float(timeout_s) + 15.)
        if not isinstance(res, list):
            return []
        return [parse_tg_update(item) for item in res if isinstance(item, dict)]

    async def send_message(
            self,
            chat_id: int,
            text: str,
            *,
            parse_mode: str | None = 'HTML',
            reply_to_message_id: int | None = None,
            reply_markup: TgInlineKeyboardMarkup | None = None,
    ) -> TgMessage:
        chunks = split_telegram_text(text)
        last_msg: TgMessage | None = None
        for idx, chunk in enumerate(chunks):
            is_last = idx == len(chunks) - 1
            payload: dict[str, ta.Any] = {
                'chat_id': chat_id,
                'text': chunk,
            }
            if parse_mode:
                payload['parse_mode'] = parse_mode
            if idx == 0 and reply_to_message_id is not None:
                payload['reply_to_message_id'] = reply_to_message_id
            if is_last and reply_markup is not None:
                payload['reply_markup'] = reply_markup.to_dict()
            res = await self._call('sendMessage', payload)
            last_msg = parse_tg_message(check.isinstance(res, dict))
        return check.not_none(last_msg)

    async def edit_message_text(
            self,
            chat_id: int,
            message_id: int,
            text: str,
            *,
            parse_mode: str | None = 'HTML',
            reply_markup: TgInlineKeyboardMarkup | None = None,
    ) -> None:
        payload: dict[str, ta.Any] = {
            'chat_id': chat_id,
            'message_id': message_id,
            'text': text[:4096],
        }
        if parse_mode:
            payload['parse_mode'] = parse_mode
        if reply_markup is not None:
            payload['reply_markup'] = reply_markup.to_dict()
        await self._call('editMessageText', payload)

    async def answer_callback_query(
            self,
            callback_query_id: str,
            *,
            text: str | None = None,
            show_alert: bool = False,
    ) -> None:
        payload: dict[str, ta.Any] = {
            'callback_query_id': callback_query_id,
            'show_alert': show_alert,
        }
        if text is not None:
            payload['text'] = text[:200]
        await self._call('answerCallbackQuery', payload)

    async def set_my_commands(
            self,
            commands: ta.Sequence[TgBotCommand],
    ) -> None:
        await self._call('setMyCommands', {
            'commands': [c.to_dict() for c in commands],
        })


##


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class SentTelegramMessage(lang.Final):
    message_id: int
    chat_id: int
    text: str
    parse_mode: str | None = None
    reply_to_message_id: int | None = None
    reply_markup: TgInlineKeyboardMarkup | None = None


class FakeTelegramApiClient(TelegramApiClient):
    """Functioning in-memory Telegram Bot API implementation for deterministic testing and local simulation."""

    def __init__(self, *, bot_username: str = 'omllm_mux_bot') -> None:
        super().__init__()

        self._bot_user = TgUser(id=999999, username=bot_username, first_name='omllm.mux', is_bot=True)
        self._next_msg_id = 100
        self._next_update_id = 1
        self._queue: asyncio.Queue[TgUpdate] = asyncio.Queue()

        self.sent_messages: list[SentTelegramMessage] = []
        self.edited_messages: list[tuple[int, int, str]] = []
        self.answered_callbacks: list[tuple[str, str | None]] = []
        self.commands: list[TgBotCommand] = []

    def push_update(self, update: TgUpdate) -> None:
        self._queue.put_nowait(update)

    def push_user_text(
            self,
            *,
            chat_id: int,
            user_id: int,
            text: str,
            reply_to_message_id: int | None = None,
    ) -> int:
        uid = self._next_update_id
        self._next_update_id += 1
        mid = self._next_msg_id
        self._next_msg_id += 1
        self.push_update(TgUpdate(
            update_id=uid,
            message=TgMessage(
                message_id=mid,
                chat=TgChat(id=chat_id),
                from_user=TgUser(id=user_id, username='tester'),
                text=text,
                reply_to_message_id=reply_to_message_id,
            ),
        ))
        return mid

    async def get_me(self) -> TgUser:
        return self._bot_user

    async def get_updates(
            self,
            *,
            offset: int | None = None,
            timeout_s: int = 25,
            limit: int = 50,
    ) -> list[TgUpdate]:
        _ = (offset, limit)
        try:
            first = await asyncio.wait_for(self._queue.get(), timeout=min(float(timeout_s), 0.2))
        except TimeoutError:
            return []
        batch = [first]
        while not self._queue.empty():
            batch.append(self._queue.get_nowait())
        return batch

    async def send_message(
            self,
            chat_id: int,
            text: str,
            *,
            parse_mode: str | None = 'HTML',
            reply_to_message_id: int | None = None,
            reply_markup: TgInlineKeyboardMarkup | None = None,
    ) -> TgMessage:
        mid = self._next_msg_id
        self._next_msg_id += 1
        self.sent_messages.append(SentTelegramMessage(
            message_id=mid,
            chat_id=chat_id,
            text=text,
            parse_mode=parse_mode,
            reply_to_message_id=reply_to_message_id,
            reply_markup=reply_markup,
        ))
        return TgMessage(
            message_id=mid,
            chat=TgChat(id=chat_id),
            from_user=self._bot_user,
            text=text,
            reply_to_message_id=reply_to_message_id,
        )

    async def edit_message_text(
            self,
            chat_id: int,
            message_id: int,
            text: str,
            *,
            parse_mode: str | None = 'HTML',
            reply_markup: TgInlineKeyboardMarkup | None = None,
    ) -> None:
        _ = (parse_mode, reply_markup)
        self.edited_messages.append((chat_id, message_id, text))

    async def answer_callback_query(
            self,
            callback_query_id: str,
            *,
            text: str | None = None,
            show_alert: bool = False,
    ) -> None:
        _ = show_alert
        self.answered_callbacks.append((callback_query_id, text))

    async def set_my_commands(
            self,
            commands: ta.Sequence[TgBotCommand],
    ) -> None:
        self.commands = list(commands)
