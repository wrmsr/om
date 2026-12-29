import importlib.resources
import os.path
import typing as ta

from omcore.http import asgi

from ..server.app import MuxStaticHandler
from ..server.security import MuxAuthToken


##


_RESOURCES_PKG = __package__ + '.resources'
_TOKEN_PLACEHOLDER = '__OMLLM_MUX_TOKEN__'  # noqa: S105

_MIME_TYPES: ta.Mapping[str, bytes] = {
    '.css': b'text/css; charset=utf-8',
    '.html': b'text/html; charset=utf-8',
    '.ico': b'image/x-icon',
    '.js': b'text/javascript; charset=utf-8',
    '.json': b'application/json; charset=utf-8',
    '.md': b'text/markdown; charset=utf-8',
    '.mjs': b'text/javascript; charset=utf-8',
    '.svg': b'image/svg+xml; charset=utf-8',
}

_HTML_SECURITY_HEADERS: tuple[tuple[bytes, bytes], ...] = (
    (
        b'content-security-policy',
        (
            b"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            b"connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        ),
    ),
    (b'x-frame-options', b'DENY'),
    (b'referrer-policy', b'no-referrer'),
    (b'cache-control', b'no-store'),
)


class MuxWebResources:
    """Loads packaged Web UI assets via `importlib.resources` (zipfile-safe, no `__file__`)."""

    def read_bytes(self, rel_path: str) -> tuple[bytes, bytes] | None:
        parts = [p for p in rel_path.split('/') if p]
        if not parts:
            return None
        for p in parts:
            if p.startswith('.') or '..' in p or '\\' in p:
                return None

        ext = os.path.splitext(parts[-1])[1].lower()
        mime = _MIME_TYPES.get(ext)
        if mime is None:
            return None

        root = importlib.resources.files(_RESOURCES_PKG)
        node = root.joinpath(*parts)
        if not node.is_file():
            return None

        return (node.read_bytes(), mime)


class MuxWebStaticHandler(MuxStaticHandler):
    def __init__(
            self,
            *,
            resources: MuxWebResources | None = None,
            token: MuxAuthToken,
            no_auth: bool = False,
    ) -> None:
        super().__init__()

        self._resources = resources if resources is not None else MuxWebResources()
        self._token = token
        self._no_auth = no_auth

    async def __call__(self, scope: asgi.Scope, recv: asgi.Recv, send: asgi.Send) -> None:
        _ = recv
        method = (scope.get('method') or 'GET').upper()
        if method not in ('GET', 'HEAD'):
            await asgi.send_response(send, 405, content_type=b'text/plain', body=b'Method not allowed')
            return

        path = scope.get('path') or '/'

        if path == '/':
            loaded = self._resources.read_bytes('index.html')
            if loaded is None:
                await asgi.send_response(send, 404, content_type=b'text/plain', body=b'index.html missing')
                return
            raw_html, mime = loaded
            tok_val = '' if self._no_auth else self._token.value
            rendered = raw_html.decode('utf-8').replace(_TOKEN_PLACEHOLDER, tok_val).encode('utf-8')
            await asgi.send_response(
                send,
                200,
                content_type=mime,
                headers=list(_HTML_SECURITY_HEADERS),
                body=b'' if method == 'HEAD' else rendered,
            )
            return

        if path == '/favicon.svg':
            loaded = self._resources.read_bytes('favicon.svg')
            if loaded is not None:
                data, mime = loaded
                await asgi.send_response(
                    send,
                    200,
                    content_type=mime,
                    headers=[(b'cache-control', b'public, max-age=3600')],
                    body=b'' if method == 'HEAD' else data,
                )
                return

        if path.startswith('/static/'):
            rel = path[len('/static/'):]
            loaded = self._resources.read_bytes(rel)
            if loaded is not None:
                data, mime = loaded
                await asgi.send_response(
                    send,
                    200,
                    content_type=mime,
                    headers=[(b'cache-control', b'no-cache')],
                    body=b'' if method == 'HEAD' else data,
                )
                return

        await asgi.send_response(send, 404, content_type=b'text/plain', body=b'Not found')
