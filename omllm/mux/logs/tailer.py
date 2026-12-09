import typing as ta

from omcore.formats.json import all as json
from omcore.logs import all as logs

from .reader import LogFileReader


log = logs.get_module_logger(globals())


##


class JsonlTailer:
    """
    Discovers and incrementally tails an append-only JSONL session file.

    Handles partial trailing writes across poll cycles and file discovery after the harness creates its session file.
    """

    def __init__(
            self,
            reader: LogFileReader,
            *,
            root_path: str,
            min_mtime: float = 0.,
            explicit_file: str | None = None,
    ) -> None:
        super().__init__()

        self._reader = reader
        self._root_path = root_path
        self._min_mtime = min_mtime
        self._active_file: str | None = explicit_file
        self._offset = 0
        self._partial = b''

    @property
    def active_file(self) -> str | None:
        return self._active_file

    @property
    def offset(self) -> int:
        return self._offset

    async def _discover_file(self) -> str | None:
        files = await self._reader.list_jsonl_files(self._root_path)
        if not files:
            return None

        for info in files:
            if info.mtime >= self._min_mtime:
                return info.path
        return None

    async def poll(self) -> list[dict[str, ta.Any]]:
        if self._active_file is None:
            self._active_file = await self._discover_file()
            if self._active_file is None:
                return []

        data, size = await self._reader.read_from(self._active_file, self._offset)
        if size < self._offset:
            # File truncated or replaced.
            self._offset = 0
            self._partial = b''
            data, size = await self._reader.read_from(self._active_file, 0)

        if not data:
            return []

        self._offset += len(data)
        buf = self._partial + data
        lines = buf.split(b'\n')
        self._partial = lines.pop()  # Keep incomplete tail for next poll.

        objs: list[dict[str, ta.Any]] = []
        for raw in lines:
            stripped = raw.strip()
            if not stripped:
                continue
            try:
                parsed = json.loads(stripped.decode('utf-8', errors='replace'))
            except Exception as e:  # noqa: BLE001
                log.debug('Skipping malformed JSONL line in %s: %r', self._active_file, e)
                continue
            if isinstance(parsed, dict):
                objs.append(parsed)

        return objs
