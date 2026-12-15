"""
Hybrid TUI + Filesystem JSONL `SessionDriver`.

Combines:
 1. `TuiTransport` (`TmuxTuiTransport` or `PtyTuiTransport`, locally or via `docker exec -it`)
 2. `TerminalEmulator` (modern VT100/xterm screen state & ANSI stripping)
 3. `ScreenAnalyzer` (understands IDLE / BUSY / WAITING_PERMISSION without rendering the TUI)
 4. Optional `SessionLogWatcher` (tails harness JSONL files locally or inside Docker for rich structured messages,
    thinking, tool calls, tool results, and token usage)
 5. Screen-diff fallback (`extract_turn_output`) so any blackbox TUI without JSONL files still yields clean assistant
    responses in the unified transcript!
"""
import asyncio
import contextlib
import shutil
import tempfile
import time
import typing as ta

from omcore import check
from omcore.logs import all as logs

from ...docker.runner import ContainerManager
from ...docker.runner import DockerCli
from ...hub.drivers import DriverCallbacks
from ...hub.drivers import SessionDriver
from ...logs.parsers import build_log_parser
from ...logs.reader import DockerExecLogFileReader
from ...logs.reader import LocalLogFileReader
from ...logs.reader import LogFileReader
from ...logs.tailer import JsonlTailer
from ...logs.watcher import SessionLogWatcher
from ...term.analyzers import build_screen_analyzer
from ...term.diff import extract_turn_output
from ...term.emulator import TerminalEmulator
from ...types.ids import new_permission_id
from ...types.messages import PermissionDecision
from ...types.messages import PermissionOption
from ...types.messages import PermissionRequest
from ...types.screen import ScreenPermissionPrompt
from ...types.screen import ScreenSnapshot
from ...types.screen import ScreenStatus
from ...types.specs import DockerExecutionTarget
from ...types.specs import SessionSpec
from ...types.specs import TuiDriverConfig
from ...types.states import SessionState
from .pty import PtyTuiTransport
from .tmux import TmuxTuiTransport
from .transport import TuiTransport


log = logs.get_module_logger(globals())


##


