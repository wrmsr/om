# ruff: noqa: UP006 UP007 UP037 UP045
import collections
import dataclasses as dc
import errno
import os
import socket
import stat
import time
import typing as ta

from omcore.http.headers import HttpHeaders
from omcore.http.pipelines.requests import FullIoPipelineHttpRequest
from omcore.http.pipelines.requests import IoPipelineHttpRequestAborted
from omcore.http.pipelines.responses import FullIoPipelineHttpResponse
from omcore.http.pipelines.responses import IoPipelineHttpResponseBodyData
from omcore.http.pipelines.responses import IoPipelineHttpResponseEnd
from omcore.http.pipelines.responses import IoPipelineHttpResponseHead
from omcore.http.pipelines.servers.requests import IoPipelineHttpRequestAggregatorDecoder
from omcore.http.pipelines.servers.requests import IoPipelineHttpRequestDecoder
from omcore.http.pipelines.servers.responses import IoPipelineHttpResponseChunker
from omcore.http.pipelines.servers.responses import IoPipelineHttpResponseEncoder
from omcore.io.fdio.handlers import ServerSocketFdioHandler
from omcore.io.fdio.manager import FdioManager
from omcore.io.pipelines.core import IoPipeline
from omcore.io.pipelines.core import IoPipelineHandler
from omcore.io.pipelines.core import IoPipelineHandlerContext
from omcore.io.pipelines.core import IoPipelineHandlerNotification
from omcore.io.pipelines.core import IoPipelineHandlerNotifications
from omcore.io.pipelines.core import IoPipelineMessages
from omcore.io.pipelines.drivers.fdio.sockets import IoPipelineDriverSocketFdioHandler
from omcore.io.pipelines.flow.types import IoPipelineFlow
from omcore.io.pipelines.flow.types import IoPipelineFlowMessages
from omcore.io.streambufs.utils import ByteStreamBuffers
from omcore.logs.modules import get_module_logger
from omcore.sockets.addresses import SocketAddress

from ..configs.models import ApiConfig
from ..handoff.spi import HandoffExportContext
from ..handoff.spi import HandoffParticipant
from ..handoff.spi import HandoffRestoreContext
from ..handoff.spi import HandoffSection
from ..handoff.spi import HandoffSectionError
from .api import ApiApplication
from .api import ApiRequest
from .api import ApiResponse
from .api import ApiStreamResponse
from .api import ApiStreamSubscription
from .configs import ConfigPreparedChange


##


_HTTP_LOG = get_module_logger(globals())

_HTTP_ACCEPT_RETRY_SECS = 1.
_HTTP_ACCEPT_EXHAUSTION_ERRNOS = frozenset({errno.EMFILE, errno.ENFILE, errno.ENOBUFS, errno.ENOMEM})


@dc.dataclass(frozen=True)
class HttpStreamPush(IoPipelineHandlerNotification):
    data: bytes


