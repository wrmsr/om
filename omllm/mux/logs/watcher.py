import asyncio
import contextlib

from omcore.logs import all as logs

from ..hub.drivers import DriverCallbacks
from .parsers import SessionLogParser
from .tailer import JsonlTailer


log = logs.get_module_logger(globals())


##


class SessionLogWatcher:
    """Async polling loop forwarding new JSONL session records into `DriverCallbacks`."""

    def __init__(
            self,
            tailer: JsonlTailer,
            parser: SessionLogParser,
            callbacks: DriverCallbacks,
            *,
            poll_interval_s: float = 0.25,
    ) -> None:
        super().__init__()

        self._tailer = tailer
        self._parser = parser
        self._callbacks = callbacks
        self._poll_interval_s = poll_interval_s

        self._task: asyncio.Task[None] | None = None
        self._output_counter = 0

    @property
    def active_file(self) -> str | None:
        return self._tailer.active_file

    @property
    def output_counter(self) -> int:
        """Monotonically increments whenever the JSONL log emits assistant or tool events."""

        return self._output_counter

    async def poll_once(self) -> int:
        objs = await self._tailer.poll()
        emitted = 0
        for obj in objs:
            if self._parser.parse(obj, self._callbacks):
                emitted += 1
                self._output_counter += 1
        return emitted

    async def _run(self) -> None:
        try:
            while True:
                try:
                    await self.poll_once()
                except Exception as e:  # noqa: BLE001
                    log.debug('SessionLogWatcher poll error: %r', e)
                await asyncio.sleep(self._poll_interval_s)
        except asyncio.CancelledError:
            return

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if (task := self._task) is not None:
            self._task = None
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
