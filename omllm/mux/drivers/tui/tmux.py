"""
Real `tmux`-backed interactive TUI transport.

Launches each harness in a detached tmux session (running locally or running `docker exec -it <container> ...` inside
the pane), allowing users to `tmux attach` at any time for live inspection/debugging while `omllm.mux` drives input
and scrapes ANSI pane state.
"""
import asyncio
import contextlib
import re
import shlex
import subprocess
import typing as ta

from omcore.logs import all as logs

from ...docker.commands import build_docker_exec_argv
from ...docker.runner import ContainerManager
from ...docker.runner import PreparedContainer
from ...types.errors import DriverError
from ...types.ids import short_id
from ...types.specs import DockerExecutionTarget
from ...types.specs import ExecutionTarget
from .transport import CapturedPane
from .transport import TuiTransport


log = logs.get_module_logger(globals())


##


_TMUX_NAME_BAD_RE = re.compile(r'[^a-zA-Z0-9_-]+')


def make_tmux_session_name(name: str, session_id: str) -> str:
    slug = _TMUX_NAME_BAD_RE.sub('-', name).strip('-')[:24] or 'sess'
    return f'mux-{slug}-{short_id(session_id, 6)}'


class TmuxTuiTransport(TuiTransport):
    def __init__(
            self,
            *,
            session_id: str,
            session_name: str,
            argv: ta.Sequence[str],
            cwd: str,
            target: ExecutionTarget,
            env: ta.Mapping[str, str] | None = None,
            rows: int = 40,
            cols: int = 120,
            term: str = 'xterm-256color',
            tmux_bin: str = 'tmux',
            tmux_socket: str | None = None,
            container_manager: ContainerManager | None = None,
    ) -> None:
        super().__init__()

        self._session_id = session_id
        self._tmux_name = make_tmux_session_name(session_name, session_id)
        self._argv = tuple(argv)
        self._cwd = cwd
        self._target = target
        self._env = dict(env or {})
        self._rows = rows
        self._cols = cols
        self._term = term
        self._tmux_bin = tmux_bin
        self._tmux_socket = tmux_socket
        self._container_manager = container_manager if container_manager is not None else ContainerManager()

        self._prepared_container: PreparedContainer | None = None
        self._started = False
        self._stopped = False
        self._on_exit: ta.Callable[[int | None], None] | None = None
        self._exit_reported = False

    @property
    def streams_raw_bytes(self) -> bool:
        return False

    @property
    def tmux_session_name(self) -> str:
        return self._tmux_name

    def _base_cmd(self) -> list[str]:
        cmd = [self._tmux_bin]
        if self._tmux_socket:
            cmd.extend(['-L', self._tmux_socket])
        return cmd

    async def _run_tmux(
            self,
            *args: str,
            stdin_data: bytes | None = None,
            timeout_s: float = 10.,
            check_rc: bool = True,
    ) -> tuple[int, bytes, bytes]:
        cmd = [*self._base_cmd(), *args]
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=subprocess.PIPE if stdin_data is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        except OSError as e:
            raise DriverError(f'Failed to invoke tmux ({cmd[0]!r}): {e}') from e

        try:
            out, err = await asyncio.wait_for(proc.communicate(stdin_data), timeout=timeout_s)
        except TimeoutError as e:
            proc.kill()
            await proc.wait()
            raise DriverError(f'tmux command timed out: {cmd}') from e

        rc = proc.returncode if proc.returncode is not None else -1
        if check_rc and rc != 0:
            raise DriverError(
                f'tmux command failed (rc={rc}): {" ".join(cmd)}: {err.decode("utf-8", errors="replace").strip()}',
            )
        return (rc, out, err)

    def _build_pane_shell_command(self) -> str:
        extra_env = dict(self._env)
        extra_env.setdefault('TERM', self._term)

        if isinstance(self._target, DockerExecutionTarget):
            exec_argv = build_docker_exec_argv(
                self._target,
                self._argv,
                interactive=True,
                tty=True,
                cwd=self._target.workdir or self._cwd,
                env=extra_env,
            )
            return shlex.join(exec_argv)

        # Prefix with `env K=V ...` so environment works consistently across all tmux versions.
        if extra_env:
            env_prefix = ['env', *(f'{k}={v}' for k, v in extra_env.items())]
            return shlex.join([*env_prefix, *self._argv])
        return shlex.join(self._argv)

    async def start(
            self,
            *,
            on_output: ta.Callable[[bytes], None],
            on_exit: ta.Callable[[int | None], None],
    ) -> None:
        _ = on_output
        self._on_exit = on_exit

        if isinstance(self._target, DockerExecutionTarget):
            self._prepared_container = await self._container_manager.prepare(
                self._session_id,
                self._target,
            )

        pane_cmd = self._build_pane_shell_command()
        new_args = [
            'new-session',
            '-d',
            '-s',
            self._tmux_name,
            '-x',
            str(self._cols),
            '-y',
            str(self._rows),
        ]
        if not isinstance(self._target, DockerExecutionTarget):
            new_args.extend(['-c', self._cwd])
        new_args.append(pane_cmd)

        try:
            await self._run_tmux(*new_args)
            # Keep dead pane inspectable so we observe exit status cleanly.
            await self._run_tmux('set-option', '-t', self._tmux_name, 'remain-on-exit', 'on', check_rc=False)
            await self._run_tmux('set-option', '-t', self._tmux_name, 'history-limit', '4000', check_rc=False)
        except Exception:
            await self._cleanup_container()
            raise

        self._started = True

    async def send_bytes(self, data: bytes) -> None:
        if not self._started or self._stopped:
            raise DriverError('tmux transport is not running')
        text = data.decode('utf-8', errors='replace')
        if text == '\x03':
            await self.send_interrupt()
            return
        if text in ('\r', '\n'):
            await self.send_enter()
            return
        await self._run_tmux('send-keys', '-t', self._tmux_name, '-l', '--', text)

    async def send_text(self, text: str, *, bracketed_paste: bool = False) -> None:
        if not self._started or self._stopped:
            raise DriverError('tmux transport is not running')

        if bracketed_paste or '\n' in text or len(text) > 256:
            buf_name = f'b-{self._tmux_name}'
            await self._run_tmux('load-buffer', '-b', buf_name, '-', stdin_data=text.encode('utf-8'))
            paste_args = ['paste-buffer', '-d', '-b', buf_name, '-t', self._tmux_name]
            if bracketed_paste:
                paste_args.insert(1, '-p')
            await self._run_tmux(*paste_args)
        else:
            await self._run_tmux('send-keys', '-t', self._tmux_name, '-l', '--', text)

    async def send_enter(self) -> None:
        if not self._started or self._stopped:
            raise DriverError('tmux transport is not running')
        await self._run_tmux('send-keys', '-t', self._tmux_name, 'Enter')

    async def send_interrupt(self) -> None:
        if not self._started or self._stopped:
            return
        await self._run_tmux('send-keys', '-t', self._tmux_name, 'C-c', check_rc=False)

    async def resize(self, rows: int, cols: int) -> None:
        self._rows = rows
        self._cols = cols
        if not self._started or self._stopped:
            return
        await self._run_tmux(
            'resize-window',
            '-t',
            self._tmux_name,
            '-x',
            str(cols),
            '-y',
            str(rows),
            check_rc=False,
        )

    async def capture_pane(self) -> CapturedPane | None:
        if not self._started or self._stopped:
            return None

        meta_fmt = '#{cursor_x}\t#{cursor_y}\t#{pane_dead}\t#{pane_dead_status}\t#{alternate_on}\t#{pane_title}'
        rc_m, out_m, _ = await self._run_tmux(
            'display-message',
            '-p',
            '-t',
            self._tmux_name,
            meta_fmt,
            check_rc=False,
        )
        if rc_m != 0:
            if not self._exit_reported:
                self._exit_reported = True
                if self._on_exit is not None:
                    self._on_exit(None)
            return None

        parts = out_m.decode('utf-8', errors='replace').rstrip('\r\n').split('\t')
        cursor_col = int(parts[0]) if len(parts) > 0 and parts[0].isdigit() else 0
        cursor_row = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
        dead = len(parts) > 2 and parts[2] == '1'
        exit_code: int | None = None
        if len(parts) > 3 and parts[3].lstrip('-').isdigit():
            exit_code = int(parts[3])
        in_alt = len(parts) > 4 and parts[4] == '1'
        title = parts[5] if len(parts) > 5 and parts[5] else None

        rc_v, out_v, _ = await self._run_tmux(
            'capture-pane',
            '-t',
            self._tmux_name,
            '-e',
            '-p',
            '-J',
            check_rc=False,
        )
        ansi_screen = out_v.decode('utf-8', errors='replace') if rc_v == 0 else ''

        rc_h, out_h, _ = await self._run_tmux(
            'capture-pane',
            '-t',
            self._tmux_name,
            '-p',
            '-J',
            '-S',
            '-400',
            check_rc=False,
        )
        plain_history = out_h.decode('utf-8', errors='replace').splitlines() if rc_h == 0 else []

        if dead and not self._exit_reported:
            self._exit_reported = True
            if self._on_exit is not None:
                self._on_exit(exit_code)

        return CapturedPane(
            ansi_screen=ansi_screen,
            plain_history_lines=tuple(plain_history),
            cursor_row=cursor_row,
            cursor_col=cursor_col,
            in_alt_screen=in_alt,
            title=title,
            dead=dead,
            exit_code=exit_code,
        )

    def attach_command(self) -> ta.Sequence[str] | None:
        return (*self._base_cmd(), 'attach-session', '-t', self._tmux_name)

    async def _cleanup_container(self) -> None:
        if (prep := self._prepared_container) is not None:
            self._prepared_container = None
            with contextlib.suppress(Exception):
                await self._container_manager.teardown(prep)

    async def stop(self) -> None:
        self._stopped = True
        if self._started:
            self._started = False
            with contextlib.suppress(Exception):
                await self._run_tmux('kill-session', '-t', self._tmux_name, check_rc=False)
        await self._cleanup_container()
