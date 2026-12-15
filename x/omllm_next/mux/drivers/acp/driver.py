"""
First-class Agent Client Protocol (`SessionDriver`) implementation.

Keeps one persistent ACP subprocess alive across unlimited turns (both locally and inside Docker containers via
`docker exec -i`), translating `session/update` notifications and `session/request_permission` callbacks into
normalized `DriverCallbacks`.
"""
import asyncio
import contextlib
import os
import subprocess
import typing as ta

from omcore import check
from omcore.formats.json import all as json
from omcore.logs import all as logs
from omllm.specs.acp import protocol as acp

from ...docker.commands import build_docker_exec_argv
from ...docker.runner import ContainerManager
from ...docker.runner import PreparedContainer
from ...hub.drivers import DriverCallbacks
from ...hub.drivers import SessionDriver
from ...types.errors import DriverError
from ...types.ids import new_permission_id
from ...types.messages import PermissionDecision
from ...types.messages import PermissionOption
from ...types.messages import PermissionRequest
from ...types.messages import PlanStep
from ...types.messages import ToolCallRecord
from ...types.messages import ToolDiff
from ...types.screen import ScreenSnapshot
from ...types.specs import AcpDriverConfig
from ...types.specs import DockerExecutionTarget
from ...types.specs import SessionSpec
from ...types.states import SessionState
from .client import AcpClient


log = logs.get_module_logger(globals())


##


def _format_raw_value(v: ta.Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, str):
        return v
    try:
        return json.dumps_compact(v)
    except Exception:  # noqa: BLE001
        return str(v)


def _extract_tool_content(
        items: ta.Sequence[acp.ToolCallContent] | None,
) -> tuple[str | None, tuple[ToolDiff, ...]]:
    if not items:
        return (None, ())
    texts: list[str] = []
    diffs: list[ToolDiff] = []
    for item in items:
        if isinstance(item, acp.ContentToolCallContent):
            if isinstance(item.content, acp.TextContentBlock):
                texts.append(item.content.text)
        elif isinstance(item, acp.DiffToolCallContent):
            diffs.append(ToolDiff(
                path=item.path,
                old_text=item.old_text,
                new_text=item.new_text,
            ))
    return ('\n'.join(texts) if texts else None, tuple(diffs))


