import asyncio
import typing as ta

from omcore.logs import all as logs
from omdev import minitui as mt

from ..types.events import MuxEventEnvelope
from ..types.messages import PermissionDecision
from .backend import TuiBackend
from .layout import render_mux_frame
from .state import TuiState


log = logs.get_module_logger(globals())


##


class MuxTuiApp(mt.App):
    """
    Peer fullscreen TUI application for `omllm.mux` running on `omdev.minitui`'s `AltSurface`.

    Handles multi-session switching, live streaming transcripts, tool/diff display, live terminal peek, approval
    shortcuts (`F10`/`F2`), preset launcher modal (`Ctrl+N`), and raw TTY escape-hatch input (`Ctrl+X`).
    """

    def __init__(
            self,
            backend: TuiBackend,
            *,
            on_invalidate: ta.Callable[[], None] | None = None,
            on_quit: ta.Callable[[], None] | None = None,
            schedule_task: ta.Callable[[ta.Coroutine[ta.Any, ta.Any, ta.Any]], None] | None = None,
    ) -> None:
        super().__init__()

        self._backend = backend
        self._on_invalidate = on_invalidate
        self._on_quit = on_quit
        self._schedule_task = schedule_task

        self._state = TuiState()
        self._textarea = mt.TextArea(
            max_height=4,
            prompt='> ',
            on_submit=self._on_composer_submit,
            ex_handler=self._on_ex_command,
        )

    @property
    def state(self) -> TuiState:
        return self._state

    @property
    def textarea(self) -> mt.TextArea:
        return self._textarea

    def _invalidate(self) -> None:
        if self._on_invalidate is not None:
            self._on_invalidate()

    def _spawn(self, aw: ta.Awaitable[ta.Any]) -> None:
        async def _run() -> None:
            await aw

        coro = _run()
        if self._schedule_task is not None:
            self._schedule_task(coro)
            return
        try:
            asyncio.get_running_loop().create_task(coro)
        except RuntimeError:
            coro.close()

    def set_toast(self, msg: str | None) -> None:
        self._state.toast = msg
        self._invalidate()

    def tick_spinner(self) -> None:
        self._state.spinner_frame = (self._state.spinner_frame + 1) % 4
        if any(r.summary.state.value in ('busy', 'starting') for r in self._state.ordered_sessions()):
            self._invalidate()

    def on_event_envelope(self, env: MuxEventEnvelope) -> None:
        self._state.apply_envelope(env)
        self._invalidate()

    async def refresh_initial(self) -> None:
        snap = await self._backend.get_state()
        self._state.apply_snapshot(snap)
        if self._state.selected_id is not None:
            detail = await self._backend.get_session(self._state.selected_id)
            self._state.apply_detail(detail)
        self._invalidate()

    async def _ensure_loaded(self, session_id: str) -> None:
        rec = self._state.selected_record()
        if rec is not None and rec.summary.session_id == session_id and not rec.loaded:
            try:
                detail = await self._backend.get_session(session_id)
                self._state.apply_detail(detail)
            except Exception as e:  # noqa: BLE001
                self._state.toast = f'Error loading session: {e}'
            self._invalidate()

    def _select_session(self, session_id: str | None) -> None:
        self._state.select(session_id)
        if session_id is not None:
            self._spawn(self._ensure_loaded(session_id))
        self._invalidate()

    def _on_ex_command(self, cmd: str) -> str | None:
        if cmd.strip() in ('q', 'q!', 'wq', 'qa'):
            if self._on_quit is not None:
                self._on_quit()
            return None
        return f'Unknown Ex command: {cmd}'

    def _on_composer_submit(self, text: str) -> None:
        cleaned = text.strip()
        if not cleaned:
            return
        self._spawn(self._handle_submit(cleaned))

    async def _handle_submit(self, text: str) -> None:
        try:
            if text in ('/quit', '/exit'):
                if self._on_quit is not None:
                    self._on_quit()
                return

            if text == '/help':
                self._state.show_help = True
                self._invalidate()
                return

            if text == '/screen' or text == '/term':
                self._state.show_screen_peek = not self._state.show_screen_peek
                self._invalidate()
                return

            if text.startswith('/new'):
                parts = text.split()
                if len(parts) < 2:
                    self._state.show_new_modal = True
                    self._invalidate()
                    return
                preset = parts[1]
                name = parts[2] if len(parts) > 2 else None
                summary = await self._backend.create_session(preset=preset, name=name)
                detail = await self._backend.get_session(summary.session_id)
                self._state.apply_detail(detail)
                self._state.select(summary.session_id)
                self.set_toast(f'Started session "{summary.name}"')
                return

            if text.startswith('/use '):
                target = text[5:].strip()
                for rec in self._state.ordered_sessions():
                    if rec.summary.name == target or rec.summary.session_id.startswith(target):
                        self._select_session(rec.summary.session_id)
                        self.set_toast(f'Switched to {rec.summary.name}')
                        return
                self.set_toast(f'Session not found: {target}')
                return

            sid = self._state.selected_id
            if sid is None:
                self.set_toast('No session selected - press Ctrl+N to create one')
                return

            if text == '/cancel':
                await self._backend.cancel_session(sid)
                self.set_toast('Cancelled turn')
                return

            if text == '/stop':
                await self._backend.stop_session(sid)
                self.set_toast('Stopped session')
                return

            if text == '/remove':
                await self._backend.remove_session(sid)
                self.set_toast('Removed session')
                return

            if text.startswith('/raw '):
                await self._backend.send_raw_input(sid, text[5:] + '\r')
                self.set_toast('Sent raw input')
                return

            if self._state.raw_input_mode:
                await self._backend.send_raw_input(sid, text + '\r')
                return

            await self._backend.send_prompt(sid, text)
            self._state.toast = None
            self._invalidate()
        except Exception as e:  # noqa: BLE001
            self.set_toast(f'Error: {e}')

    async def _answer_top_permission(self, *, allow: bool) -> None:
        # Prefer active session's pending permission, else first pending across hub.
        rec = self._state.selected_record()
        target: tuple[str, str] | None = None
        if rec is not None and rec.summary.pending_permissions:
            target = (rec.summary.session_id, rec.summary.pending_permissions[0].permission_id)
        else:
            all_perms = self._state.all_pending_permissions()
            if all_perms:
                target = (all_perms[0][0], all_perms[0][2].permission_id)

        if target is None:
            self.set_toast('No pending permissions')
            return

        sid, pid = target
        try:
            await self._backend.respond_permission(
                sid,
                pid,
                PermissionDecision(allow=allow, source='tui'),
            )
            self.set_toast('Allowed permission' if allow else 'Denied permission')
        except Exception as e:  # noqa: BLE001
            self.set_toast(f'Permission error: {e}')

    async def _launch_modal_preset(self) -> None:
        if not self._state.presets:
            return
        idx = max(0, min(self._state.new_modal_idx, len(self._state.presets) - 1))
        preset = self._state.presets[idx]
        self._state.show_new_modal = False
        self.set_toast(f'Starting {preset.name}...')
        try:
            summary = await self._backend.create_session(preset=preset.name)
            detail = await self._backend.get_session(summary.session_id)
            self._state.apply_detail(detail)
            self._state.select(summary.session_id)
            self.set_toast(f'Launched "{summary.name}"')
        except Exception as e:  # noqa: BLE001
            self.set_toast(f'Launch failed: {e}')

    ##
    # mt.App contract

    def render(self, width: int, max_height: int) -> mt.Frame:
        return render_mux_frame(self._state, self._textarea, width=width, height=max_height)

    def handle_event(self, event: mt.Event) -> None:
        if isinstance(event, mt.InputEofEvent):
            if self._on_quit is not None:
                self._on_quit()
            return

        if not isinstance(event, mt.KeyEvent):
            self._textarea.handle_event(event)
            self._invalidate()
            return

        k = event.key

        # Modal key routing
        if self._state.show_help:
            if k.base in ('escape', 'f1', 'q'):
                self._state.show_help = False
                self._invalidate()
            return

        if self._state.show_new_modal:
            if k.base == 'escape':
                self._state.show_new_modal = False
                self._invalidate()
                return
            if k.base in ('up', 'k'):
                if self._state.presets:
                    self._state.new_modal_idx = (self._state.new_modal_idx - 1) % len(self._state.presets)
                    self._invalidate()
                return
            if k.base in ('down', 'j'):
                if self._state.presets:
                    self._state.new_modal_idx = (self._state.new_modal_idx + 1) % len(self._state.presets)
                    self._invalidate()
                return
            if k.base == 'enter':
                self._spawn(self._launch_modal_preset())
                return
            return

        # Global shortcuts
        if k.base == 'f1':
            self._state.show_help = True
            self._invalidate()
            return

        if k.ctrl and k.base == 'd' and not self._textarea.doc.text():
            if self._on_quit is not None:
                self._on_quit()
            return

        if k.ctrl and k.base == 'n':
            self._state.show_new_modal = True
            self._state.new_modal_idx = 0
            self._invalidate()
            return

        if k.ctrl and k.base == 't':
            self._state.show_screen_peek = not self._state.show_screen_peek
            self._invalidate()
            return

        if k.ctrl and k.base == 'x':
            self._state.raw_input_mode = not self._state.raw_input_mode
            self.set_toast('Raw TTY input mode ON' if self._state.raw_input_mode else 'Prompt mode restored')
            return

        if k.ctrl and k.base == 'q':
            if (sid := self._state.selected_id) is not None:
                self._spawn(self._backend.cancel_session(sid))
                self.set_toast('Sent cancel signal')
            return

        if k.base == 'f10' or (k.alt and k.base == 'a'):
            self._spawn(self._answer_top_permission(allow=True))
            return

        if k.base == 'f2' or (k.alt and k.base == 'd'):
            self._spawn(self._answer_top_permission(allow=False))
            return

        if k.alt and k.base in ('1', '2', '3', '4', '5', '6', '7', '8', '9'):
            sid = self._state.select_index(int(k.base) - 1)
            if sid is not None:
                self._select_session(sid)
            return

        if k.alt and k.base == 'j':
            sid = self._state.select_delta(1)
            if sid is not None:
                self._select_session(sid)
            return

        if k.alt and k.base == 'k':
            sid = self._state.select_delta(-1)
            if sid is not None:
                self._select_session(sid)
            return

        if k.base == 'page_up':
            if (rec := self._state.selected_record()) is not None:
                rec.scroll_from_bottom += 8
                self._invalidate()
            return

        if k.base == 'page_down':
            if (rec := self._state.selected_record()) is not None:
                rec.scroll_from_bottom = max(0, rec.scroll_from_bottom - 8)
                self._invalidate()
            return

        # Plain Enter submits directly in insert mode for chat ergonomics (Shift+Enter inserts newline).
        if k.base == 'enter' and not k.shift and not k.ctrl and not k.alt:
            if self._textarea.engine.mode == mt.vim.Mode.INSERT:
                txt = self._textarea.doc.text()
                if txt.strip():
                    self._textarea.clear()
                    self._on_composer_submit(txt)
                    self._invalidate()
                    return

        self._textarea.handle_event(event)
        self._invalidate()
