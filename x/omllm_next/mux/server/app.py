import typing as ta

from omcore import lang
from omcore.http import asgi

from .api import MuxApiHandlers
from .api import send_json
from .security import MuxRequestGuard


##


class MuxStaticHandler(asgi.App_, lang.Abstract):
    """Optional ASGI handler for serving Web UI static assets alongside the control-plane API."""


class MuxHttpApp(asgi.App_):
    """ASGI composition root uniting security guard, `/api/*` handlers, and optional Web UI static handlers."""

    def __init__(
            self,
            *,
            api: MuxApiHandlers,
            guard: MuxRequestGuard,
            static_handler: MuxStaticHandler | asgi.App | None = None,
    ) -> None:
        super().__init__()

        self._api = api
        self._guard = guard
        self._static = static_handler

    async def __call__(self, scope: asgi.Scope, recv: asgi.Recv, send: asgi.Send) -> None:
        stype = scope.get('type')
        if stype == 'lifespan':
            await asgi.stub_lifespan(scope, recv, send)
            return
        if stype != 'http':
            return

        if (reason := self._guard.check_request(scope)) is not None:
            await send_json(send, 403, {'error': reason, 'code': 'forbidden'})
            return

        if await self._api.handle(scope, recv, send):
            return

        if self._static is not None:
            await self._static(scope, recv, send)
            return

        await send_json(send, 404, {'error': 'Not found', 'code': 'not_found'})


def make_mux_http_app(
        *,
        api: MuxApiHandlers,
        guard: MuxRequestGuard,
        static_handler: ta.Any = None,
) -> MuxHttpApp:
    return MuxHttpApp(
        api=api,
        guard=guard,
        static_handler=static_handler,
    )