class HttpConnectionIoPipelineHandler(IoPipelineHandler):
    def __init__(
            self,
            application: ApiApplication,
            queue_capacity_bytes: int,
    ) -> None:
        super().__init__()
        if queue_capacity_bytes < 1:
            raise ValueError(queue_capacity_bytes)
        self._application = application
        self._queue_capacity_bytes = queue_capacity_bytes
        self._pending: ta.Deque[bytes] = collections.deque()
        self._pending_bytes = 0
        self._dropped_items = 0
        self._dropped_bytes = 0
        self._paused = False
        self._pump_scheduled = False
        self._responded = False
        self._stream_response: ta.Optional[ApiStreamResponse] = None
        self._subscription: ta.Optional[ApiStreamSubscription] = None

    def _close_subscription(self) -> None:
        if self._subscription is not None:
            self._subscription.close()
            self._subscription = None

    def _enqueue(self, data: bytes) -> None:
        if not data:
            return
        if len(data) > self._queue_capacity_bytes:
            self._dropped_items += 1
            self._dropped_bytes += len(data)
            return
        while self._pending and self._pending_bytes + len(data) > self._queue_capacity_bytes:
            dropped = self._pending.popleft()
            self._pending_bytes -= len(dropped)
            self._dropped_items += 1
            self._dropped_bytes += len(dropped)
        self._pending.append(data)
        self._pending_bytes += len(data)

    def _schedule_pump(self, ctx: IoPipelineHandlerContext) -> None:
        if self._pump_scheduled or self._paused:
            return
        if not self._pending and not self._dropped_items:
            return
        self._pump_scheduled = True

        def pump(deferred_ctx: IoPipelineHandlerContext) -> None:
            self._pump_scheduled = False
            self._pump(deferred_ctx)

        ctx.defer(pump)

    def _pump(self, ctx: IoPipelineHandlerContext) -> None:
        if self._paused:
            return
        response = self._stream_response
        if response is None:
            return
        emitted_bytes = 0
        if self._dropped_items:
            gap = response.stream.gap(self._dropped_items, self._dropped_bytes)
            self._dropped_items = 0
            self._dropped_bytes = 0
            ctx.feed_out(IoPipelineHttpResponseBodyData(gap))
            emitted_bytes += len(gap)
        while self._pending and emitted_bytes < 32 * 1024:
            data = self._pending.popleft()
            self._pending_bytes -= len(data)
            ctx.feed_out(IoPipelineHttpResponseBodyData(data))
            emitted_bytes += len(data)
        if emitted_bytes:
            ctx.feed_out(IoPipelineFlowMessages.FlushOutput())
        self._schedule_pump(ctx)

    def _begin_stream(
            self,
            ctx: IoPipelineHandlerContext,
            response: ApiStreamResponse,
    ) -> None:
        self._stream_response = response
        headers = HttpHeaders([
            ('Content-Type', response.stream.content_type),
            ('Transfer-Encoding', 'chunked'),
            ('Cache-Control', 'no-store'),
            ('Connection', 'close'),
            *response.headers.items(),
        ])
        ctx.feed_out(IoPipelineHttpResponseHead(
            status=response.status,
            reason=IoPipelineHttpResponseHead.get_reason_phrase(response.status),
            headers=headers,
        ))
        for data in response.stream.initial():
            self._enqueue(data)

        handler_ref = ctx.ref

        def on_data(data: bytes) -> None:
            if handler_ref.invalidated or not handler_ref.pipeline.is_ready:
                return
            handler_ref.pipeline.notify(handler_ref, HttpStreamPush(data))

        self._subscription = response.stream.subscribe(on_data)
        self._schedule_pump(ctx)

    @staticmethod
    def _send_response(ctx: IoPipelineHandlerContext, response: ApiResponse) -> None:
        ctx.feed_out(FullIoPipelineHttpResponse.simple(
            status=response.status,
            content_type=response.content_type,
            body=response.body,
            connection='close',
            headers=response.headers,
        ))
        ctx.feed_final_output()

    def inbound(self, ctx: IoPipelineHandlerContext, msg: ta.Any) -> None:
        if isinstance(msg, IoPipelineMessages.InitialInput):
            ctx.feed_in(msg)
            IoPipelineFlow.maybe_ready_for_input(ctx)
            return
        if isinstance(msg, IoPipelineFlowMessages.PauseOutput):
            self._paused = True
            ctx.feed_in(msg)
            return
        if isinstance(msg, IoPipelineFlowMessages.ReadyForOutput):
            self._paused = False
            ctx.feed_in(msg)
            self._schedule_pump(ctx)
            return
        if isinstance(msg, IoPipelineMessages.FinalInput):
            self._close_subscription()
            ctx.feed_in(msg)
            if self._stream_response is not None and not ctx.pipeline.saw_final_output:
                ctx.feed_out(IoPipelineHttpResponseEnd())
                ctx.feed_final_output()
            elif not self._responded and not ctx.pipeline.saw_final_output:
                ctx.feed_final_output()
            return
        if isinstance(msg, IoPipelineHttpRequestAborted):
            if not self._responded:
                self._responded = True
                self._send_response(ctx, ApiResponse(
                    status=400,
                    body=b'{"error":{"message":"invalid HTTP request","type":"invalid_request"},"status":400}',
                ))
            return
        if not isinstance(msg, FullIoPipelineHttpRequest):
            ctx.feed_in(msg)
            return
        if self._responded:
            raise RuntimeError('HTTP connection accepts one request')
        self._responded = True
        result = self._application.handle(ApiRequest(
            method=msg.head.method,
            target=msg.head.target,
            headers={name.lower(): value for name, value in msg.head.headers.raw},
            body=bytes(ByteStreamBuffers.to_bytes(msg.body)),
        ))
        if isinstance(result, ApiResponse):
            self._send_response(ctx, result)
        elif isinstance(result, ApiStreamResponse):
            self._begin_stream(ctx, result)
        else:
            raise TypeError(result)

    def notify(self, ctx: IoPipelineHandlerContext, notification: IoPipelineHandlerNotification) -> None:
        if isinstance(notification, HttpStreamPush):
            self._enqueue(notification.data)
            self._schedule_pump(ctx)
        elif isinstance(notification, IoPipelineHandlerNotifications.Removed):
            self._close_subscription()

    @classmethod
    def build_pipeline_spec(
            cls,
            application: ApiApplication,
            queue_capacity_bytes: int,
    ) -> IoPipeline.Spec:
        return IoPipeline.Spec([
            IoPipelineHttpRequestDecoder(),
            IoPipelineHttpRequestAggregatorDecoder(),
            IoPipelineHttpResponseEncoder(),
            IoPipelineHttpResponseChunker(),
            HttpConnectionIoPipelineHandler(application, queue_capacity_bytes),
        ])


