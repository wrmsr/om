import asyncio
import contextlib
import errno
import os
import signal
import typing as ta

from omcore.logs import all as logs
from omllm.core.processes.managers.pty import open_pty
from omllm.core.processes.managers.pty import set_winsize

from ...docker.commands import build_docker_exec_argv
from ...docker.runner import ContainerManager
from ...docker.runner import PreparedContainer
from ...types.errors import DriverError
from ...types.specs import DockerExecutionTarget
from ...types.specs import ExecutionTarget
from .transport import CapturedPane
from .transport import TuiTransport


log = logs.get_module_logger(globals())


##


class PtyTuiTransport(TuiTransport):
    """
    Direct pseudo-terminal transport using `omllm.core.processes.managers.pty`.

    Works locally or inside a Docker container (via `docker exec -i -t`). Streams raw PTY output directly to the
    caller's `TerminalEmulator`.
    """

    def __init__(
            self,
            *,
            session_id: str,
            argv: ta.Sequence[str],
            cwd: str,
            target: ExecutionTarget,
            env: ta.Mapping[str, str] | None = None,
            rows: int = 40,
            cols: int = 120,
            term: str = 'xterm-256color',
            container_manager: ContainerManager | None = None,
    ) -> None:
        super().__init__()

        self._session_id = session_id
        self._argv = tuple(argv)
        self._cwd = cwd
        self._target = target
        self._env = dict(env or {})
        self._rows = rows
        self._cols = cols
        self._term = term
        self._container_manager = container_manager if container_manager is not None else ContainerManager()

        self._prepared_container: PreparedContainer | None = None
        self._master_fd: int | None = None
        self._proc: asyncio.subprocess.Process | None = None
        self._wait_task: asyncio.Task[None] | None = None
        self._on_output: ta.Callable[[bytes], None] | None = None
        self._on_exit: ta.Callable[[int | None], None] | None = None
        self._closed = False

    @property
    def streams_raw_bytes(self) -> bool:
        return True

    def _build_spawn_args(self) -> tuple[list[str], str | None, dict[str, str] | None]:
        extra_env = dict(self._env)
        extra_env.setdefault('TERM', self._term)
        extra_env.setdefault('COLUMNS', str(self._cols))
        extra_env.setdefault('LINES', str(self._rows))

        if isinstance(self._target, DockerExecutionTarget):
            argv = build_docker_exec_argv(
                self._target,
                self._argv,
                interactive=True,
                tty=True,
                cwd=self._target.workdir or self._cwd,
                env=extra_env,
            )
            return (argv, None, None)

        full_env = dict(os.environ)
        full_env.update(extra_env)
        return (list(self._argv), self._cwd, full_env)

    def _on_master_readable(self) -> None:
        fd = self._master_fd
        if fd is None:
            return
        try:
            data = os.read(fd, 65536)
        except OSError as e:
            if e.errno in (errno.EIO, errno.EBADF, errno.EAGAIN):
                if e.errno != errno.EAGAIN:
                    self._remove_reader()
                return
            log.debug('PTY read error on session %s: %r', self._session_id, e)
            self._remove_reader()
            return

        if not data:
            self._remove_reader()
            return

        if self._on_output is not None:
            self._on_output(data)

    def _remove_reader(self) -> None:
        if (fd := self._master_fd) is not None:
            with contextlib.suppress(Exception):
                asyncio.get_running_loop().remove_reader(fd)

    async def _watch_exit(self, proc: asyncio.subprocess.Process) -> None:
        try:
            rc = await proc.wait()
        except asyncio.CancelledError:
            return
        # Allow any last buffered PTY bytes to flush before notifying exit.
        await asyncio.sleep(0.05)
        if not self._closed and self._on_exit is not None:
            self._on_exit(rc)

    async def start(
            self,
            *,
            on_output: ta.Callable[[bytes], None],
            on_exit: ta.Callable[[int | None], None],
    ) -> None:
        self._on_output = on_output
        self._on_exit = on_exit

        if isinstance(self._target, DockerExecutionTarget):
            self._prepared_container = await self._container_manager.prepare(
                self._session_id,
                self._target,
            )

        master, slave = open_pty()
        try:
            set_winsize(slave, self._rows, self._cols)
            os.set_blocking(master, False)

            argv, cwd, env = self._build_spawn_args()
            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdin=slave,
                stdout=slave,
                stderr=slave,
                cwd=cwd,
                env=env,
                start_new_session=True,
            )
        except Exception as e:
            os.close(master)
            os.close(slave)
            await self._cleanup_container()
            raise DriverError(f'Failed to start PTY command {self._argv!r}: {e}') from e

        os.close(slave)
        self._master_fd = master
        self._proc = proc

        loop = asyncio.get_running_loop()
        loop.add_reader(master, self._on_master_readable)
        self._wait_task = asyncio.create_task(self._watch_exit(proc))

    async def send_bytes(self, data: bytes) -> None:
        fd = self._master_fd
        if fd is None or self._closed:
            raise DriverError('PTY transport is closed')
        view = memoryview(data)
        sent = 0
        while sent < len(view):
            try:
                n = os.write(fd, view[sent:])
                sent += n
            except BlockingIOError:
                await asyncio.sleep(0.01)

    async def send_text(self, text: str, *, bracketed_paste: bool = False) -> None:
        payload = text.encode('utf-8')
        if bracketed_paste or '\n' in text:
            payload = b'\x1b[200~' + payload + b'\x1b[201~'
        await self.send_bytes(payload)

    async def send_enter(self) -> None:
        await self.send_bytes(b'\r')

    async def send_interrupt(self) -> None:
        with contextlib.suppress(Exception):
            await self.send_bytes(b'\x03')
        if self._proc is not None and self._proc.returncode is None:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(self._proc.pid, signal.SIGINT)

    async def resize(self, rows: int, cols: int) -> None:
        self._rows = rows
        self._cols = cols
        if (fd := self._master_fd) is not None and not self._closed:
            with contextlib.suppress(OSError):
                set_winsize(fd, rows, cols)

    async def capture_pane(self) -> CapturedPane | None:
        return None

    def attach_command(self) -> ta.Sequence[str] | None:
        return None

    async def _cleanup_container(self) -> None:
        if (prep := self._prepared_container) is not None:
            self._prepared_container = None
            with contextlib.suppress(Exception):
                await self._container_manager.teardown(prep)

    async def stop(self) -> None:
        self._closed = True
        self._remove_reader()

        if (wt := self._wait_task) is not None:
            self._wait_task = None
            wt.cancel()
            with contextlib.suppress(BaseException):
                await wt

        if (proc := self._proc) is not None:
            self._proc = None
            if proc.returncode is None:
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(proc.pid, signal.SIGTERM)
                try:
                    await asyncio.wait_for(proc.wait(), timeout=2.)
                except TimeoutError:
                    with contextlib.suppress(ProcessLookupError, PermissionError):
                        os.killpg(proc.pid, signal.SIGKILL)
                    with contextlib.suppress(Exception):
                        await proc.wait()

        if (fd := self._master_fd) is not None:
            self._master_fd = None
            with contextlib.suppress(OSError):
                os.close(fd)

        await self._cleanup_container()
