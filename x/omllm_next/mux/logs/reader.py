import abc
import asyncio
import os
import os.path
import typing as ta

from omcore import dataclasses as dc
from omcore import lang

from ..docker.commands import build_docker_list_files_argv
from ..docker.commands import build_docker_read_file_argv
from ..docker.pathmap import ContainerPathMapper
from ..docker.runner import DockerCli
from ..docker.runner import SubprocessDockerCli
from ..types.specs import DockerExecutionTarget


##


@ta.final
@dc.dataclass(frozen=True, kw_only=True)
class LogFileInfo(lang.Final):
    path: str
    mtime: float
    size: int


class LogFileReader(lang.Abstract):
    """Abstracts discovering and incrementally reading harness JSONL session logs (local or inside Docker)."""

    @abc.abstractmethod
    def list_jsonl_files(self, root_path: str) -> ta.Awaitable[list[LogFileInfo]]:
        raise NotImplementedError

    @abc.abstractmethod
    def read_from(self, path: str, offset: int) -> ta.Awaitable[tuple[bytes, int]]:
        """Return `(new_bytes, current_file_size)` starting at `offset`."""

        raise NotImplementedError


class LocalLogFileReader(LogFileReader):
    async def list_jsonl_files(self, root_path: str) -> list[LogFileInfo]:
        if not root_path or not os.path.exists(root_path):
            return []

        if os.path.isfile(root_path):
            st = os.stat(root_path)
            return [LogFileInfo(path=root_path, mtime=st.st_mtime, size=st.st_size)]

        out: list[LogFileInfo] = []
        for dirpath, _dirnames, filenames in os.walk(root_path):
            for fname in filenames:
                if not fname.endswith('.jsonl'):
                    continue
                full = os.path.join(dirpath, fname)
                try:
                    st = os.stat(full)
                except OSError:
                    continue
                out.append(LogFileInfo(path=full, mtime=st.st_mtime, size=st.st_size))

        out.sort(key=lambda info: info.mtime, reverse=True)
        return out

    @staticmethod
    def _read_local_sync(path: str, offset: int) -> tuple[bytes, int]:
        try:
            st = os.stat(path)
        except OSError:
            return (b'', 0)

        size = st.st_size
        if size < offset:
            offset = 0
        if size == offset:
            return (b'', size)

        with open(path, 'rb') as f:
            f.seek(offset)
            data = f.read()
        return (data, size)

    async def read_from(self, path: str, offset: int) -> tuple[bytes, int]:
        return await asyncio.to_thread(self._read_local_sync, path, offset)


class DockerExecLogFileReader(LogFileReader):
    """
    Reads harness session logs from a Docker container.

    Fast path: if `ContainerPathMapper` maps the container path to a host bind mount, delegates directly to
    `LocalLogFileReader` with zero `docker exec` overhead. Otherwise polls inside the container via `docker exec`.
    """

    def __init__(
            self,
            target: DockerExecutionTarget,
            *,
            cli: DockerCli | None = None,
            local_reader: LocalLogFileReader | None = None,
    ) -> None:
        super().__init__()

        self._target = target
        self._cli = cli if cli is not None else SubprocessDockerCli()
        self._local = local_reader if local_reader is not None else LocalLogFileReader()
        self._mapper = ContainerPathMapper(target.mounts)

    async def list_jsonl_files(self, root_path: str) -> list[LogFileInfo]:
        if (host_root := self._mapper.container_to_host(root_path)) is not None:
            return await self._local.list_jsonl_files(host_root)

        res = await self._cli.run(
            build_docker_list_files_argv(self._target, root_path, pattern='*.jsonl'),
            timeout_s=10.,
        )
        if res.returncode != 0:
            return []

        out: list[LogFileInfo] = []
        for line in res.stdout_text.splitlines():
            parts = line.strip().split(' ', 2)
            if len(parts) != 3:
                continue
            try:
                mtime = float(parts[0])
                size = int(parts[1])
            except ValueError:
                continue
            out.append(LogFileInfo(path=parts[2], mtime=mtime, size=size))

        out.sort(key=lambda info: info.mtime, reverse=True)
        return out

    async def read_from(self, path: str, offset: int) -> tuple[bytes, int]:
        if os.path.exists(path):
            return await self._local.read_from(path, offset)
        if (host_path := self._mapper.container_to_host(path)) is not None:
            return await self._local.read_from(host_path, offset)

        res = await self._cli.run(
            build_docker_read_file_argv(self._target, path, offset=offset),
            timeout_s=10.,
        )
        if res.returncode != 0:
            return (b'', offset)
        return (res.stdout, offset + len(res.stdout))