class HttpConnectionFdioHandler(IoPipelineDriverSocketFdioHandler):
    """
    A control connection is disposable. The driver fails itself and then re-raises whatever went wrong, which is the
    right report for a caller that owns one connection but must never reach the reactor every managed child shares - a
    peer that simply went away would otherwise take the manager down with it.
    """

    def on_error(self, exc: ta.Optional[BaseException] = None) -> None:
        if isinstance(exc, OSError):
            _HTTP_LOG.debug('Systevisor control connection ended: %s: %s', type(exc).__name__, exc)
        else:
            _HTTP_LOG.exception('Systevisor control connection failed', exc_info=exc)

        try:
            self.close()
        except Exception:  # noqa: BLE001
            _HTTP_LOG.exception('Systevisor control connection did not close cleanly')


class HttpListenerFdioHandler(ServerSocketFdioHandler):
    """
    Accepting can fail for reasons that say nothing about the manager's health: the peer already reset, or descriptors
    are exhausted. The latter leaves the listener readable, so accepting pauses briefly rather than spinning.
    """

    def __init__(
            self,
            sock: socket.socket,
            on_connect: ta.Callable[[socket.socket, SocketAddress], None],
    ) -> None:
        super().__init__(sock, on_connect)

        self._retry_at: ta.Optional[float] = None
        self._paused = False

    def set_paused(self, paused: bool) -> None:
        self._paused = paused

    def readable(self) -> bool:
        return not self._paused and self._retry_at is None

    def next_deadline(self) -> ta.Optional[float]:
        return self._retry_at

    def on_timeout(self) -> None:
        self._retry_at = None

    def on_readable(self) -> None:
        try:
            super().on_readable()
        except BlockingIOError:
            pass
        except OSError as exc:
            if exc.errno not in _HTTP_ACCEPT_EXHAUSTION_ERRNOS:
                _HTTP_LOG.debug('Systevisor control connection was not accepted: %s', exc)
                return
            _HTTP_LOG.warning('Systevisor control listener is pausing: %s', exc)
            self._retry_at = time.monotonic() + _HTTP_ACCEPT_RETRY_SECS
        except Exception:  # noqa: BLE001
            _HTTP_LOG.exception('Systevisor control listener failed to set up a connection')


