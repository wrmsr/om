import typing as ta

from omcore import dataclasses as dc
from omcore import lang


##


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class TgUser(lang.Final):
    id: int
    username: str | None = None
    first_name: str | None = None
    is_bot: bool = False


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class TgChat(lang.Final):
    id: int
    type: str = 'private'
    title: str | None = None


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class TgInlineKeyboardButton(lang.Final):
    text: str
    callback_data: str

    def to_dict(self) -> dict[str, str]:
        return {
            'text': self.text,
            'callback_data': self.callback_data,
        }


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class TgInlineKeyboardMarkup(lang.Final):
    inline_keyboard: ta.Sequence[ta.Sequence[TgInlineKeyboardButton]]

    def to_dict(self) -> dict[str, ta.Any]:
        return {
            'inline_keyboard': [
                [btn.to_dict() for btn in row]
                for row in self.inline_keyboard
            ],
        }


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class TgBotCommand(lang.Final):
    command: str
    description: str

    def to_dict(self) -> dict[str, str]:
        return {
            'command': self.command,
            'description': self.description,
        }


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class TgMessage(lang.Final):
    message_id: int
    chat: TgChat
    from_user: TgUser | None = None
    text: str | None = None
    reply_to_message_id: int | None = None


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class TgCallbackQuery(lang.Final):
    id: str
    from_user: TgUser
    data: str | None = None
    message: TgMessage | None = None


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class TgUpdate(lang.Final):
    update_id: int
    message: TgMessage | None = None
    callback_query: TgCallbackQuery | None = None


##


def parse_tg_user(raw: ta.Mapping[str, ta.Any]) -> TgUser:
    return TgUser(
        id=int(raw['id']),
        username=str(raw['username']) if raw.get('username') else None,
        first_name=str(raw['first_name']) if raw.get('first_name') else None,
        is_bot=bool(raw.get('is_bot', False)),
    )


def parse_tg_chat(raw: ta.Mapping[str, ta.Any]) -> TgChat:
    return TgChat(
        id=int(raw['id']),
        type=str(raw.get('type') or 'private'),
        title=str(raw['title']) if raw.get('title') else None,
    )


def parse_tg_message(raw: ta.Mapping[str, ta.Any]) -> TgMessage:
    reply_raw = raw.get('reply_to_message')
    reply_id = int(reply_raw['message_id']) if isinstance(reply_raw, dict) and 'message_id' in reply_raw else None
    from_raw = raw.get('from')
    return TgMessage(
        message_id=int(raw['message_id']),
        chat=parse_tg_chat(raw['chat']),
        from_user=parse_tg_user(from_raw) if isinstance(from_raw, dict) else None,
        text=str(raw['text']) if isinstance(raw.get('text'), str) else None,
        reply_to_message_id=reply_id,
    )


def parse_tg_update(raw: ta.Mapping[str, ta.Any]) -> TgUpdate:
    msg_raw = raw.get('message')
    cb_raw = raw.get('callback_query')

    msg = parse_tg_message(msg_raw) if isinstance(msg_raw, dict) else None
    cb: TgCallbackQuery | None = None
    if isinstance(cb_raw, dict) and isinstance(cb_raw.get('from'), dict):
        cb_msg_raw = cb_raw.get('message')
        cb = TgCallbackQuery(
            id=str(cb_raw['id']),
            from_user=parse_tg_user(cb_raw['from']),
            data=str(cb_raw['data']) if isinstance(cb_raw.get('data'), str) else None,
            message=parse_tg_message(cb_msg_raw) if isinstance(cb_msg_raw, dict) else None,
        )

    return TgUpdate(
        update_id=int(raw['update_id']),
        message=msg,
        callback_query=cb,
    )
