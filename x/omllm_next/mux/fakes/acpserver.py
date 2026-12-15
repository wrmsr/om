"""
Realistic ACP JSON-RPC 2.0 server used by the built-in fake Claude and Codex harnesses (`--acp`).

Speaks the real Agent Client Protocol using `omcore.specs.jsonrpc.pipelines` and `omllm.specs.acp.protocol`, supporting:
 - `initialize`
 - `session/new` and `session/load`
 - `session/prompt` (multi-turn persistent process, streaming chunks, thoughts, tool calls, diffs, plans)
 - `session/request_permission` (bi-directional approval requests back to the client)
 - `session/cancel` (mid-turn cancellation)
"""
import asyncio
import typing as ta
import uuid

from omcore import check
from omcore import marshal as msh
from omcore.specs import jsonrpc as jr
from omcore.specs.jsonrpc import pipelines as jpl
from omllm.specs.acp import protocol as acp


##


class FakeAcpServer:
    def __init__(
            self,
            *,
            flavor: ta.Literal['claude', 'codex'] = 'claude',
            step_delay_s: float = 0.03,
    ) -> None:
        super().__init__()

        self._flavor = flavor
        self._step_delay_s = step_delay_s
        self._conn: jpl.AsyncioConnection | None = None
        self._sessions: dict[str, dict[str, ta.Any]] = {}
        self._cancel_events: dict[str, asyncio.Event] = {}
        self._turn_counter = 0

    def _info(self) -> acp.Implementation:
        if self._flavor == 'codex':
            return acp.Implementation(name='fake-codex-acp', version='0.1.0', title='Fake Codex (ACP)')
        return acp.Implementation(name='fake-claude-acp', version='0.1.0', title='Fake Claude (ACP)')

    async def _notify_update(self, session_id: str, update: acp.SessionUpdate) -> None:
        if self._conn is None:
            return
        note = acp.SessionNotification(session_id=session_id, update=update)
        await self._conn.notify(
            'session/update',
            check.isinstance(msh.marshal(note, acp.SessionNotification), dict),
        )

    async def _handle_initialize(self, params: ta.Any) -> ta.Any:
        req = msh.unmarshal(params or {}, acp.InitializeRequest)
        resp = acp.InitializeResponse(
            protocol_version=req.protocol_version,
            agent_info=self._info(),
            agent_capabilities=acp.AgentCapabilities(
                load_session=True,
                prompt_capabilities=acp.PromptCapabilities(),
            ),
        )
        return msh.marshal(resp, acp.InitializeResponse)

    async def _handle_session_new(self, params: ta.Any) -> ta.Any:
        req = msh.unmarshal(params or {}, acp.NewSessionRequest)
        sid = f'{self._flavor}-{uuid.uuid7().hex[-10:]}'
        self._sessions[sid] = {'cwd': req.cwd, 'turns': 0}
        self._cancel_events[sid] = asyncio.Event()
        resp = acp.NewSessionResponse(session_id=sid)
        return msh.marshal(resp, acp.NewSessionResponse)

    async def _handle_session_load(self, params: ta.Any) -> ta.Any:
        req = msh.unmarshal(params or {}, acp.LoadSessionRequest)
        self._sessions.setdefault(req.session_id, {'cwd': req.cwd, 'turns': 0})
        self._cancel_events.setdefault(req.session_id, asyncio.Event())
        resp = acp.LoadSessionResponse()
        return msh.marshal(resp, acp.LoadSessionResponse)

    async def _handle_notification(self, _conn: ta.Any, req: jr.Request) -> None:
        if req.method == 'session/cancel' and isinstance(req.params, dict):
            sid = str(req.params.get('sessionId') or '')
            if (ev := self._cancel_events.get(sid)) is not None:
                ev.set()

    async def _sleep_or_cancel(self, cancel_ev: asyncio.Event, delay_s: float) -> bool:
        if cancel_ev.is_set():
            return True
        if delay_s <= 0:
            return False
        try:
            await asyncio.wait_for(cancel_ev.wait(), timeout=delay_s)
            return True
        except TimeoutError:
            return cancel_ev.is_set()

    async def _request_permission(
            self,
            session_id: str,
            tool_call_id: str,
            title: str,
            cmd: str,
    ) -> str:
        if self._conn is None:
            return 'reject_once'
        req = acp.RequestPermissionRequest(
            session_id=session_id,
            tool_call=acp.ToolCallUpdate(
                tool_call_id=tool_call_id,
                title=title,
                kind='execute',
                status='pending',
                raw_input={'command': cmd},
            ),
            options=[
                acp.PermissionOption(option_id='allow_once', name='Allow once', kind='allow_once'),
                acp.PermissionOption(option_id='allow_always', name='Allow always', kind='allow_always'),
                acp.PermissionOption(option_id='reject_once', name='Deny', kind='reject_once'),
            ],
        )
        raw_resp = await self._conn.request(
            'session/request_permission',
            check.isinstance(msh.marshal(req, acp.RequestPermissionRequest), dict),
            timeout_s=300.,
        )
        parsed = msh.unmarshal(raw_resp, acp.RequestPermissionResponse)
        if isinstance(parsed.outcome, acp.SelectedRequestPermissionOutcome):
            return parsed.outcome.option_id
        return 'cancelled'

    async def _handle_session_prompt(self, params: ta.Any) -> ta.Any:
        req = msh.unmarshal(params or {}, acp.PromptRequest)
        sid = req.session_id
        sess = self._sessions.setdefault(sid, {'cwd': '.', 'turns': 0})
        sess['turns'] += 1
        self._turn_counter += 1
        turn_num = sess['turns']

        cancel_ev = self._cancel_events.setdefault(sid, asyncio.Event())
        cancel_ev.clear()

        prompt_parts = [
            b.text
            for b in req.prompt
            if isinstance(b, acp.TextContentBlock)
        ]
        prompt = '\n'.join(prompt_parts).strip()
        low = prompt.lower()

        persona = 'Codex' if self._flavor == 'codex' else 'Claude'

        # 1. Stream thought chunk
        await self._notify_update(
            sid,
            acp.AgentThoughtChunkSessionUpdate(
                content=acp.TextContentBlock(
                    text=f'[{persona}] Analyzing request (turn {turn_num}): {prompt[:120]}',
                ),
            ),
        )
        if await self._sleep_or_cancel(cancel_ev, self._step_delay_s):
            return msh.marshal(acp.PromptResponse(stop_reason='cancelled'), acp.PromptResponse)

        # 2. Optional plan update
        if any(k in low for k in ('plan', 'refactor', 'build', 'fix', 'implement')):
            await self._notify_update(
                sid,
                acp.PlanSessionUpdate(
                    entries=[
                        acp.PlanEntry(content='Inspect affected modules', priority='high', status='completed'),
                        acp.PlanEntry(content='Apply targeted changes', priority='high', status='in_progress'),
                        acp.PlanEntry(content='Verify with unit tests', priority='medium', status='pending'),
                    ],
                ),
            )

        # 3. Slow mode for cancellation testing
        if 'slow' in low:
            for i in range(40):
                await self._notify_update(
                    sid,
                    acp.AgentMessageChunkSessionUpdate(
                        content=acp.TextContentBlock(text=f'Working step {i + 1}...\n'),
                    ),
                )
                if await self._sleep_or_cancel(cancel_ev, 0.15):
                    return msh.marshal(acp.PromptResponse(stop_reason='cancelled'), acp.PromptResponse)
            return msh.marshal(acp.PromptResponse(stop_reason='end_turn'), acp.PromptResponse)

        # 4. Permission flow when requested
        if any(k in low for k in ('approve', 'permission', 'deploy', 'delete', 'run ')):
            tc_id = f'tc-{self._turn_counter}-exec'
            cmd = 'pytest -q && git status -s' if 'run' in low else 'rm -rf build/cache'
            await self._notify_update(
                sid,
                acp.ToolCallSessionUpdate(
                    tool_call_id=tc_id,
                    title=f'Run `{cmd}`',
                    kind='execute',
                    status='pending',
                    raw_input={'command': cmd},
                ),
            )
            choice = await self._request_permission(sid, tc_id, f'Run `{cmd}`', cmd)
            if choice in ('allow_once', 'allow_always'):
                await self._notify_update(
                    sid,
                    acp.ToolCallUpdateSessionUpdate(
                        tool_call_id=tc_id,
                        status='in_progress',
                    ),
                )
                if await self._sleep_or_cancel(cancel_ev, self._step_delay_s):
                    return msh.marshal(acp.PromptResponse(stop_reason='cancelled'), acp.PromptResponse)
                await self._notify_update(
                    sid,
                    acp.ToolCallUpdateSessionUpdate(
                        tool_call_id=tc_id,
                        status='completed',
                        raw_output='12 passed in 0.42s\n',
                        content=[
                            acp.ContentToolCallContent(
                                content=acp.TextContentBlock(text='12 passed in 0.42s\n'),
                            ),
                        ],
                    ),
                )
                reply = (
                    f'Executed `{cmd}` after approval (`{choice}`).\n\n'
                    f'- Result: **12 passed in 0.42s**\n'
                    f'- Workspace: `{sess["cwd"]}`'
                )
            else:
                await self._notify_update(
                    sid,
                    acp.ToolCallUpdateSessionUpdate(
                        tool_call_id=tc_id,
                        status='failed',
                        raw_output=f'Command rejected ({choice})',
                    ),
                )
                reply = f'Skipped `{cmd}` because permission was denied (`{choice}`). Let me know how to proceed.'

        # 5. Diff/edit tool simulation
        elif any(k in low for k in ('edit', 'fix', 'diff', 'refactor', 'patch')):
            tc_read = f'tc-{self._turn_counter}-read'
            await self._notify_update(
                sid,
                acp.ToolCallSessionUpdate(
                    tool_call_id=tc_read,
                    title='Read src/auth.py',
                    kind='read',
                    status='completed',
                    raw_input={'path': 'src/auth.py'},
                    raw_output='def verify_token(tok): return tok == "dev"\n',
                    locations=[acp.ToolCallLocation(path='src/auth.py', line=1)],
                ),
            )
            tc_edit = f'tc-{self._turn_counter}-edit'
            await self._notify_update(
                sid,
                acp.ToolCallSessionUpdate(
                    tool_call_id=tc_edit,
                    title='Edit src/auth.py',
                    kind='edit',
                    status='completed',
                    locations=[acp.ToolCallLocation(path='src/auth.py', line=1)],
                    content=[
                        acp.DiffToolCallContent(
                            path='src/auth.py',
                            old_text='def verify_token(tok):\n    return tok == "dev"\n',
                            new_text=(
                                'import hmac\n\n'
                                'def verify_token(tok: str, expected: str) -> bool:\n'
                                '    return hmac.compare_digest(tok, expected)\n'
                            ),
                        ),
                    ],
                ),
            )
            if any(k in low for k in ('plan', 'refactor', 'build', 'fix')):
                await self._notify_update(
                    sid,
                    acp.PlanSessionUpdate(
                        entries=[
                            acp.PlanEntry(content='Inspect affected modules', priority='high', status='completed'),
                            acp.PlanEntry(content='Apply targeted changes', priority='high', status='completed'),
                            acp.PlanEntry(content='Verify with unit tests', priority='medium', status='completed'),
                        ],
                    ),
                )
            reply = (
                f'### {persona} Patch Summary (turn {turn_num})\n\n'
                f'Updated `src/auth.py` to use constant-time `hmac.compare_digest` in response to: *{prompt}*.\n\n'
                f'```python\n'
                f'return hmac.compare_digest(tok, expected)\n'
                f'```\n\n'
                f'All checks are green.'
            )

        # 6. Standard coding response with a search/read tool call
        else:
            tc_id = f'tc-{self._turn_counter}-search'
            tool_name = 'shell_search' if self._flavor == 'codex' else 'Grep'
            await self._notify_update(
                sid,
                acp.ToolCallSessionUpdate(
                    tool_call_id=tc_id,
                    title=f'{tool_name}: {prompt[:48]}',
                    kind='search',
                    status='in_progress',
                    raw_input={'query': prompt},
                ),
            )
            if await self._sleep_or_cancel(cancel_ev, self._step_delay_s):
                return msh.marshal(acp.PromptResponse(stop_reason='cancelled'), acp.PromptResponse)
            await self._notify_update(
                sid,
                acp.ToolCallUpdateSessionUpdate(
                    tool_call_id=tc_id,
                    status='completed',
                    raw_output=f'Matched 3 references in {sess["cwd"]}',
                ),
            )
            reply = (
                f'**{persona} ACP** (turn {turn_num}, session `{sid}`):\n\n'
                f'Received your request: `{prompt}`.\n\n'
                f'- Inspected workspace `{sess["cwd"]}`\n'
                f'- Ready for follow-up instructions without restarting the harness.'
            )

        # Stream reply in small chunks to exercise live streaming UI
        chunk_size = 36
        for i in range(0, len(reply), chunk_size):
            if await self._sleep_or_cancel(cancel_ev, self._step_delay_s / 2):
                return msh.marshal(acp.PromptResponse(stop_reason='cancelled'), acp.PromptResponse)
            await self._notify_update(
                sid,
                acp.AgentMessageChunkSessionUpdate(
                    content=acp.TextContentBlock(text=reply[i:i + chunk_size]),
                ),
            )

        return msh.marshal(acp.PromptResponse(stop_reason='end_turn'), acp.PromptResponse)

    async def dispatch_request(self, req: jr.Request) -> ta.Any:
        m = req.method
        if m == 'initialize':
            return await self._handle_initialize(req.params)
        if m == 'session/new':
            return await self._handle_session_new(req.params)
        if m == 'session/load':
            return await self._handle_session_load(req.params)
        if m == 'session/prompt':
            return await self._handle_session_prompt(req.params)
        raise jr.JsonrpcMethodError(
            jr.KnownErrors.METHOD_NOT_FOUND.code,
            f'Method not found: {m}',
        )

    async def serve_stdio(self) -> None:
        class _Dispatcher(jr.AsyncDispatcher):
            def __init__(self, owner: FakeAcpServer) -> None:
                super().__init__()
                self._owner = owner

            async def dispatch(self, _conn: ta.Any, req: jr.Request) -> ta.Any:
                return await self._owner.dispatch_request(req)

        conn = await jpl.AsyncioConnections.of_stdio(
            jpl.Config(default_request_timeout_s=300.),
            dispatcher=_Dispatcher(self),
            notification_handler=self._handle_notification,
        )
        self._conn = conn
        async with conn:
            await conn.wait_closed()


async def run_fake_acp_server(
        *,
        flavor: ta.Literal['claude', 'codex'] = 'claude',
        step_delay_s: float = 0.03,
) -> None:
    await FakeAcpServer(flavor=flavor, step_delay_s=step_delay_s).serve_stdio()
