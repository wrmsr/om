import abc
import asyncio
import subprocess
import typing as ta

from omcore import dataclasses as dc
from omcore import lang
from omcore.logs import all as logs

from ..types.errors import DockerError
from ..types.specs import ContainerLifecycleMode
from ..types.specs import DockerExecutionTarget
from .commands import build_docker_create_argv
from .commands import build_docker_inspect_running_argv
from .commands import build_docker_rm_argv
from .commands import build_docker_start_argv
from .commands import build_docker_stop_argv


log = logs.get_module_logger(globals())


##


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class DockerCommandResult(lang.Final):
    argv: ta.Sequence[str]
    returncode: int
    stdout: bytes
    stderr: bytes

    @property
    def stdout_text(self) -> str:
        return self.stdout.decode('utf-8', errors='replace')

    @property
    def stderr_text(self) -> str:
        return self.stderr.decode('utf-8', errors='replace')


class DockerCli(lang.Abstract):
    """Thin injectable seam around invoking the `docker` CLI."""

    @abc.abstractmethod
    def run(
            self,
            argv: ta.Sequence[str],
            *,
            timeout_s: float = 30.,
    ) -> ta.Awaitable[DockerCommandResult]:
        raise NotImplementedError


class SubprocessDockerCli(DockerCli):
    async def run(
            self,
            argv: ta.Sequence[str],
            *,
            timeout_s: float = 30.,
    ) -> DockerCommandResult:
        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        except OSError as e:
            raise DockerError(f'Failed to execute {argv[0]!r}: {e}') from e

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
        except TimeoutError as e:
            proc.kill()
            await proc.wait()
            raise DockerError(f'Docker command timed out after {timeout_s}s: {argv}') from e

        return DockerCommandResult(
            argv=tuple(argv),
            returncode=proc.returncode if proc.returncode is not None else -1,
            stdout=stdout,
            stderr=stderr,
        )


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class PreparedContainer(lang.Final):
    target: DockerExecutionTarget
    owned: bool


class ContainerManager:
    """
    Manages Docker container lifecycle for `DockerExecutionTarget` sessions.

    Supports both attaching to an already-running long-lived `dockerdev` container (`ATTACH_EXISTING`) and spinning up
    a dedicated per-session container (`EPHEMERAL_SESSION`) that is torn down when the session stops.
    """

    def __init__(self, cli: DockerCli | None = None) -> None:
        super().__init__()

        self._cli = cli if cli is not None else SubprocessDockerCli()

    @property
    def cli(self) -> DockerCli:
        return self._cli

    async def prepare(
            self,
            session_id: str,
            target: DockerExecutionTarget,
    ) -> PreparedContainer:
        if target.lifecycle_mode == ContainerLifecycleMode.ATTACH_EXISTING:
            res = await self._cli.run(build_docker_inspect_running_argv(target))
            if res.returncode != 0:
                raise DockerError(
                    f'Docker container {target.container!r} not found or inaccessible: {res.stderr_text.strip()}',
                )
            if res.stdout_text.strip().lower() != 'true':
                raise DockerError(
                    f'Docker container {target.container!r} is not running (state={res.stdout_text.strip()!r})',
                )
            return PreparedContainer(target=target, owned=False)

        create_res = await self._cli.run(
            build_docker_create_argv(target, label_session_id=session_id),
            timeout_s=60.,
        )
        if create_res.returncode != 0:
            raise DockerError(
                f'Failed to create docker container {target.container!r}: {create_res.stderr_text.strip()}',
            )

        start_res = await self._cli.run(build_docker_start_argv(target), timeout_s=30.)
        if start_res.returncode != 0:
            await self._cli.run(build_docker_rm_argv(target, force=True), timeout_s=15.)
            raise DockerError(
                f'Failed to start docker container {target.container!r}: {start_res.stderr_text.strip()}',
            )

        return PreparedContainer(target=target, owned=True)

    async def teardown(self, prepared: PreparedContainer) -> None:
        if not prepared.owned or prepared.target.keep_container:
            return

        stop_res = await self._cli.run(build_docker_stop_argv(prepared.target), timeout_s=20.)
        if stop_res.returncode != 0:
            log.warning(
                'docker stop %s exited %s: %s',
                prepared.target.container,
                stop_res.returncode,
                stop_res.stderr_text.strip(),
            )

        rm_res = await self._cli.run(build_docker_rm_argv(prepared.target, force=True), timeout_s=20.)
        if rm_res.returncode != 0:
            log.warning(
                'docker rm -f %s exited %s: %s',
                prepared.target.container,
                rm_res.returncode,
                rm_res.stderr_text.strip(),
            )