HttpListenerKey = ta.Tuple[ta.Union[str, int], ...]  # ta.TypeAlias  # om-amalg-typing-no-move


@dc.dataclass(frozen=True)
class HttpListener:
    key: HttpListenerKey
    handler: HttpListenerFdioHandler
    family: int
    unix_socket_identity: ta.Optional[ta.Tuple[str, int, int]] = None


class HttpPreparedChange(ConfigPreparedChange):
    def __init__(
            self,
            server: 'HttpServer',
            config: ApiConfig,
            desired_keys: ta.Sequence[HttpListenerKey],
            created: ta.Mapping[HttpListenerKey, HttpListener],
            previous_unix_mode: ta.Optional[ta.Tuple[str, int]],
    ) -> None:
        super().__init__()

        self._server = server
        self._config = config
        self._desired_keys = tuple(desired_keys)
        self._created = dict(created)
        self._previous_unix_mode = previous_unix_mode
        self._finished = False

    def commit(self) -> None:
        if self._finished:
            raise RuntimeError('HTTP configuration change is already finished')
        self._server._commit_prepared(self._config, self._desired_keys, self._created)  # noqa: SLF001
        self._finished = True

    def rollback(self) -> None:
        if self._finished:
            return
        for listener in self._created.values():
            listener.handler.close()
            if listener.unix_socket_identity is not None:
                self._server._unlink_owned_unix_socket(listener.unix_socket_identity)  # noqa: SLF001
        if self._previous_unix_mode is not None:
            path, mode = self._previous_unix_mode
            try:
                os.chmod(path, mode)
            except FileNotFoundError:
                pass
        self._finished = True


