import contextlib
import socket
import typing as ta

from omcore import dataclasses as dc
from omcore import inject as inj

from ..hub.hub import MuxHub
from .api import MuxApiHandlers
from .app import MuxHttpApp
from .app import MuxStaticHandler
from .security import MuxAuthToken
from .security import MuxRequestGuard
from .security import build_allowed_hosts
from .serving import MuxHttpServer
from .serving import MuxServerAddress
from .serving import bind_mux_server_socket
from .serving import get_mux_server_socket_address
from .sse import MuxSseStreamer


MuxServerSocket = ta.NewType('MuxServerSocket', socket.socket)


##


@dc.dataclass(frozen=True, kw_only=True)
class ServerConfig:
    host: str = '127.0.0.1'
    port: int = 8089
    no_auth: bool = False
    token: str | None = None
    default_cwd: str | None = None


def _provide_socket(config: ServerConfig) -> MuxServerSocket:
    return MuxServerSocket(bind_mux_server_socket(config.host, config.port))


@contextlib.asynccontextmanager
async def _closing_socket(sock: MuxServerSocket) -> ta.AsyncIterator[MuxServerSocket]:
    try:
        yield sock
    finally:
        with contextlib.suppress(OSError):
            sock.close()


def _provide_address(sock: MuxServerSocket) -> MuxServerAddress:
    return get_mux_server_socket_address(sock)


def _provide_token(config: ServerConfig) -> MuxAuthToken:
    if config.token:
        return MuxAuthToken(config.token)
    return MuxAuthToken.generate()


def _provide_guard(
        config: ServerConfig,
        addr: MuxServerAddress,
        token: MuxAuthToken,
) -> MuxRequestGuard:
    return MuxRequestGuard(
        token=token,
        allowed_hosts=build_allowed_hosts(addr.host, addr.port),
        no_auth=config.no_auth,
    )


def _provide_api(
        hub: MuxHub,
        sse: MuxSseStreamer,
        config: ServerConfig,
) -> MuxApiHandlers:
    return MuxApiHandlers(
        hub,
        sse_streamer=sse,
        default_cwd=config.default_cwd,
        auth_required=not config.no_auth,
    )


def _provide_app(
        api: MuxApiHandlers,
        guard: MuxRequestGuard,
        static_handler: MuxStaticHandler | None = None,
) -> MuxHttpApp:
    return MuxHttpApp(
        api=api,
        guard=guard,
        static_handler=static_handler,
    )


def _provide_server(
        app: MuxHttpApp,
        sock: MuxServerSocket,
) -> MuxHttpServer:
    return MuxHttpServer(app=app, sock=sock)


def bind_server(config: ServerConfig = ServerConfig()) -> inj.Elements:
    return inj.as_elements(
        inj.bind(config),
        inj.bind(
            MuxServerSocket,
            to_async_fn=inj.make_async_managed_provider(_provide_socket, _closing_socket),
            singleton=True,
        ),
        inj.bind(MuxServerAddress, to_fn=_provide_address, singleton=True),
        inj.bind(MuxAuthToken, to_fn=_provide_token, singleton=True),
        inj.bind(MuxRequestGuard, to_fn=_provide_guard, singleton=True),
        inj.bind(MuxSseStreamer, singleton=True),
        inj.bind(MuxApiHandlers, to_fn=_provide_api, singleton=True),
        inj.bind(MuxHttpApp, to_fn=_provide_app, singleton=True),
        inj.bind(MuxHttpServer, to_fn=_provide_server, singleton=True),
    )