class TuiSessionDriver(SessionDriver):
    def __init__(
            self,
            *,
            session_id: str,
            spec: SessionSpec,
            callbacks: DriverCallbacks,
            transport: TuiTransport | None = None,
            container_manager: ContainerManager | None = None,
            docker_cli: DockerCli | None = None,
    ) -> None:
        super().__init__()

        self._session_id = session_id
        self._spec = spec
        self._cfg = check.isinstance(spec.driver, TuiDriverConfig)
        self._callbacks = callbacks
        self._container_manager = container_manager if container_manager is not None else ContainerManager(docker_cli)
        self._docker_cli = docker_cli

        self._temp_log_dir: str | None = None
        self._effective_argv, self._effective_log_root = self._prepare_argv_and_log_root()

        if transport is not None:
            self._transport = transport
        elif self._cfg.transport == 'tmux':
            self._transport = TmuxTuiTransport(
                session_id=session_id,
                session_name=spec.name,
                argv=self._effective_argv,
                cwd=spec.cwd,
                target=spec.target,
                env=self._cfg.env,
                rows=self._cfg.rows,
                cols=self._cfg.cols,
                term=self._cfg.term,
                tmux_bin=self._cfg.tmux_bin,
                tmux_socket=self._cfg.tmux_socket,
                container_manager=self._container_manager,
            )
        else:
            self._transport = PtyTuiTransport(
                session_id=session_id,
                argv=self._effective_argv,
                cwd=spec.cwd,
                target=spec.target,
                env=self._cfg.env,
                rows=self._cfg.rows,
                cols=self._cfg.cols,
                term=self._cfg.term,
                container_manager=self._container_manager,
            )

        self._emulator = TerminalEmulator(rows=self._cfg.rows, cols=self._cfg.cols)
        self._analyzer = build_screen_analyzer(
            self._cfg.analyzer,
            prompt_pattern=self._cfg.prompt_pattern,
            busy_pattern=self._cfg.busy_pattern,
            permission_pattern=self._cfg.permission_pattern,
        )

        self._log_watcher: SessionLogWatcher | None = None
        self._monitor_task: asyncio.Task[None] | None = None

        self._last_snapshot: ScreenSnapshot | None = None
        self._last_screen_text: str = ''
        self._last_history_lines: tuple[str, ...] = ()
        self._last_change_mono: float = time.monotonic()

        self._turn_active = False
        self._turn_id: str | None = None
        self._turn_started_mono: float = 0.
        self._turn_saw_activity = False
        self._turn_prompt_text: str | None = None
        self._turn_before_lines: list[str] = []
        self._turn_log_counter_before: int = 0

        self._active_perm_fp: str | None = None
        self._active_perm_id: str | None = None
        self._active_perm_prompt: ScreenPermissionPrompt | None = None
        self._answered_perm_fps: set[str] = set()

        self._stopping = False
        self._exited = False
        self._ready_event = asyncio.Event()

    def _prepare_argv_and_log_root(self) -> tuple[tuple[str, ...], str | None]:
        argv = list(self._cfg.argv)
        log_root = self._cfg.log_root

        # Auto-wire an isolated temp log directory for built-in fake CLIs when no log_root was provided.
        if (
            log_root is None and
            self._cfg.log_parser in ('claude', 'codex') and
            any(a in ('omllm.mux.fakes.claude', 'omllm.mux.fakes.codex') for a in argv) and
            '--log-dir' not in argv
        ):
            self._temp_log_dir = tempfile.mkdtemp(prefix=f'omllm-mux-{self._cfg.log_parser}-')
            log_root = self._temp_log_dir
            argv.extend(['--log-dir', log_root])

        return (tuple(argv), log_root)

    def _build_log_watcher(self) -> SessionLogWatcher | None:
        if not self._cfg.log_parser or not self._effective_log_root:
            return None

        reader: LogFileReader
        if isinstance(self._spec.target, DockerExecutionTarget):
            reader = DockerExecLogFileReader(self._spec.target, cli=self._docker_cli)
        else:
            reader = LocalLogFileReader()

        tailer = JsonlTailer(
            reader,
            root_path=self._effective_log_root,
            min_mtime=time.time() - 5.,
        )
        parser = build_log_parser(self._cfg.log_parser)
        return SessionLogWatcher(
            tailer,
            parser,
            self._callbacks,
            poll_interval_s=self._cfg.log_poll_interval_s,
        )

    def _on_raw_output(self, data: bytes) -> None:
        self._emulator.feed(data)
        self._last_change_mono = time.monotonic()
        if self._turn_active:
            self._turn_saw_activity = True

    def _on_transport_exit(self, exit_code: int | None) -> None:
        if self._exited:
            return
        self._exited = True
        self._ready_event.set()
        if self._stopping:
            return
        if self._turn_active:
            self._turn_active = False
            self._callbacks.on_turn_end(
                turn_id=self._turn_id,
                stop_reason='error' if exit_code not in (0, None) else 'end_turn',
                error=f'Harness exited (code={exit_code})' if exit_code not in (0, None) else None,
            )
        if exit_code not in (0, None):
            self._callbacks.on_state_changed(
                SessionState.ERROR,
                error=f'Harness exited with status {exit_code}',
            )
        else:
            self._callbacks.on_state_changed(SessionState.STOPPED)

    def _current_all_lines(self) -> list[str]:
        if self._transport.streams_raw_bytes:
            return self._emulator.all_lines()
        return list(self._last_history_lines)

    async def _refresh_snapshot(self) -> ScreenSnapshot | None:
        if self._transport.streams_raw_bytes:
            return self._emulator.snapshot(prefer_settled=True)

        captured = await self._transport.capture_pane()
        if captured is None:
            return self._last_snapshot

        # Parse tmux ANSI capture through a clean viewport emulator so cells/text are ANSI-stripped accurately.
        emu = TerminalEmulator(rows=self._cfg.rows, cols=self._cfg.cols, max_scrollback=0)
        ansi = captured.ansi_screen.replace('\n', '\r\n')
        emu.feed(ansi)
        lines = tuple(emu.screen_lines())
        self._last_history_lines = tuple(captured.plain_history_lines)

        return ScreenSnapshot(
            rows=self._cfg.rows,
            cols=self._cfg.cols,
            lines=lines,
            cursor_row=captured.cursor_row,
            cursor_col=captured.cursor_col,
            cursor_visible=True,
            in_alt_screen=captured.in_alt_screen,
            bracketed_paste=False,
            title=captured.title,
            seq=(self._last_snapshot.seq + 1) if self._last_snapshot is not None else 1,
        )

    async def _step_monitor(self) -> None:
        snap = await self._refresh_snapshot()
        if snap is None:
            return

        text = snap.text
        changed = text != self._last_screen_text
        if changed:
            self._last_screen_text = text
            self._last_change_mono = time.monotonic()
            if self._turn_active:
                self._turn_saw_activity = True
            self._last_snapshot = snap
            self._callbacks.on_screen_update(snap)
        elif self._last_snapshot is None:
            self._last_snapshot = snap
            self._callbacks.on_screen_update(snap)

        analysis = self._analyzer.analyze(snap)

        if analysis.status == ScreenStatus.IDLE and not self._ready_event.is_set():
            self._ready_event.set()

        # 1. Permission dialog detected on screen.
        if analysis.status == ScreenStatus.WAITING_PERMISSION and analysis.permission is not None:
            self._ready_event.set()
            perm = analysis.permission
            if perm.fingerprint != self._active_perm_fp and perm.fingerprint not in self._answered_perm_fps:
                perm_id = new_permission_id()
                self._active_perm_fp = perm.fingerprint
                self._active_perm_id = perm_id
                self._active_perm_prompt = perm

                options = tuple(
                    PermissionOption(
                        option_id=c.option_id,
                        label=c.label,
                        kind=c.kind,  # type: ignore[arg-type]
                        key=c.key,
                    )
                    for c in perm.choices
                )
                self._callbacks.on_permission_request(PermissionRequest(
                    permission_id=perm_id,
                    session_id=self._session_id,
                    title=perm.title,
                    description=perm.body,
                    preview=perm.body,
                    options=options,
                ))
            return

        # Clear active screen permission if dialog disappeared externally (e.g. answered via tmux attach).
        if self._active_perm_id is not None and analysis.status != ScreenStatus.WAITING_PERMISSION:
            pid = self._active_perm_id
            self._active_perm_id = None
            self._active_perm_fp = None
            self._active_perm_prompt = None
            self._callbacks.on_permission_resolved(
                pid,
                PermissionDecision(allow=True, source='external'),
            )

        if analysis.status == ScreenStatus.BUSY and self._turn_active:
            self._turn_saw_activity = True
            return

        # 2. Active turn completion detection.
        if self._turn_active:
            now = time.monotonic()
            since_start = now - self._turn_started_mono
            quiet_for = now - self._last_change_mono
            log_emitted = (
                self._log_watcher is not None and
                self._log_watcher.output_counter > self._turn_log_counter_before
            )

            settled_idle = (
                analysis.status == ScreenStatus.IDLE and
                (self._turn_saw_activity or log_emitted) and
                since_start >= 0.08 and
                quiet_for >= min(0.18, self._cfg.quiescence_s)
            )
            # Fallback for unknown blackbox TUIs whose prompt wasn't recognized: quiescence window after output.
            quiescent_blackbox = (
                analysis.status == ScreenStatus.UNKNOWN and
                self._turn_saw_activity and
                quiet_for >= self._cfg.quiescence_s
            )

            if settled_idle or quiescent_blackbox:
                if self._log_watcher is not None:
                    with contextlib.suppress(Exception):
                        await self._log_watcher.poll_once()

                got_log_output = (
                    self._log_watcher is not None and
                    self._log_watcher.output_counter > self._turn_log_counter_before
                )

                extracted: str | None = None
                if not got_log_output:
                    all_after = self._current_all_lines()
                    # Drop the prompt line itself and anything beneath it when prompt_line is known.
                    if analysis.prompt_line is not None and snap.lines:
                        drop_tail = len(snap.lines) - analysis.prompt_line
                        if drop_tail > 0 and len(all_after) > drop_tail:
                            all_after = all_after[:-drop_tail]
                    extracted = extract_turn_output(
                        before_lines=self._turn_before_lines,
                        after_lines=all_after,
                        prompt_text=self._turn_prompt_text,
                    )
                    if extracted:
                        self._callbacks.on_assistant_complete(extracted)

                tid = self._turn_id
                self._turn_active = False
                self._turn_id = None
                self._turn_prompt_text = None
                self._callbacks.on_turn_end(turn_id=tid, final_text=extracted)

    async def _monitor_loop(self) -> None:
        try:
            while not self._stopping and not self._exited:
                try:
                    await self._step_monitor()
                except Exception as e:  # noqa: BLE001
                    log.debug('TUI monitor step error on session %s: %r', self._session_id, e)
                await asyncio.sleep(self._cfg.screen_poll_interval_s)
        except asyncio.CancelledError:
            return

    ##
    # SessionDriver implementation

    async def start(self) -> None:
        self._log_watcher = self._build_log_watcher()
        if self._log_watcher is not None:
            self._log_watcher.start()

        await self._transport.start(
            on_output=self._on_raw_output,
            on_exit=self._on_transport_exit,
        )

        self._monitor_task = asyncio.create_task(self._monitor_loop())

        # Wait briefly for initial TUI prompt to appear (but never block forever for quirky blackbox CLIs).
        try:
            await asyncio.wait_for(self._ready_event.wait(), timeout=min(self._cfg.startup_timeout_s, 3.))
        except TimeoutError:
            pass

        if not self._exited:
            self._callbacks.on_state_changed(
                SessionState.IDLE,
                attach_command=self._transport.attach_command(),
            )

    async def send_prompt(self, text: str) -> None:
        # Flush latest snapshot before sending so our diff baseline is exact.
        with contextlib.suppress(Exception):
            await self._step_monitor()

        self._turn_before_lines = self._current_all_lines()
        self._turn_log_counter_before = self._log_watcher.output_counter if self._log_watcher is not None else 0
        self._turn_prompt_text = text
        self._turn_started_mono = time.monotonic()
        self._turn_saw_activity = False
        self._answered_perm_fps.clear()
        self._turn_id = self._callbacks.on_turn_start()
        self._turn_active = True

        use_bp = self._emulator.bracketed_paste if self._transport.streams_raw_bytes else ('\n' in text)
        await self._transport.send_text(text, bracketed_paste=use_bp)
        await self._transport.send_enter()

    async def cancel(self) -> None:
        await self._transport.send_interrupt()

    async def respond_permission(
            self,
            permission_id: str,
            decision: PermissionDecision,
    ) -> None:
        key: str | None = None
        if self._active_perm_id == permission_id and self._active_perm_prompt is not None:
            if decision.option_id:
                for c in self._active_perm_prompt.choices:
                    if c.option_id == decision.option_id:
                        key = c.key
                        break
            if key is None:
                preferred = ('allow_once', 'allow_always') if decision.allow else ('reject_once', 'reject_always')
                for c in self._active_perm_prompt.choices:
                    if c.kind in preferred:
                        key = c.key
                        break
            if self._active_perm_fp:
                self._answered_perm_fps.add(self._active_perm_fp)

        if key is None:
            key = 'y' if decision.allow else 'n'

        self._active_perm_id = None
        self._active_perm_fp = None
        self._active_perm_prompt = None

        await self._transport.send_text(key, bracketed_paste=False)
        await self._transport.send_enter()
        self._callbacks.on_permission_resolved(permission_id, decision)

    async def send_raw_input(self, data: str) -> None:
        await self._transport.send_bytes(data.encode('utf-8'))

    async def resize(self, rows: int, cols: int) -> None:
        self._emulator.resize(rows, cols)
        await self._transport.resize(rows, cols)

    def get_screen(self) -> ScreenSnapshot | None:
        return self._last_snapshot

    def get_attach_command(self) -> ta.Sequence[str] | None:
        return self._transport.attach_command()

    async def stop(self) -> None:
        self._stopping = True

        if (mt := self._monitor_task) is not None:
            self._monitor_task = None
            mt.cancel()
            with contextlib.suppress(BaseException):
                await mt

        if (lw := self._log_watcher) is not None:
            self._log_watcher = None
            with contextlib.suppress(Exception):
                await lw.stop()

        await self._transport.stop()

        if (td := self._temp_log_dir) is not None:
            self._temp_log_dir = None
            shutil.rmtree(td, ignore_errors=True)
