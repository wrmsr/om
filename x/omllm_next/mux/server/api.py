import os
import typing as ta
import urllib.parse

from omcore import marshal as msh
from omcore.formats.json import all as json
from omcore.http import asgi

from ..hub.hub import HubSnapshot
from ..hub.hub import MuxHub
from ..types.errors import DriverError
from ..types.errors import MuxError
from ..types.errors import PermissionNotFoundError
from ..types.errors import PresetNotFoundError
from ..types.errors import SessionAlreadyExistsError
from ..types.errors import SessionBusyError
from ..types.errors import SessionNotFoundError
from ..types.errors import SessionStateError
from ..types.events import MuxEventEnvelope
from ..types.messages import PermissionDecision
from ..types.messages import SessionDetail
from ..types.messages import SessionSummary
from ..types.screen import ScreenSnapshot
from ..types.specs import ContainerLifecycleMode
from ..types.specs import DockerExecutionTarget
from ..types.specs import DockerMount
from ..types.specs import ExecutionTarget
from ..types.specs import LocalExecutionTarget
from ..types.specs import SessionSpec
from .sse import MuxSseStreamer
from .sse import parse_after_param


##


class BadApiRequestError(Exception):
    pass


async def send_json(
        send: asgi.Send,
        status: int,
        payload: ta.Any,
) -> None:
    body = json.dumps_compact(payload).encode('utf-8')
    await asgi.send_response(
        send,
        status,
        content_type=b'application/json; charset=utf-8',
        headers=[(b'cache-control', b'no-store')],
        body=body,
    )


async def _read_json_body(recv: asgi.Recv) -> dict[str, ta.Any]:
    raw = await asgi.read_body(recv)
    if not raw.strip():
        return {}
    try:
        parsed = json.loads(raw.decode('utf-8'))
    except Exception as e:
        raise BadApiRequestError(f'Invalid JSON body: {e}') from e
    if not isinstance(parsed, dict):
        raise BadApiRequestError('JSON body must be an object')
    return parsed


def _parse_docker_target(raw: ta.Mapping[str, ta.Any]) -> DockerExecutionTarget:
    container = str(raw.get('container') or '').strip()
    if not container:
        raise BadApiRequestError('docker.container is required')

    mode_str = str(raw.get('lifecycle_mode') or 'attach_existing')
    try:
        mode = ContainerLifecycleMode(mode_str)
    except ValueError as e:
        raise BadApiRequestError(f'Invalid docker.lifecycle_mode: {mode_str!r}') from e

    mounts: list[DockerMount] = []
    for m in raw.get('mounts') or ():
        if isinstance(m, dict) and m.get('source') and m.get('target'):
            mounts.append(DockerMount(
                source=str(m['source']),
                target=str(m['target']),
                read_only=bool(m.get('read_only', False)),
            ))

    env_pass = tuple(str(x) for x in (raw.get('env_passthrough') or ()) if str(x).strip())
    env_map = {str(k): str(v) for k, v in (raw.get('env') or {}).items()} if isinstance(raw.get('env'), dict) else {}

    return DockerExecutionTarget(
        container=container,
        image=str(raw['image']).strip() if raw.get('image') else None,
        lifecycle_mode=mode,
        user=str(raw['user']).strip() if raw.get('user') else None,
        workdir=str(raw['workdir']).strip() if raw.get('workdir') else None,
        mounts=tuple(mounts),
        env_passthrough=env_pass,
        env=env_map,
        network=str(raw['network']).strip() if raw.get('network') else None,
        keep_container=bool(raw.get('keep_container', False)),
    )


