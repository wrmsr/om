import hmac
import ipaddress
import secrets
import typing as ta
import urllib.parse

from omcore import dataclasses as dc
from omcore import lang
from omcore.http import asgi


##


TOKEN_HEADER = 'x-omllm-mux-token'  # noqa: S105
TOKEN_QUERY_PARAM = 'token'  # noqa: S105


@ta.final
@dc.dataclass(frozen=True)
class MuxAuthToken(lang.Final):
    value: str

    @classmethod
    def generate(cls) -> MuxAuthToken:
        return cls(secrets.token_urlsafe(24))

    def matches(self, candidate: str | None) -> bool:
        if not candidate:
            return False
        return hmac.compare_digest(self.value, candidate)


def build_allowed_hosts(host: str, port: int) -> frozenset[str]:
    hosts: set[str] = set()

    def add(h: str) -> None:
        if ':' in h and not h.startswith('['):
            hosts.add(f'[{h}]:{port}')
        else:
            hosts.add(f'{h}:{port}')

    add(host)
    if host in ('127.0.0.1', 'localhost', '::1', '0.0.0.0', '::'):  # noqa: S104
        add('127.0.0.1')
        add('localhost')
        add('::1')
    else:
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_loopback:
                add('127.0.0.1')
                add('localhost')
                add('::1')
        except ValueError:
            pass

    return frozenset(h.lower() for h in hosts)


def _get_header(scope: asgi.Scope, name: bytes) -> str | None:
    target = name.lower()
    for k, v in scope.get('headers') or ():
        if k.lower() == target:
            return v.decode('latin-1')
    return None


class MuxRequestGuard:
    """
    Guards the local multiplexer HTTP server against DNS rebinding and cross-origin requests.

    - Enforces `Host` against `allowed_hosts`.
    - Enforces `Origin` (when present) matches `http://<host>` or `https://<host>`.
    - Requires `x-omllm-mux-token` header on `/api/*` (even when `no_auth=True`, forcing CORS preflight).
    - Requires `?token=...` on `/` when `no_auth=False`.
    """

    def __init__(
            self,
            *,
            token: MuxAuthToken,
            allowed_hosts: ta.AbstractSet[str],
            no_auth: bool = False,
    ) -> None:
        super().__init__()

        self._token = token
        self._allowed_hosts = frozenset(h.lower() for h in allowed_hosts)
        self._no_auth = no_auth

    @property
    def token(self) -> MuxAuthToken:
        return self._token

    @property
    def no_auth(self) -> bool:
        return self._no_auth

    def check_request(self, scope: asgi.Scope) -> str | None:
        """Return an error reason string if rejected, or `None` if allowed."""

        host = (_get_header(scope, b'host') or '').strip().lower()
        if not host or (self._allowed_hosts and host not in self._allowed_hosts):
            return f'Disallowed Host header: {host!r}'

        origin = (_get_header(scope, b'origin') or '').strip().lower()
        if origin and origin not in (f'http://{host}', f'https://{host}'):
            return f'Disallowed Origin header: {origin!r}'

        path = scope.get('path') or '/'
        if path.startswith('/api/'):
            hdr = _get_header(scope, TOKEN_HEADER.encode('ascii'))
            if self._no_auth:
                if hdr is None:
                    return f'Missing {TOKEN_HEADER} header'
                return None
            if not self._token.matches(hdr):
                # Allow query token for SSE EventSource fallback if explicitly provided.
                qs = urllib.parse.parse_qs((scope.get('query_string') or b'').decode('utf-8', errors='replace'))
                qtok = (qs.get(TOKEN_QUERY_PARAM) or [None])[0]
                if not self._token.matches(qtok):
                    return 'Invalid or missing auth token'
            return None

        if path == '/' and not self._no_auth:
            qs = urllib.parse.parse_qs((scope.get('query_string') or b'').decode('utf-8', errors='replace'))
            qtok = (qs.get(TOKEN_QUERY_PARAM) or [None])[0]
            if not self._token.matches(qtok):
                return 'Missing or invalid ?token= query parameter'

        return None