class HttpServer(HandoffParticipant):
    def __init__(
            self,
            fdio_manager: FdioManager,
            application: ApiApplication,
    ) -> None:
        super().__init__()

        self._fdio_manager = fdio_manager
        self._application = application
        self._listeners: ta.Dict[HttpListenerKey, HttpListener] = {}
        self._connections: ta.Set[HttpConnectionFdioHandler] = set()
        self._queue_capacity_bytes = 1024 * 1024

    @property
    def handoff_section(self) -> str:
        return 'http'

    @property
    def handoff_order(self) -> int:
        return 95

    @property
    def handoff_critical(self) -> bool:
        return False

    def handoff_quiesce(self) -> None:
        for listener in self._listeners.values():
            listener.handler.set_paused(True)

    def handoff_unquiesce(self) -> None:
        for listener in self._listeners.values():
            listener.handler.set_paused(False)

    def handoff_export(self, ctx: HandoffExportContext) -> ta.Optional[HandoffSection]:
        if not ctx.probe:
            for connection in tuple(self._connections):
                connection.close()
            self._connections.clear()
        entries: ta.List[ta.Dict[str, ta.Any]] = []
        for idx, (key, listener) in enumerate(sorted(self._listeners.items(), key=lambda item: repr(item[0]))):
            if listener.handler.closed:
                continue
            fd_key = f'http_listener:{idx}'
            ctx.fds.register(
                fd_key,
                listener.handler.fd(),
                kind='http_listener',
                meta={'key': list(key), 'family': listener.family},
            )
            entries.append({
                'key': list(key),
                'family': listener.family,
                'fd_key': fd_key,
                'unix_socket_identity': (
                    list(listener.unix_socket_identity)
                    if listener.unix_socket_identity is not None else None
                ),
            })
        return HandoffSection(
            name=self.handoff_section,
            version=1,
            critical=False,
            data={
                'queue_capacity_bytes': self._queue_capacity_bytes,
                'listeners': entries,
            },
        )

    def handoff_validate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        if section is None:
            return
        entries = section.data.get('listeners')
        if entries is None:
            return
        if not isinstance(entries, ta.Sequence) or isinstance(entries, (str, bytes)):
            raise HandoffSectionError('http handoff listeners must be a list')
        for item in entries:
            if not isinstance(item, ta.Mapping):
                raise HandoffSectionError('http handoff listener entry must be a mapping')
            ctx.fds.require(str(item.get('fd_key')), kind='http_listener')

    def handoff_rehydrate(self, section: ta.Optional[HandoffSection], ctx: HandoffRestoreContext) -> None:
        self.handoff_validate(section, ctx)
        if section is None:
            return
        raw_cap = section.data.get('queue_capacity_bytes')
        if isinstance(raw_cap, int) and raw_cap >= 1:
            self._queue_capacity_bytes = raw_cap
        entries = section.data.get('listeners') or ()
        for item in entries:
            try:
                raw_key = item['key']
                key: HttpListenerKey = tuple(raw_key)
                family = int(item['family'])
                fd = ctx.fds.require(str(item['fd_key']), kind='http_listener').fd
                raw_uid = item.get('unix_socket_identity')
                unix_identity: ta.Optional[ta.Tuple[str, int, int]] = None
                if isinstance(raw_uid, ta.Sequence) and len(raw_uid) == 3:
                    unix_identity = (str(raw_uid[0]), int(raw_uid[1]), int(raw_uid[2]))
                sock = socket.socket(family=family, type=socket.SOCK_STREAM, fileno=fd)
                handler = HttpListenerFdioHandler(sock, self._accept)
                listener = HttpListener(key, handler, family, unix_identity)
                self._fdio_manager.register(handler)
                self._listeners[key] = listener
            except Exception:  # noqa: BLE001
                _HTTP_LOG.exception('Could not adopt inherited HTTP listener; will bind fresh')

    @property
    def started(self) -> bool:
        return bool(self._listeners)

    @staticmethod
    def _bind_unix_socket(path: str, mode: int) -> ta.Tuple[socket.socket, ta.Tuple[str, int, int]]:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            def bind_private() -> None:
                old_umask = os.umask(0o177)
                try:
                    sock.bind(path)
                finally:
                    os.umask(old_umask)

            try:
                bind_private()
            except OSError as exc:
                if exc.errno != errno.EADDRINUSE:
                    raise
                probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                try:
                    probe.setblocking(False)
                    probe.connect(path)
                except OSError as probe_exc:
                    if probe_exc.errno in (errno.EINPROGRESS, errno.EAGAIN, errno.EWOULDBLOCK):
                        raise OSError(errno.EADDRINUSE, 'Unix socket is active', path) from None
                    if probe_exc.errno not in (errno.ECONNREFUSED, errno.ENOENT):
                        raise
                else:
                    raise OSError(errno.EADDRINUSE, 'Unix socket is active', path)
                finally:
                    probe.close()
                path_stat = os.lstat(path)
                if not stat.S_ISSOCK(path_stat.st_mode):
                    raise OSError(errno.EADDRINUSE, 'existing path is not a socket', path) from None
                os.unlink(path)
                bind_private()
            os.chmod(path, mode)
            bound_stat = os.lstat(path)
            return sock, (path, bound_stat.st_dev, bound_stat.st_ino)
        except BaseException:
            sock.close()
            raise

    def _accept(self, sock: socket.socket, address: SocketAddress) -> None:
        self._connections = {connection for connection in self._connections if not connection.closed}
        try:
            connection = HttpConnectionFdioHandler(
                sock,
                address,
                HttpConnectionIoPipelineHandler.build_pipeline_spec(
                    self._application,
                    self._queue_capacity_bytes,
                ),
            )
            connection.next(read=False)
            if connection.is_active:
                self._connections.add(connection)
                self._fdio_manager.register(connection)
            else:
                connection.close()
        except BaseException:
            sock.close()
            raise

    def start(self, config: ApiConfig) -> None:
        if self.started:
            raise RuntimeError('HTTP server is already started')
        self.reconfigure(config)

    @staticmethod
    def _listener_keys(config: ApiConfig) -> ta.Sequence[HttpListenerKey]:
        keys: ta.List[HttpListenerKey] = []
        if config.unix_socket is not None:
            keys.append(('unix', config.unix_socket))
        if config.tcp_host is not None and config.tcp_port is not None:
            keys.append(('tcp', config.tcp_host, config.tcp_port))
        return tuple(keys)

    def _create_listener(
            self,
            key: HttpListenerKey,
            config: ApiConfig,
    ) -> HttpListener:
        if key[0] == 'unix':
            path = ta.cast(str, key[1])
            unix_socket, unix_identity = self._bind_unix_socket(path, config.unix_socket_mode)
            return HttpListener(
                key,
                HttpListenerFdioHandler(unix_socket, self._accept),
                socket.AF_UNIX,
                unix_identity,
            )
        if key[0] == 'tcp':
            host = ta.cast(str, key[1])
            port = ta.cast(int, key[2])
            if not host:
                family = socket.AF_INET
            else:
                infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE)
                family = infos[0][0] if infos else socket.AF_INET
            tcp_socket = socket.create_server((host, port), family=family)
            return HttpListener(key, HttpListenerFdioHandler(tcp_socket, self._accept), family)
        raise ValueError(key)

    def prepare_reconfigure(self, config: ApiConfig) -> HttpPreparedChange:
        if config.stream_queue_bytes < 1:
            raise ValueError(config.stream_queue_bytes)
        desired_keys = self._listener_keys(config)
        created: ta.Dict[HttpListenerKey, HttpListener] = {}
        previous_unix_mode: ta.Optional[ta.Tuple[str, int]] = None
        try:
            for key in desired_keys:
                if key not in self._listeners:
                    created[key] = self._create_listener(key, config)
            if config.unix_socket is not None and ('unix', config.unix_socket) in self._listeners:
                previous_unix_mode = (
                    config.unix_socket,
                    os.stat(config.unix_socket).st_mode & 0o777,
                )
                os.chmod(config.unix_socket, config.unix_socket_mode)
        except BaseException:
            for listener in created.values():
                listener.handler.close()
                if listener.unix_socket_identity is not None:
                    self._unlink_owned_unix_socket(listener.unix_socket_identity)
            if previous_unix_mode is not None:
                os.chmod(*previous_unix_mode)
            raise
        return HttpPreparedChange(
            self,
            config,
            desired_keys,
            created,
            previous_unix_mode,
        )

    def _commit_prepared(
            self,
            config: ApiConfig,
            desired_keys: ta.Sequence[HttpListenerKey],
            created: ta.Mapping[HttpListenerKey, HttpListener],
    ) -> None:
        registered: ta.List[HttpListener] = []
        try:
            for listener in created.values():
                self._fdio_manager.register(listener.handler)
                registered.append(listener)
        except BaseException:
            for listener in registered:
                self._fdio_manager.unregister(listener.handler)
            raise
        retained = {
            key: self._listeners[key] if key in self._listeners else created[key]
            for key in desired_keys
        }
        for key, listener in self._listeners.items():
            if key not in retained:
                listener.handler.close()
                if listener.unix_socket_identity is not None:
                    self._unlink_owned_unix_socket(listener.unix_socket_identity)
        self._listeners = retained
        self._queue_capacity_bytes = config.stream_queue_bytes

    def reconfigure(self, config: ApiConfig) -> None:
        change = self.prepare_reconfigure(config)
        try:
            change.commit()
        except BaseException:
            change.rollback()
            raise

    @staticmethod
    def _unlink_owned_unix_socket(identity: ta.Tuple[str, int, int]) -> None:
        path, device, inode = identity
        try:
            path_stat = os.lstat(path)
        except FileNotFoundError:
            return
        if stat.S_ISSOCK(path_stat.st_mode) and (path_stat.st_dev, path_stat.st_ino) == (device, inode):
            os.unlink(path)

    def close(self) -> None:
        for listener in self._listeners.values():
            listener.handler.close()
            if listener.unix_socket_identity is not None:
                self._unlink_owned_unix_socket(listener.unix_socket_identity)
        self._listeners.clear()
        for connection in self._connections:
            connection.close()
        self._connections.clear()
