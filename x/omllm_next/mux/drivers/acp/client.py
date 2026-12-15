"""
Async Agent Client Protocol (ACP) JSON-RPC 2.0 client built on `omcore.specs.jsonrpc.pipelines` and
`omllm.specs.acp.protocol`.
"""
import asyncio
import typing as ta

from omcore import check
from omcore import marshal as msh
from omcore.logs import all as logs
from omcore.specs import jsonrpc as jr
from omcore.specs.jsonrpc import pipelines as jpl
from omllm.specs.acp import protocol as acp


UpdateHandler: ta.TypeAlias = ta.Callable[[acp.SessionNotification], None]
PermissionHandler: ta.TypeAlias = ta.Callable[
    [acp.RequestPermissionRequest],
    ta.Awaitable[acp.RequestPermissionResponse],
]

log = logs.get_module_logger(globals())


##


class AcpClient:
    def __init__(
            self,
            reader: asyncio.StreamReader,
            writer: asyncio.StreamWriter,
            *,
            on_update: UpdateHandler | None = None,
            on_permission: PermissionHandler | None = None,
            default_timeout_s: float = 300.,
    ) -> None:
        super().__init__()

        self._on_update = on_update
        self._on_permission = on_permission

        self._conn = jpl.AsyncioConnections.of_streams(
            reader,
            writer,
            jpl.Config(default_request_timeout_s=default_timeout_s),
            dispatcher=self._Dispatcher(self),
            notification_handler=self._handle_notification,
        )

    @property
    def connection(self) -> jpl.AsyncioConnection:
        return self._conn

    async def __aenter__(self) -> ta.Self:
        await self._conn.__aenter__()
        return self

    async def __aexit__(self, et, e, tb) -> None:
        await self._conn.__aexit__(et, e, tb)

    async def close(self, *, graceful: bool = True) -> None:
        await self._conn.close(graceful=graceful)

    class _Dispatcher(jr.AsyncDispatcher):
        def __init__(self, owner: AcpClient) -> None:
            super().__init__()

            self._owner = owner

        async def dispatch(self, _conn: ta.Any, req: jr.Request) -> ta.Any:
            if req.method == 'session/request_permission':
                perm_req = msh.unmarshal(ta.cast(ta.Any, req.params or {}), acp.RequestPermissionRequest)
                if self._owner._on_permission is not None:  # noqa: SLF001
                    resp = await self._owner._on_permission(perm_req)  # noqa: SLF001
                else:
                    resp = acp.RequestPermissionResponse(
                        outcome=acp.CancelledRequestPermissionOutcome(),
                    )
                return msh.marshal(resp, acp.RequestPermissionResponse)

            raise jr.JsonrpcMethodError(
                jr.KnownErrors.METHOD_NOT_FOUND.code,
                f'Unsupported ACP client method: {req.method}',
            )

    async def _handle_notification(self, _conn: ta.Any, req: jr.Request) -> None:
        if req.method == 'session/update' and self._on_update is not None:
            try:
                note = msh.unmarshal(ta.cast(ta.Any, req.params or {}), acp.SessionNotification)
            except Exception as e:  # noqa: BLE001
                log.warning('Failed to unmarshal ACP session/update: %r', e)
                return
            self._on_update(note)

    ##
    # Client -> Agent RPC methods

    async def initialize(
            self,
            *,
            protocol_version: int = 1,
            client_name: str = 'omllm-mux',
            client_version: str = '0.1.0',
            timeout_s: float = 30.,
    ) -> acp.InitializeResponse:
        req = acp.InitializeRequest(
            protocol_version=protocol_version,
            client_capabilities=acp.ClientCapabilities(),
            client_info=acp.Implementation(
                name=client_name,
                version=client_version,
                title='omllm.mux',
            ),
        )
        raw = await self._conn.request(
            'initialize',
            check.isinstance(msh.marshal(req, acp.InitializeRequest), dict),
            timeout_s=timeout_s,
        )
        return msh.unmarshal(raw, acp.InitializeResponse)

    async def new_session(
            self,
            *,
            cwd: str,
            mcp_servers: ta.Sequence[ta.Any] = (),
            timeout_s: float = 30.,
    ) -> acp.NewSessionResponse:
        req = acp.NewSessionRequest(cwd=cwd, mcp_servers=list(mcp_servers))
        raw = await self._conn.request(
            'session/new',
            check.isinstance(msh.marshal(req, acp.NewSessionRequest), dict),
            timeout_s=timeout_s,
        )
        return msh.unmarshal(raw, acp.NewSessionResponse)

    async def load_session(
            self,
            *,
            session_id: str,
            cwd: str,
            mcp_servers: ta.Sequence[ta.Any] = (),
            timeout_s: float = 30.,
    ) -> acp.LoadSessionResponse:
        req = acp.LoadSessionRequest(session_id=session_id, cwd=cwd, mcp_servers=list(mcp_servers))
        raw = await self._conn.request(
            'session/load',
            check.isinstance(msh.marshal(req, acp.LoadSessionRequest), dict),
            timeout_s=timeout_s,
        )
        return msh.unmarshal(raw, acp.LoadSessionResponse)

    async def prompt(
            self,
            *,
            session_id: str,
            text: str,
            timeout_s: float = 3600.,
    ) -> acp.PromptResponse:
        req = acp.PromptRequest(
            session_id=session_id,
            prompt=[acp.TextContentBlock(text=text)],
        )
        raw = await self._conn.request(
            'session/prompt',
            check.isinstance(msh.marshal(req, acp.PromptRequest), dict),
            timeout_s=timeout_s,
        )
        return msh.unmarshal(raw, acp.PromptResponse)

    async def cancel(self, *, session_id: str) -> None:
        note = acp.CancelNotification(session_id=session_id)
        await self._conn.notify(
            'session/cancel',
            check.isinstance(msh.marshal(note, acp.CancelNotification), dict),
        )