class MuxApiHandlers:
    def __init__(
            self,
            hub: MuxHub,
            *,
            sse_streamer: MuxSseStreamer | None = None,
            default_cwd: str | None = None,
            auth_required: bool = True,
    ) -> None:
        super().__init__()

        self._hub = hub
        self._sse = sse_streamer if sse_streamer is not None else MuxSseStreamer(hub.event_log)
        self._default_cwd = default_cwd or os.getcwd()
        self._auth_required = auth_required

    async def handle(self, scope: asgi.Scope, recv: asgi.Recv, send: asgi.Send) -> bool:
        """Handle `/api/*` requests. Returns True if handled, False if path is not under `/api/`."""

        path = scope.get('path') or '/'
        if not path.startswith('/api/'):
            return False

        method = (scope.get('method') or 'GET').upper()
        qs = urllib.parse.parse_qs((scope.get('query_string') or b'').decode('utf-8', errors='replace'))

        try:
            await self._dispatch(method, path, qs, recv, send)
        except BadApiRequestError as e:
            await send_json(send, 400, {'error': str(e), 'code': 'bad_request'})
        except (SessionNotFoundError, PermissionNotFoundError, PresetNotFoundError) as e:
            await send_json(send, 404, {'error': str(e), 'code': 'not_found'})
        except (SessionBusyError, SessionAlreadyExistsError, SessionStateError) as e:
            await send_json(send, 409, {'error': str(e), 'code': 'conflict'})
        except (DriverError, MuxError, ValueError) as e:
            await send_json(send, 400, {'error': str(e), 'code': 'mux_error'})

        return True

    async def _dispatch(
            self,
            method: str,
            path: str,
            qs: dict[str, list[str]],
            recv: asgi.Recv,
            send: asgi.Send,
    ) -> None:
        if method == 'GET' and path == '/api/info':
            await send_json(send, 200, {
                'name': 'omllm.mux',
                'version': '0.1.0',
                'default_cwd': self._default_cwd,
                'auth_required': self._auth_required,
                'last_seq': self._hub.event_log.last_seq,
                'session_count': len(self._hub.list_sessions()),
            })
            return

        if method == 'GET' and path == '/api/state':
            snap = self._hub.snapshot()
            await send_json(send, 200, msh.marshal(snap, HubSnapshot))
            return

        if method == 'GET' and path == '/api/presets':
            presets = self._hub.presets.list()
            await send_json(send, 200, {'presets': [msh.marshal(p) for p in presets]})
            return

        if method == 'GET' and path == '/api/events':
            after = parse_after_param(qs.get('after'))
            sid_vals = qs.get('session_id')
            sid = sid_vals[0] if sid_vals else None
            entries = self._hub.event_log.since(after, session_id=sid)
            await send_json(send, 200, {
                'entries': [msh.marshal(e, MuxEventEnvelope) for e in entries],
                'last_seq': self._hub.event_log.last_seq,
            })
            return

        if method == 'GET' and path == '/api/events/stream':
            after = parse_after_param(qs.get('after'))
            sid_vals = qs.get('session_id')
            sid = sid_vals[0] if sid_vals else None
            await self._sse.stream(send, after=after, session_id=sid)
            return

        if method == 'GET' and path == '/api/sessions':
            sessions = self._hub.list_sessions()
            await send_json(send, 200, {
                'sessions': [msh.marshal(s, SessionSummary) for s in sessions],
                'last_seq': self._hub.event_log.last_seq,
            })
            return

        if method == 'POST' and path == '/api/sessions':
            body = await _read_json_body(recv)
            summary = await self._create_session(body)
            await send_json(send, 201, msh.marshal(summary, SessionSummary))
            return

        # Session-agnostic permission resolution: POST /api/permissions/<perm_id>
        if method == 'POST' and path.startswith('/api/permissions/'):
            perm_id = urllib.parse.unquote(path[len('/api/permissions/'):]).strip('/')
            body = await _read_json_body(recv)
            decision = PermissionDecision(
                option_id=str(body['option_id']) if body.get('option_id') is not None else None,
                allow=bool(body.get('allow', False)),
                source=body.get('source', 'web'),
            )
            sid = await self._hub.respond_permission_by_id(perm_id, decision)
            await send_json(send, 200, {'ok': True, 'session_id': sid, 'permission_id': perm_id})
            return

        # Per-session routes: /api/sessions/<ref>[/<action>]
        if path.startswith('/api/sessions/'):
            tail = path[len('/api/sessions/'):]
            parts = [urllib.parse.unquote(p) for p in tail.split('/') if p]
            if not parts:
                await send_json(send, 404, {'error': 'Not found'})
                return

            ref = parts[0]
            action = parts[1] if len(parts) > 1 else None

            if action is None:
                if method == 'GET':
                    detail = self._hub.get_session(ref)
                    await send_json(send, 200, msh.marshal(detail, SessionDetail))
                    return
                if method == 'DELETE':
                    removed_id = await self._hub.remove_session(ref)
                    await send_json(send, 200, {'ok': True, 'session_id': removed_id})
                    return

            if action == 'screen' and method == 'GET':
                scr = self._hub.get_screen(ref)
                await send_json(send, 200, {
                    'screen': msh.marshal(scr, ScreenSnapshot) if scr is not None else None,
                })
                return

            if action == 'prompt' and method == 'POST':
                body = await _read_json_body(recv)
                text = str(body.get('text') or '').strip()
                if not text:
                    raise BadApiRequestError('text is required')
                source = body.get('source', 'web')
                await self._hub.send_prompt(ref, text, source=source)
                await send_json(send, 202, {'ok': True})
                return

            if action == 'cancel' and method == 'POST':
                await self._hub.cancel_session(ref)
                await send_json(send, 200, {'ok': True})
                return

            if action == 'permission' and method == 'POST':
                body = await _read_json_body(recv)
                perm_id = str(body.get('permission_id') or '').strip()
                if not perm_id:
                    raise BadApiRequestError('permission_id is required')
                decision = PermissionDecision(
                    option_id=str(body['option_id']) if body.get('option_id') is not None else None,
                    allow=bool(body.get('allow', False)),
                    source=body.get('source', 'web'),
                )
                await self._hub.respond_permission(ref, perm_id, decision)
                await send_json(send, 200, {'ok': True})
                return

            if action == 'raw' and method == 'POST':
                body = await _read_json_body(recv)
                data = body.get('data')
                if not isinstance(data, str):
                    raise BadApiRequestError('data string is required')
                await self._hub.send_raw_input(ref, data)
                await send_json(send, 200, {'ok': True})
                return

            if action == 'resize' and method == 'POST':
                body = await _read_json_body(recv)
                rows = int(body.get('rows') or 0)
                cols = int(body.get('cols') or 0)
                if rows <= 0 or cols <= 0:
                    raise BadApiRequestError('rows and cols must be positive integers')
                await self._hub.resize_session(ref, rows, cols)
                await send_json(send, 200, {'ok': True})
                return

            if action == 'start' and method == 'POST':
                summary = await self._hub.start_session(ref)
                await send_json(send, 200, msh.marshal(summary, SessionSummary))
                return

            if action == 'stop' and method == 'POST':
                summary = await self._hub.stop_session(ref)
                await send_json(send, 200, msh.marshal(summary, SessionSummary))
                return

            if action == 'summary' and method == 'GET':
                text = await self._hub.summarize_last_turn(ref)
                await send_json(send, 200, {'summary': text})
                return

        await send_json(send, 404, {'error': f'Unknown API route: {method} {path}'})

    async def _create_session(self, body: dict[str, ta.Any]) -> SessionSummary:
        if 'spec' in body and isinstance(body['spec'], dict):
            spec = msh.unmarshal(body['spec'], SessionSpec)
            return await self._hub.create_session(spec, start=bool(body.get('start', True)))

        preset = str(body.get('preset') or '').strip()
        if not preset:
            raise BadApiRequestError('Either preset or spec is required')

        name = str(body['name']).strip() if body.get('name') else None
        cwd = str(body.get('cwd') or self._default_cwd).strip()
        argv = [str(x) for x in body['argv']] if isinstance(body.get('argv'), list) and body['argv'] else None
        env = {str(k): str(v) for k, v in body['env'].items()} if isinstance(body.get('env'), dict) else None

        target: ExecutionTarget | None = None
        if isinstance(body.get('docker'), dict) and body['docker'].get('container'):
            target = _parse_docker_target(body['docker'])
        elif body.get('target') is None:
            target = LocalExecutionTarget()

        tags = tuple(str(t) for t in (body.get('tags') or ()) if str(t).strip())
        log_root = str(body['log_root']).strip() if body.get('log_root') else None
        tmux_socket = str(body['tmux_socket']).strip() if body.get('tmux_socket') else None
        model = str(body['model']).strip() if body.get('model') else None
        auto_notify = bool(body.get('auto_notify', True))
        start = bool(body.get('start', True))

        return await self._hub.create_from_preset(
            preset,
            name=name,
            cwd=cwd,
            argv=argv,
            env=env,
            target=target,
            log_root=log_root,
            tmux_socket=tmux_socket,
            model=model,
            tags=tags,
            auto_notify=auto_notify,
            start=start,
        )
