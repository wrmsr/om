"""
Async HTTP + SSE client for attaching remote frontends (such as `om mux tui --attach` or Telegram) to a running
`omllm.mux` daemon over `omcore.http` (zero external dependencies).
"""
import typing as ta
import urllib.parse

from omcore import marshal as msh
from omcore.formats.json import all as json
from omcore.http import all as http
from omllm.core.http.sse import Utf8SseDecoder

from ..hub.hub import HubSnapshot
from ..types.errors import MuxError
from ..types.events import MuxEventEnvelope
from ..types.messages import PermissionDecision
from ..types.messages import SessionDetail
from ..types.messages import SessionSummary
from ..types.screen import ScreenSnapshot
from ..types.states import TurnSource
from .security import TOKEN_HEADER


##


class MuxHttpClient:
    def __init__(
            self,
            base_url: str,
            *,
            token: str = '',
            http_client: http.AsyncHttpClient | None = None,
            timeout_s: float = 30.,
    ) -> None:
        super().__init__()

        self._base_url = base_url.rstrip('/')
        self._token = token
        self._http = http_client if http_client is not None else http.async_client()
        self._timeout_s = timeout_s

    def _headers(self, *, json_body: bool = False) -> dict[str, str]:
        hdrs = {TOKEN_HEADER: self._token}
        if json_body:
            hdrs['content-type'] = 'application/json'
        return hdrs

    async def _request_json(
            self,
            method: str,
            path: str,
            *,
            body: ta.Mapping[str, ta.Any] | None = None,
    ) -> ta.Any:
        data = json.dumps_compact(body).encode('utf-8') if body is not None else None
        req = http.HttpClientRequest(
            f'{self._base_url}{path}',
            method=method,
            headers=self._headers(json_body=body is not None),
            data=data,
            timeout_s=self._timeout_s,
        )
        resp = await self._http.request(req)
        raw = (resp.data or b'').decode('utf-8', errors='replace')
        parsed = json.loads(raw) if raw.strip() else {}
        if not resp.is_success:
            err_msg = parsed.get('error', raw) if isinstance(parsed, dict) else raw
            raise MuxError(f'HTTP {resp.status} on {method} {path}: {err_msg}')
        return parsed

    async def get_state(self) -> HubSnapshot:
        raw = await self._request_json('GET', '/api/state')
        return msh.unmarshal(raw, HubSnapshot)

    async def get_session(self, ref: str) -> SessionDetail:
        raw = await self._request_json('GET', f'/api/sessions/{urllib.parse.quote(ref, safe="")}')
        return msh.unmarshal(raw, SessionDetail)

    async def get_screen(self, ref: str) -> ScreenSnapshot | None:
        raw = await self._request_json('GET', f'/api/sessions/{urllib.parse.quote(ref, safe="")}/screen')
        scr = raw.get('screen') if isinstance(raw, dict) else None
        return msh.unmarshal(scr, ScreenSnapshot) if scr is not None else None

    async def create_session(
            self,
            *,
            preset: str,
            name: str | None = None,
            cwd: str | None = None,
            docker: ta.Mapping[str, ta.Any] | None = None,
    ) -> SessionSummary:
        payload: dict[str, ta.Any] = {'preset': preset}
        if name:
            payload['name'] = name
        if cwd:
            payload['cwd'] = cwd
        if docker:
            payload['docker'] = dict(docker)
        raw = await self._request_json('POST', '/api/sessions', body=payload)
        return msh.unmarshal(raw, SessionSummary)

    async def send_prompt(
            self,
            ref: str,
            text: str,
            *,
            source: TurnSource = 'tui',
    ) -> None:
        await self._request_json(
            'POST',
            f'/api/sessions/{urllib.parse.quote(ref, safe="")}/prompt',
            body={'text': text, 'source': source},
        )

    async def cancel_session(self, ref: str) -> None:
        await self._request_json('POST', f'/api/sessions/{urllib.parse.quote(ref, safe="")}/cancel')

    async def respond_permission(
            self,
            ref: str,
            permission_id: str,
            decision: PermissionDecision,
    ) -> None:
        await self._request_json(
            'POST',
            f'/api/sessions/{urllib.parse.quote(ref, safe="")}/permission',
            body={
                'permission_id': permission_id,
                'option_id': decision.option_id,
                'allow': decision.allow,
                'source': decision.source,
            },
        )

    async def send_raw_input(self, ref: str, data: str) -> None:
        await self._request_json(
            'POST',
            f'/api/sessions/{urllib.parse.quote(ref, safe="")}/raw',
            body={'data': data},
        )

    async def resize_session(self, ref: str, rows: int, cols: int) -> None:
        await self._request_json(
            'POST',
            f'/api/sessions/{urllib.parse.quote(ref, safe="")}/resize',
            body={'rows': rows, 'cols': cols},
        )

    async def stop_session(self, ref: str) -> SessionSummary:
        raw = await self._request_json('POST', f'/api/sessions/{urllib.parse.quote(ref, safe="")}/stop')
        return msh.unmarshal(raw, SessionSummary)

    async def remove_session(self, ref: str) -> None:
        await self._request_json('DELETE', f'/api/sessions/{urllib.parse.quote(ref, safe="")}')

    async def stream_events(
            self,
            *,
            after: int = 0,
            session_id: str | None = None,
    ) -> ta.AsyncIterator[MuxEventEnvelope]:
        qs = f'after={after}'
        if session_id:
            qs += f'&session_id={urllib.parse.quote(session_id, safe="")}'
        req = http.HttpClientRequest(
            f'{self._base_url}/api/events/stream?{qs}',
            method='GET',
            headers=self._headers(),
            timeout_s=None,
        )
        decoder = Utf8SseDecoder()
        async with await self._http.stream_request(req, check=True) as resp:
            while True:
                chunk = await resp.stream.read1(65536)
                if not chunk:
                    break
                for ev in decoder.feed(chunk):
                    if ev.data:
                        obj = json.loads(ev.data)
                        yield msh.unmarshal(obj, MuxEventEnvelope)
