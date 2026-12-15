"""
Bidirectional Telegram <-> `MuxHub` bridge:
 - Subscribes to `MuxHub` events to push summarized turn completions, interactive inline-button permission approvals,
   and error alerts to your Telegram chat.
 - Runs a Telegram `getUpdates` long-polling loop (guarded by `allowed_chat_ids` / `allowed_user_ids`) so you can list
   sessions, spawn/stop harnesses, inspect status/tail, approve/deny tools via inline buttons, and route prompts via
   direct reply-to-message, `@session_name <msg>`, or `/use <name>`.
"""
import asyncio
import contextlib
import os
import typing as ta

from omcore import dataclasses as dc
from omcore import lang
from omcore.logs import all as logs

from ..hub.hub import MuxHub
from ..types.errors import MuxError
from ..types.events import MuxEventEnvelope
from ..types.events import PermissionRequestedMuxEvent
from ..types.events import SessionStateMuxEvent
from ..types.events import TurnEndMuxEvent
from ..types.messages import PermissionDecision
from ..types.messages import PermissionRequest
from ..types.states import SessionState
from .client import TelegramApiClient
from .formatting import escape_html
from .formatting import format_permission_notification
from .formatting import format_session_status
from .formatting import format_session_tail
from .formatting import format_sessions_list
from .formatting import format_turn_notification
from .protocol import TgBotCommand
from .protocol import TgCallbackQuery
from .protocol import TgInlineKeyboardButton
from .protocol import TgInlineKeyboardMarkup
from .protocol import TgMessage
from .protocol import TgUpdate


log = logs.get_module_logger(globals())


##


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class TelegramBridgeConfig(lang.Final):
    allowed_chat_ids: ta.Sequence[int] = ()
    allowed_user_ids: ta.Sequence[int] = ()
    notify_chat_id: int | None = None
    default_cwd: str | None = None
    poll_timeout_s: int = 25
    max_summary_chars: int = 900
    notify_on_turn_end: bool = True
    notify_on_permission: bool = True
    notify_on_error: bool = True


_BOT_COMMANDS: tuple[TgBotCommand, ...] = (
    TgBotCommand(command='sessions', description='List all active harness sessions'),
    TgBotCommand(command='use', description='Select active session: /use <name>'),
    TgBotCommand(command='new', description='Start new session: /new <preset> [name]'),
    TgBotCommand(command='status', description='Show status and usage for a session'),
    TgBotCommand(command='tail', description='Show recent messages or live screen'),
    TgBotCommand(command='cancel', description='Cancel active turn on a session'),
    TgBotCommand(command='stop', description='Stop a session'),
    TgBotCommand(command='approve', description='Approve a pending permission'),
    TgBotCommand(command='deny', description='Deny a pending permission'),
    TgBotCommand(command='help', description='Show omllm.mux Telegram help'),
)


@ta.final
@dc.dataclass(frozen=True)
class _CallbackAction(lang.Final):
    session_id: str
    session_name: str
    permission_id: str
    title: str
    option_id: str | None
    label: str
    allow: bool


