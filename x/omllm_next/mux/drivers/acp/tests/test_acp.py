import asyncio
import time

from ....hub.hub import MuxHub
from ....types.messages import PermissionDecision
from ....types.states import SessionState
from ...factory import StandardDriverFactory


##


async def _wait_for_state(hub: MuxHub, ref: str, target: SessionState, *, timeout_s: float = 10.) -> None:
    deadline = time.monotonic() + timeout_s
    while hub.get_session(ref).summary.state != target:
        if time.monotonic() > deadline:
            cur = hub.get_session(ref).summary
            raise TimeoutError(f'Timed out waiting for {ref} -> {target} (current={cur.state}, error={cur.error})')
        await asyncio.sleep(0.03)


def test_acp_multi_session_turns_diffs_permissions_and_cancel(tmp_path):
    async def run():
        hub = MuxHub(driver_factory=StandardDriverFactory())
        try:
            # Launch Claude ACP and Codex ACP simultaneously
            s_claude = await hub.create_from_preset(
                'fake-claude-acp',
                name='claude-main',
                cwd=str(tmp_path),
            )
            s_codex = await hub.create_from_preset(
                'fake-codex-acp',
                name='codex-side',
                cwd=str(tmp_path),
            )
            assert s_claude.state == SessionState.IDLE
            assert s_codex.state == SessionState.IDLE

            # Turn 1 concurrently on BOTH sessions!
            await hub.send_prompt('claude-main', 'fix and edit auth token verification', source='web')
            await hub.send_prompt('codex-side', 'inspect the workspace layout', source='tui')

            await _wait_for_state(hub, 'claude-main', SessionState.IDLE)
            await _wait_for_state(hub, 'codex-side', SessionState.IDLE)

            d_claude = hub.get_session('claude-main')
            assert any(it.kind == 'thought' for it in d_claude.items)
            assert any(it.kind == 'tool' and it.tool is not None and it.tool.diffs for it in d_claude.items)
            assert any(it.kind == 'assistant' and 'hmac.compare_digest' in it.text for it in d_claude.items)
            assert len(d_claude.summary.plan) == 3

            d_codex = hub.get_session('codex-side')
            assert any(it.kind == 'assistant' and 'Codex ACP' in it.text for it in d_codex.items)

            # Turn 2 on SAME persistent process: permission request + approval!
            await hub.send_prompt('claude-main', 'please run pytest and approve', source='telegram')
            await _wait_for_state(hub, 'claude-main', SessionState.WAITING_PERMISSION)

            perms = hub.get_session('claude-main').summary.pending_permissions
            assert len(perms) == 1
            await hub.respond_permission(
                'claude-main',
                perms[0].permission_id,
                PermissionDecision(option_id='allow_once', allow=True, source='telegram'),
            )
            await _wait_for_state(hub, 'claude-main', SessionState.IDLE)
            d_claude2 = hub.get_session('claude-main')
            assert any(it.kind == 'assistant' and '12 passed' in it.text for it in d_claude2.items)

            # Turn 3 on SAME persistent process: slow stream + mid-turn cancel!
            await hub.send_prompt('codex-side', 'slow task please', source='web')
            await _wait_for_state(hub, 'codex-side', SessionState.BUSY)
            await asyncio.sleep(0.15)
            await hub.cancel_session('codex-side')
            await _wait_for_state(hub, 'codex-side', SessionState.IDLE)

        finally:
            await hub.aclose()

    asyncio.run(run())
