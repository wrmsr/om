import asyncio
import contextlib
import socket
import typing as ta

from omcore import check
from omcore import dataclasses as dc
from omcore import lang
from omcore.http import asgi
from omcore.http.pipelines.requests import FullIoPipelineHttpRequest
from omcore.http.pipelines.servers.apps.asgi import AsgiIoPipelineHandler
from omcore.http.pipelines.servers.requests import IoPipelineHttpRequestAggregatorDecoder
from omcore.http.pipelines.servers.requests import IoPipelineHttpRequestDecoder
from omcore.http.pipelines.servers.responses import IoPipelineHttpResponseChunker
from omcore.http.pipelines.servers.responses import IoPipelineHttpResponseEncoder
from omcore.io.pipelines.core import IoPipeline
from omcore.io.pipelines.core import IoPipelineHandler
from omcore.io.pipelines.core import IoPipelineHandlerContext
from omcore.io.pipelines.core import IoPipelineHandlerNotification
from omcore.io.pipelines.core import IoPipelineHandlerNotifications
from omcore.io.pipelines.drivers.asyncio.streams import PollAsyncioStreamIoPipelineDriver
from omcore.io.pipelines.flow.stub import StubIoPipelineFlowService
from omcore.io.pipelines.sched.types import IoPipelineScheduling
from omcore.logs import all as logs


log = logs.get_module_logger(globals())


##


@ta.final
@dc.dataclass(frozen=True)
class MuxServerAddress(lang.Final):
    host: str
    port: int

    @property
    def url(self) -> str:
        host = f'[{self.host}]' if ':' in self.host else self.host
        return f'http://{host}:{self.port}'


def bind_mux_server_socket(host: str, port: int) -> socket.socket:
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE)
    family, type_, proto, _, sockaddr = infos[0]

    sock = socket.socket(family, type_, proto)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(sockaddr)
        sock.listen()
        sock.setblocking(False)
    except BaseException:
        sock.close()
        raise

    return sock


def get_mux_server_socket_address(sock: socket.socket) -> MuxServerAddress:
    host, port, *_ = sock.getsockname()
    return MuxServerAddress(host, port)


class _RequestReadTimeoutHandler(IoPipelineHandler):
    def __init__(self, timeout_s: float) -> None:
        super().__init__()

        check.arg(timeout_s > 0)
        self._timeout_s = timeout_s
        self._handle: IoPipelineScheduling.Handle | None = None
        self._received = False

    def _cancel(self) -> None:
        if (handle := self._handle) is not None:
            self._handle = None
            handle.cancel()

    def on_timeout(self, ctx: IoPipelineHandlerContext) -> None:
        self._handle = None
        if not self._received:
            ctx.feed_final_output()

    def notify(self, ctx: IoPipelineHandlerContext, no: IoPipelineHandlerNotification) -> None:
        if isinstance(no, IoPipelineHandlerNotifications.Added):
            self._handle = ctx.services[IoPipelineScheduling].schedule_context(
                ctx.ref,
                self._timeout_s,
                lambda ctx2: check.isinstance(
                    ctx2.handler,
                    _RequestReadTimeoutHandler,
                ).on_timeout(ctx2),
            )
        elif isinstance(no, IoPipelineHandlerNotifications.Removed):
            self._cancel()

    def inbound(self, ctx: IoPipelineHandlerContext, msg: ta.Any) -> None:
        if isinstance(msg, FullIoPipelineHttpRequest):
            self._received = True
            self._cancel()
        ctx.feed_in(msg)


class MuxHttpServer:
    """Zero-dependency asyncio ASGI HTTP/SSE server powered by `omcore.io.pipelines`."""

    def __init__(
            self,
            *,
            app: asgi.App,
            sock: socket.socket,
            request_read_timeout_s: float = 30.,
    ) -> None:
        super().__init__()

        self._app = app
        self._sock = sock
        self._address = get_mux_server_socket_address(sock)
        self._request_read_timeout_s = request_read_timeout_s
        self._server: asyncio.Server | None = None
        self._handlers: set[asyncio.Task[None]] = set()

    @property
    def address(self) -> MuxServerAddress:
        return self._address

    def _build_pipeline_spec(
            self,
            *,
            server_address: ta.Any = None,
            client_address: ta.Any = None,
    ) -> IoPipeline.Spec:
        return IoPipeline.Spec(
            [
                IoPipelineHttpRequestDecoder(),
                IoPipelineHttpRequestAggregatorDecoder(),
                _RequestReadTimeoutHandler(self._request_read_timeout_s),
                IoPipelineHttpResponseEncoder(),
                IoPipelineHttpResponseChunker(),
                AsgiIoPipelineHandler(
                    self._app,
                    server_address=server_address,
                    client_address=client_address,
                ),
            ],
            services=[
                StubIoPipelineFlowService(),
            ],
        )

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = check.not_none(asyncio.current_task())
        self._handlers.add(task)
        try:
            drv = PollAsyncioStreamIoPipelineDriver(
                self._build_pipeline_spec(
                    server_address=writer.get_extra_info('sockname'),
                    client_address=writer.get_extra_info('peername'),
                ),
                reader,
                writer,
            )
            await drv.loop_until_done()
        except ConnectionError as e:
            log.debug('Client connection closed: %r', e)
        except Exception:  # noqa: BLE001
            log.exception('Unhandled error in mux HTTP connection')
        finally:
            self._handlers.discard(task)

    async def start(self) -> None:
        check.none(self._server)
        self._server = await asyncio.start_server(self._handle_client, sock=self._sock)

    async def stop(self, *, grace_s: float = 0.5) -> None:
        srv = self._server
        self._server = None
        if srv is not None:
            srv.close()

        if self._handlers:
            pending = list(self._handlers)
            _done, still = await asyncio.wait(pending, timeout=grace_s)
            for task in still:
                task.cancel()
            if still:
                await asyncio.gather(*still, return_exceptions=True)

        if srv is not None:
            with contextlib.suppress(Exception):
                await srv.wait_closed()

        with contextlib.suppress(OSError):
            self._sock.close()