class TelegramMuxBridge:
    def __init__(
            self,
            *,
            hub: MuxHub,
            client: TelegramApiClient,
            config: TelegramBridgeConfig = TelegramBridgeConfig(),
    ) -> None:
        super().__init__()

        self._hub = hub
        self._client = client
        self._cfg = config
        self._default_cwd = config.default_cwd or os.getcwd()

        self._allowed_chats = frozenset(config.allowed_chat_ids)
        self._allowed_users = frozenset(config.allowed_user_ids)
        self._notify_chat_id: int | None = (
            config.notify_chat_id
            if config.notify_chat_id is not None
            else (config.allowed_chat_ids[0] if config.allowed_chat_ids else None)
        )

        # chat_id -> currently selected session_id
        self._active_by_chat: dict[int, str] = {}
        # (chat_id, telegram_message_id) -> session_id (enables direct reply-to-notification routing!)
        self._msg_to_session: dict[tuple[int, int], str] = {}
        # Short callback keys (<= 64 bytes per Telegram Bot API limit) -> _CallbackAction
        self._cb_actions: dict[str, _CallbackAction] = {}
        self._cb_seq = 0

        self._offset: int | None = None
        self._unsub: ta.Callable[[], None] | None = None
        self._poll_task: asyncio.Task[None] | None = None
        self._bg_tasks: set[asyncio.Task[None]] = set()

    def _spawn(self, coro: ta.Coroutine[ta.Any, ta.Any, None]) -> None:
        task = asyncio.create_task(coro)
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)

    def _is_authorized(self, *, chat_id: int, user_id: int | None) -> bool:
        if self._allowed_chats and chat_id not in self._allowed_chats:
            return False
        if self._allowed_users and (user_id is None or user_id not in self._allowed_users):
            return False
        return True

    def _remember_msg_session(self, chat_id: int, message_id: int, session_id: str) -> None:
        self._msg_to_session[(chat_id, message_id)] = session_id
        if len(self._msg_to_session) > 2000:
            oldest = next(iter(self._msg_to_session))
            self._msg_to_session.pop(oldest, None)

    def _resolve_target_session_id(self, chat_id: int, explicit_ref: str | None = None) -> str | None:
        if explicit_ref:
            return self._hub.resolve_session(explicit_ref).session_id
        if (sid := self._active_by_chat.get(chat_id)) is not None:
            try:
                return self._hub.resolve_session(sid).session_id
            except MuxError:
                self._active_by_chat.pop(chat_id, None)
        sessions = self._hub.list_sessions()
        if len(sessions) == 1:
            return sessions[0].session_id
        return None

    ##
    # Outbound Hub -> Telegram notifications

    def _on_hub_event(self, env: MuxEventEnvelope) -> None:
        chat_id = self._notify_chat_id
        if chat_id is None or env.session_id is None:
            return

        ev = env.event
        sid = env.session_id

        if isinstance(ev, TurnEndMuxEvent) and self._cfg.notify_on_turn_end:
            self._spawn(self._notify_turn_end(chat_id, sid, ev.stop_reason, ev.error))
        elif isinstance(ev, PermissionRequestedMuxEvent) and self._cfg.notify_on_permission:
            self._spawn(self._notify_permission(chat_id, sid, ev.request))
        elif (
            isinstance(ev, SessionStateMuxEvent) and
            ev.state == SessionState.ERROR and
            self._cfg.notify_on_error
        ):
            self._spawn(self._notify_error(chat_id, sid, ev.error or 'Unknown error'))

    async def _notify_turn_end(
            self,
            chat_id: int,
            session_id: str,
            stop_reason: str,
            error: str | None,
    ) -> None:
        try:
            sess = self._hub.resolve_session(session_id)
            if not sess.spec.auto_notify:
                return
            summary_txt = await self._hub.summarize_last_turn(
                session_id,
                max_chars=self._cfg.max_summary_chars,
            )
            body = format_turn_notification(
                session_name=sess.name,
                summary_text=summary_txt,
                stop_reason=stop_reason,
                error=error,
            )
            sent = await self._client.send_message(chat_id, body)
            self._remember_msg_session(chat_id, sent.message_id, session_id)
        except Exception as e:  # noqa: BLE001
            log.warning('Failed to push Telegram turn notification: %r', e)

    async def _notify_permission(
            self,
            chat_id: int,
            session_id: str,
            req: PermissionRequest,
    ) -> None:
        try:
            sess = self._hub.resolve_session(session_id)
            if not sess.spec.auto_notify:
                return
            body = format_permission_notification(session_name=sess.name, request=req)

            buttons: list[TgInlineKeyboardButton] = []
            opts = list(req.options)
            if not opts:
                self._cb_seq += 1
                k_allow = f'p:{self._cb_seq}:y'
                k_deny = f'p:{self._cb_seq}:n'
                self._cb_actions[k_allow] = _CallbackAction(
                    session_id=session_id,
                    session_name=sess.name,
                    permission_id=req.permission_id,
                    title=req.title,
                    option_id=None,
                    label='Allow',
                    allow=True,
                )
                self._cb_actions[k_deny] = _CallbackAction(
                    session_id=session_id,
                    session_name=sess.name,
                    permission_id=req.permission_id,
                    title=req.title,
                    option_id=None,
                    label='Deny',
                    allow=False,
                )
                buttons.extend([
                    TgInlineKeyboardButton(text='Allow', callback_data=k_allow),
                    TgInlineKeyboardButton(text='Deny', callback_data=k_deny),
                ])
            else:
                self._cb_seq += 1
                seq = self._cb_seq
                for idx, opt in enumerate(opts[:4]):
                    key = f'p:{seq}:{idx}'
                    is_deny = opt.kind in ('reject_once', 'reject_always')
                    self._cb_actions[key] = _CallbackAction(
                        session_id=session_id,
                        session_name=sess.name,
                        permission_id=req.permission_id,
                        title=req.title,
                        option_id=opt.option_id,
                        label=opt.label,
                        allow=not is_deny,
                    )
                    buttons.append(TgInlineKeyboardButton(text=opt.label, callback_data=key))

            markup = TgInlineKeyboardMarkup(inline_keyboard=[buttons])
            sent = await self._client.send_message(chat_id, body, reply_markup=markup)
            self._remember_msg_session(chat_id, sent.message_id, session_id)
        except Exception as e:  # noqa: BLE001
            log.warning('Failed to push Telegram permission notification: %r', e)

    async def _notify_error(self, chat_id: int, session_id: str, err: str) -> None:
        try:
            sess = self._hub.resolve_session(session_id)
            sent = await self._client.send_message(
                chat_id,
                f'<b>[{escape_html(sess.name)}] Error</b>\n<pre>{escape_html(err[:1500])}</pre>',
            )
            self._remember_msg_session(chat_id, sent.message_id, session_id)
        except Exception as e:  # noqa: BLE001
            log.warning('Failed to push Telegram error notification: %r', e)

    ##
    # Inbound Telegram -> Hub handling

    async def handle_update(self, update: TgUpdate) -> None:
        if update.callback_query is not None:
            await self._handle_callback(update.callback_query)
            return
        if update.message is not None:
            await self._handle_message(update.message)

    async def _handle_callback(self, cb: TgCallbackQuery) -> None:
        chat_id = cb.message.chat.id if cb.message is not None else 0
        if not self._is_authorized(chat_id=chat_id, user_id=cb.from_user.id):
            await self._client.answer_callback_query(cb.id, text='Unauthorized', show_alert=True)
            return

        action = self._cb_actions.pop(cb.data or '', None)
        if action is None:
            await self._client.answer_callback_query(cb.id, text='Approval already handled or expired')
            return

        try:
            await self._hub.respond_permission(
                action.session_id,
                action.permission_id,
                PermissionDecision(
                    option_id=action.option_id,
                    allow=action.allow,
                    source='telegram',
                ),
            )
            await self._client.answer_callback_query(cb.id, text=f'Sent: {action.label}')
            if cb.message is not None:
                await self._client.edit_message_text(
                    chat_id=cb.message.chat.id,
                    message_id=cb.message.message_id,
                    text=(
                        f'<b>[{escape_html(action.session_name)}]</b> '
                        f'{escape_html(action.title)} -&gt; <b>{escape_html(action.label)}</b>'
                    ),
                )
        except MuxError as e:
            await self._client.answer_callback_query(cb.id, text=str(e), show_alert=True)

    async def _handle_message(self, msg: TgMessage) -> None:
        chat_id = msg.chat.id
        user_id = msg.from_user.id if msg.from_user is not None else None
        if not self._is_authorized(chat_id=chat_id, user_id=user_id):
            return

        # Learn default notification chat if none was configured explicitly.
        if self._notify_chat_id is None:
            self._notify_chat_id = chat_id

        text = (msg.text or '').strip()
        if not text:
            return

        try:
            if text.startswith('/'):
                await self._handle_command(chat_id, msg.message_id, text)
                return

            # 1. Reply-to-message session routing
            target_sid: str | None = None
            prompt_body = text
            if msg.reply_to_message_id is not None:
                target_sid = self._msg_to_session.get((chat_id, msg.reply_to_message_id))

            # 2. `@session_name <prompt>` one-shot targeting
            if target_sid is None and text.startswith('@'):
                first, sep, rest = text[1:].partition(' ')
                if sep and first.strip() and rest.strip():
                    target_sid = self._hub.resolve_session(first.strip()).session_id
                    prompt_body = rest.strip()

            # 3. Active chat session fallback
            if target_sid is None:
                target_sid = self._resolve_target_session_id(chat_id)

            if target_sid is None:
                await self._client.send_message(
                    chat_id,
                    'No active session selected. Use <code>/sessions</code> and <code>/use &lt;name&gt;</code>, '
                    'or <code>@session_name message</code>.',
                    reply_to_message_id=msg.message_id,
                )
                return

            sess = self._hub.resolve_session(target_sid)
            await self._hub.send_prompt(target_sid, prompt_body, source='telegram')
            sent = await self._client.send_message(
                chat_id,
                f'Sent to <b>{escape_html(sess.name)}</b>.',
                reply_to_message_id=msg.message_id,
            )
            self._remember_msg_session(chat_id, sent.message_id, target_sid)
        except MuxError as e:
            await self._client.send_message(
                chat_id,
                f'Error: <code>{escape_html(str(e))}</code>',
                reply_to_message_id=msg.message_id,
            )

    async def _handle_command(self, chat_id: int, reply_to: int, text: str) -> None:
        parts = text.split()
        raw_cmd = parts[0].lstrip('/').split('@', 1)[0].lower()
        args = parts[1:]

        if raw_cmd in ('start', 'help'):
            help_lines = [
                '<b>omllm.mux Telegram Remote</b>',
                '<code>/sessions</code> - list all harnesses',
                '<code>/use &lt;name&gt;</code> - select active session',
                '<code>/new &lt;preset&gt; [name] [cwd]</code> - launch a harness',
                '<code>/status [name]</code> - session status &amp; tmux attach cmd',
                '<code>/tail [name]</code> - recent transcript / screen',
                '<code>/cancel [name]</code> - interrupt active turn',
                '<code>/stop [name]</code> - stop session',
                '<code>/raw &lt;text&gt;</code> - send raw TTY line to active session',
                '<code>/approve [id]</code> / <code>/deny [id]</code> - answer approval',
                '',
                (
                    'Tip: reply directly to any session notification to send a prompt to that session, '
                    'or prefix with <code>@session_name ...</code>.'
                ),
            ]
            await self._client.send_message(chat_id, '\n'.join(help_lines), reply_to_message_id=reply_to)
            return

        if raw_cmd in ('sessions', 'ls'):
            body = format_sessions_list(
                self._hub.list_sessions(),
                active_session_id=self._active_by_chat.get(chat_id),
            )
            await self._client.send_message(chat_id, body, reply_to_message_id=reply_to)
            return

        if raw_cmd == 'use':
            if not args:
                await self._client.send_message(
                    chat_id,
                    'Usage: <code>/use &lt;name&gt;</code>',
                    reply_to_message_id=reply_to,
                )
                return
            sess = self._hub.resolve_session(args[0])
            self._active_by_chat[chat_id] = sess.session_id
            sent = await self._client.send_message(
                chat_id,
                f'Active session set to <b>{escape_html(sess.name)}</b> ({sess.state.value}).',
                reply_to_message_id=reply_to,
            )
            self._remember_msg_session(chat_id, sent.message_id, sess.session_id)
            return

        if raw_cmd == 'new':
            if not args:
                names = ', '.join(p.name for p in self._hub.presets.list()[:10])
                await self._client.send_message(
                    chat_id,
                    f'Usage: <code>/new &lt;preset&gt; [name] [cwd]</code>\nPresets: <code>{escape_html(names)}</code>',
                    reply_to_message_id=reply_to,
                )
                return
            preset = args[0]
            name = args[1] if len(args) > 1 else None
            cwd = args[2] if len(args) > 2 else self._default_cwd
            summary = await self._hub.create_from_preset(preset, name=name, cwd=cwd)
            self._active_by_chat[chat_id] = summary.session_id
            sent = await self._client.send_message(
                chat_id,
                f'Started <b>{escape_html(summary.name)}</b> [{escape_html(preset)}].\n'
                + format_session_status(summary),
                reply_to_message_id=reply_to,
            )
            self._remember_msg_session(chat_id, sent.message_id, summary.session_id)
            return

        if raw_cmd == 'status':
            sid = self._resolve_target_session_id(chat_id, args[0] if args else None)
            if sid is None:
                await self._client.send_message(
                    chat_id,
                    'Specify a session or run /use first.',
                    reply_to_message_id=reply_to,
                )
                return
            summary = self._hub.resolve_session(sid).summary()
            sent = await self._client.send_message(
                chat_id,
                format_session_status(summary),
                reply_to_message_id=reply_to,
            )
            self._remember_msg_session(chat_id, sent.message_id, sid)
            return

        if raw_cmd == 'tail':
            sid = self._resolve_target_session_id(chat_id, args[0] if args else None)
            if sid is None:
                await self._client.send_message(
                    chat_id,
                    'Specify a session or run /use first.',
                    reply_to_message_id=reply_to,
                )
                return
            detail = self._hub.get_session(sid)
            sent = await self._client.send_message(chat_id, format_session_tail(detail), reply_to_message_id=reply_to)
            self._remember_msg_session(chat_id, sent.message_id, sid)
            return

        if raw_cmd == 'cancel':
            sid = self._resolve_target_session_id(chat_id, args[0] if args else None)
            if sid is None:
                await self._client.send_message(chat_id, 'No target session.', reply_to_message_id=reply_to)
                return
            await self._hub.cancel_session(sid)
            await self._client.send_message(chat_id, 'Sent cancel signal.', reply_to_message_id=reply_to)
            return

        if raw_cmd == 'stop':
            sid = self._resolve_target_session_id(chat_id, args[0] if args else None)
            if sid is None:
                await self._client.send_message(chat_id, 'No target session.', reply_to_message_id=reply_to)
                return
            summary = await self._hub.stop_session(sid)
            await self._client.send_message(
                chat_id,
                f'Stopped <b>{escape_html(summary.name)}</b>.',
                reply_to_message_id=reply_to,
            )
            return

        if raw_cmd == 'raw':
            raw_payload = text.partition(' ')[2]
            sid = self._resolve_target_session_id(chat_id)
            if sid is None or not raw_payload:
                await self._client.send_message(
                    chat_id,
                    'Usage: <code>/raw &lt;text&gt;</code>',
                    reply_to_message_id=reply_to,
                )
                return
            await self._hub.send_raw_input(sid, raw_payload + '\r')
            await self._client.send_message(chat_id, 'Sent raw TTY input.', reply_to_message_id=reply_to)
            return

        if raw_cmd in ('approve', 'deny'):
            allow = raw_cmd == 'approve'
            perm_id = args[0] if args else None
            if perm_id is None:
                # Find first pending permission on active session, else any session.
                sid = self._resolve_target_session_id(chat_id)
                if sid is not None:
                    perms = self._hub.resolve_session(sid).pending_permissions()
                    if perms:
                        perm_id = perms[0].permission_id
                if perm_id is None:
                    for s in self._hub.list_sessions():
                        if s.pending_permissions:
                            perm_id = s.pending_permissions[0].permission_id
                            break
            if perm_id is None:
                await self._client.send_message(chat_id, 'No pending approvals.', reply_to_message_id=reply_to)
                return
            await self._hub.respond_permission_by_id(
                perm_id,
                PermissionDecision(allow=allow, source='telegram'),
            )
            await self._client.send_message(
                chat_id,
                f'Permission {"approved" if allow else "denied"}.',
                reply_to_message_id=reply_to,
            )
            return

        await self._client.send_message(
            chat_id,
            f'Unknown command <code>/{escape_html(raw_cmd)}</code>. Try /help.',
            reply_to_message_id=reply_to,
        )

    ##
    # Lifecycle

    async def _poll_loop(self) -> None:
        backoff = 1.
        try:
            while True:
                try:
                    updates = await self._client.get_updates(
                        offset=self._offset,
                        timeout_s=self._cfg.poll_timeout_s,
                    )
                    backoff = 1.
                    for upd in updates:
                        self._offset = upd.update_id + 1
                        await self.handle_update(upd)
                except asyncio.CancelledError:
                    return
                except Exception as e:  # noqa: BLE001
                    log.warning('Telegram poll error (retrying in %.1fs): %r', backoff, e)
                    await asyncio.sleep(backoff)
                    backoff = min(30., backoff * 2)
        except asyncio.CancelledError:
            return

    async def start(self) -> None:
        if self._unsub is None:
            self._unsub = self._hub.subscribe(self._on_hub_event)
        with contextlib.suppress(Exception):
            await self._client.set_my_commands(_BOT_COMMANDS)
        if self._poll_task is None:
            self._poll_task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

        if (pt := self._poll_task) is not None:
            self._poll_task = None
            pt.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await pt

        if self._bg_tasks:
            for t in list(self._bg_tasks):
                t.cancel()
            await asyncio.gather(*self._bg_tasks, return_exceptions=True)
            self._bg_tasks.clear()