class AcpSessionDriver(SessionDriver):
    def __init__(
            self,
            *,
            session_id: str,
            spec: SessionSpec,
            callbacks: DriverCallbacks,
            container_manager: ContainerManager | None = None,
    ) -> None:
        super().__init__()

        self._session_id = session_id
        self._spec = spec
        self._cfg = check.isinstance(spec.driver, AcpDriverConfig)
        self._callbacks = callbacks
        self._container_manager = container_manager if container_manager is not None else ContainerManager()

        self._prepared_container: PreparedContainer | None = None
        self._proc: asyncio.subprocess.Process | None = None
        self._client: AcpClient | None = None
        self._acp_session_id: str | None = None

        self._prompt_task: asyncio.Task[None] | None = None
        self._stderr_task: asyncio.Task[None] | None = None
        self._stderr_tail: list[str] = []

        self._perm_futures: dict[str, tuple[acp.RequestPermissionRequest, asyncio.Future[PermissionDecision]]] = {}
        self._tool_titles: dict[str, str] = {}
        self._tool_kinds: dict[str, str] = {}
        self._stopping = False

    def _build_spawn_args(self) -> tuple[list[str], str | None, dict[str, str] | None]:
        target = self._spec.target
        if isinstance(target, DockerExecutionTarget):
            argv = build_docker_exec_argv(
                target,
                self._cfg.argv,
                interactive=True,
                tty=False,
                cwd=target.workdir or self._spec.cwd,
                env=self._cfg.env,
            )
            return (argv, None, None)

        env = dict(os.environ)
        env.update(self._cfg.env)
        return (list(self._cfg.argv), self._spec.cwd, env)

    async def _drain_stderr(self, stream: asyncio.StreamReader) -> None:
        try:
            while True:
                line = await stream.readline()
                if not line:
                    return
                txt = line.decode('utf-8', errors='replace').rstrip()
                self._stderr_tail.append(txt)
                if len(self._stderr_tail) > 50:
                    del self._stderr_tail[:len(self._stderr_tail) - 50]
        except asyncio.CancelledError:
            return

    def _on_update(self, note: acp.SessionNotification) -> None:
        upd = note.update

        if isinstance(upd, acp.AgentMessageChunkSessionUpdate):
            if isinstance(upd.content, acp.TextContentBlock):
                self._callbacks.on_assistant_delta(upd.content.text)

        elif isinstance(upd, acp.AgentThoughtChunkSessionUpdate):
            if isinstance(upd.content, acp.TextContentBlock):
                self._callbacks.on_thought_delta(upd.content.text)

        elif isinstance(upd, acp.UserMessageChunkSessionUpdate):
            if isinstance(upd.content, acp.TextContentBlock):
                self._callbacks.on_user_message(upd.content.text, source='external')

        elif isinstance(upd, acp.ToolCallSessionUpdate):
            self._tool_titles[upd.tool_call_id] = upd.title
            self._tool_kinds[upd.tool_call_id] = upd.kind or 'other'
            content_txt, diffs = _extract_tool_content(upd.content)
            raw_out = _format_raw_value(upd.raw_output) or content_txt
            locs = tuple(loc.path for loc in (upd.locations or ()))
            self._callbacks.on_tool_call(ToolCallRecord(
                tool_call_id=upd.tool_call_id,
                name=upd.kind or 'tool',
                title=upd.title,
                kind=upd.kind or 'other',
                status=upd.status or 'pending',
                raw_input=_format_raw_value(upd.raw_input),
                raw_output=raw_out,
                diffs=diffs,
                locations=locs,
                is_error=(upd.status == 'failed'),
            ))

        elif isinstance(upd, acp.ToolCallUpdateSessionUpdate):
            title = upd.title or self._tool_titles.get(upd.tool_call_id, upd.tool_call_id)
            kind = upd.kind or self._tool_kinds.get(upd.tool_call_id, 'other')
            if upd.title:
                self._tool_titles[upd.tool_call_id] = upd.title
            if upd.kind:
                self._tool_kinds[upd.tool_call_id] = upd.kind
            content_txt, diffs = _extract_tool_content(upd.content)
            raw_out = _format_raw_value(upd.raw_output) or content_txt
            locs = tuple(loc.path for loc in (upd.locations or ()))
            self._callbacks.on_tool_call(ToolCallRecord(
                tool_call_id=upd.tool_call_id,
                name=kind,
                title=title,
                kind=kind,
                status=upd.status or 'in_progress',
                raw_input=_format_raw_value(upd.raw_input),
                raw_output=raw_out,
                diffs=diffs,
                locations=locs,
                is_error=(upd.status == 'failed'),
            ))

        elif isinstance(upd, acp.PlanSessionUpdate):
            steps = tuple(
                PlanStep(content=e.content, status=e.status, priority=e.priority)
                for e in upd.entries
            )
            self._callbacks.on_plan_update(steps)

        elif isinstance(upd, acp.SessionInfoUpdateSessionUpdate):
            if upd.title:
                self._callbacks.on_notice(f'Session title: {upd.title}')

    async def _on_permission(self, req: acp.RequestPermissionRequest) -> acp.RequestPermissionResponse:
        perm_id = new_permission_id()
        options = tuple(
            PermissionOption(
                option_id=o.option_id,
                label=o.name,
                kind=o.kind,
            )
            for o in req.options
        )
        tc = req.tool_call
        title = tc.title or f'Approve {tc.kind or "action"}'
        preview = _format_raw_value(tc.raw_input)

        fut: asyncio.Future[PermissionDecision] = asyncio.get_running_loop().create_future()
        self._perm_futures[perm_id] = (req, fut)

        self._callbacks.on_permission_request(PermissionRequest(
            permission_id=perm_id,
            session_id=self._session_id,
            title=title,
            tool_name=tc.kind,
            tool_call_id=tc.tool_call_id,
            preview=preview,
            options=options,
        ))

        try:
            decision = await fut
        except asyncio.CancelledError:
            self._perm_futures.pop(perm_id, None)
            return acp.RequestPermissionResponse(
                outcome=acp.CancelledRequestPermissionOutcome(),
            )
        finally:
            self._perm_futures.pop(perm_id, None)

        chosen_id = decision.option_id
        if chosen_id is None:
            preferred = ('allow_once', 'allow_always') if decision.allow else ('reject_once', 'reject_always')
            for opt in req.options:
                if opt.kind in preferred:
                    chosen_id = opt.option_id
                    break
            if chosen_id is None and req.options:
                chosen_id = req.options[0].option_id if decision.allow else req.options[-1].option_id

        if chosen_id is None:
            return acp.RequestPermissionResponse(
                outcome=acp.CancelledRequestPermissionOutcome(),
            )

        return acp.RequestPermissionResponse(
            outcome=acp.SelectedRequestPermissionOutcome(option_id=chosen_id),
        )

    ##
    # SessionDriver implementation

    async def start(self) -> None:
        if isinstance(self._spec.target, DockerExecutionTarget):
            self._prepared_container = await self._container_manager.prepare(
                self._session_id,
                self._spec.target,
            )

        argv, cwd, env = self._build_spawn_args()
        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=cwd,
                env=env,
            )
        except Exception as e:
            await self._cleanup_container()
            raise DriverError(f'Failed to spawn ACP command {argv!r}: {e}') from e

        self._proc = proc
        if proc.stderr is not None:
            self._stderr_task = asyncio.create_task(self._drain_stderr(proc.stderr))

        client = AcpClient(
            check.not_none(proc.stdout),
            check.not_none(proc.stdin),
            on_update=self._on_update,
            on_permission=self._on_permission,
            default_timeout_s=self._cfg.request_timeout_s,
        )
        self._client = client

        try:
            await client.__aenter__()
            init_resp = await client.initialize(
                protocol_version=self._cfg.protocol_version,
                timeout_s=self._cfg.startup_timeout_s,
            )

            target_cwd = (
                self._spec.target.workdir or self._spec.cwd
                if isinstance(self._spec.target, DockerExecutionTarget)
                else self._spec.cwd
            )
            if self._cfg.resume_session_id is not None:
                await client.load_session(
                    session_id=self._cfg.resume_session_id,
                    cwd=target_cwd,
                    timeout_s=self._cfg.startup_timeout_s,
                )
                self._acp_session_id = self._cfg.resume_session_id
            else:
                sess_resp = await client.new_session(
                    cwd=target_cwd,
                    timeout_s=self._cfg.startup_timeout_s,
                )
                self._acp_session_id = sess_resp.session_id

            if init_resp.agent_info is not None:
                self._callbacks.on_notice(
                    f'Connected via ACP to {init_resp.agent_info.title or init_resp.agent_info.name} '
                    f'v{init_resp.agent_info.version} (session {self._acp_session_id})',
                )
        except Exception as e:
            tail = '\n'.join(self._stderr_tail[-10:])
            await self.stop()
            msg = f'ACP initialization failed: {e}'
            if tail:
                msg += f'\nstderr:\n{tail}'
            raise DriverError(msg) from e

        self._callbacks.on_state_changed(SessionState.IDLE)

    async def _run_prompt(self, turn_id: str, text: str) -> None:
        client = check.not_none(self._client)
        acp_sid = check.not_none(self._acp_session_id)
        try:
            resp = await client.prompt(
                session_id=acp_sid,
                text=text,
                timeout_s=self._cfg.prompt_timeout_s,
            )
            self._callbacks.on_turn_end(
                turn_id=turn_id,
                stop_reason=resp.stop_reason,
            )
        except asyncio.CancelledError:
            self._callbacks.on_turn_end(turn_id=turn_id, stop_reason='cancelled')
            raise
        except Exception as e:  # noqa: BLE001
            log.warning('ACP prompt error on session %s: %r', self._session_id, e)
            self._callbacks.on_turn_end(
                turn_id=turn_id,
                stop_reason='error',
                error=str(e),
            )
            if self._proc is not None and self._proc.returncode is not None and not self._stopping:
                self._callbacks.on_state_changed(
                    SessionState.ERROR,
                    error=f'ACP process exited with code {self._proc.returncode}',
                )

    async def send_prompt(self, text: str) -> None:
        if self._client is None or self._acp_session_id is None:
            raise DriverError('ACP driver is not started')
        turn_id = self._callbacks.on_turn_start()
        self._prompt_task = asyncio.create_task(self._run_prompt(turn_id, text))

    async def cancel(self) -> None:
        # Cancel any pending permission futures first so the ACP server can unwind cleanly.
        for _req, fut in list(self._perm_futures.values()):
            if not fut.done():
                fut.cancel()

        if self._client is not None and self._acp_session_id is not None:
            with contextlib.suppress(Exception):
                await self._client.cancel(session_id=self._acp_session_id)

    async def respond_permission(
            self,
            permission_id: str,
            decision: PermissionDecision,
    ) -> None:
        entry = self._perm_futures.get(permission_id)
        if entry is None:
            return
        _req, fut = entry
        if not fut.done():
            fut.set_result(decision)
        self._callbacks.on_permission_resolved(permission_id, decision)

    async def send_raw_input(self, data: str) -> None:
        raise DriverError('ACP sessions do not support raw TTY input')

    async def resize(self, rows: int, cols: int) -> None:
        return

    def get_screen(self) -> ScreenSnapshot | None:
        return None

    def get_attach_command(self) -> ta.Sequence[str] | None:
        return None

    async def _cleanup_container(self) -> None:
        if (prep := self._prepared_container) is not None:
            self._prepared_container = None
            with contextlib.suppress(Exception):
                await self._container_manager.teardown(prep)

    async def stop(self) -> None:
        self._stopping = True

        for _req, fut in list(self._perm_futures.values()):
            if not fut.done():
                fut.cancel()
        self._perm_futures.clear()

        if (pt := self._prompt_task) is not None:
            self._prompt_task = None
            if not pt.done():
                pt.cancel()
                with contextlib.suppress(BaseException):
                    await pt

        if (client := self._client) is not None:
            self._client = None
            with contextlib.suppress(Exception):
                await client.close(graceful=False)

        if (proc := self._proc) is not None:
            self._proc = None
            if proc.returncode is None:
                proc.terminate()
                try:
                    await asyncio.wait_for(proc.wait(), timeout=3.)
                except TimeoutError:
                    proc.kill()
                    with contextlib.suppress(Exception):
                        await proc.wait()

        if (st := self._stderr_task) is not None:
            self._stderr_task = None
            st.cancel()
            with contextlib.suppress(BaseException):
                await st

        await self._cleanup_container()
