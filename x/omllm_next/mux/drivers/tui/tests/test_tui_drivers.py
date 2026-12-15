import asyncio
import shutil
import time
import uuid

import pytest

from ....hub.hub import MuxHub
from ....types.messages import PermissionDecision
from ....types.states import SessionState
from ...factory import StandardDriverFactory


##


async def _wait_for_state(hub: MuxHub, ref: str, target: SessionState, *, timeout_s: float = 12.) -> None:
    deadline = time.monotonic() + timeout_s
    while hub.get_session(ref).summary.state != target:
        if time.monotonic() > deadline:
            d = hub.get_session(ref)
            scr = d.screen.text if d.screen is not None else '<no screen>'
            raise TimeoutError(
                f'Timed out waiting for {ref} -> {target} '
                f'(state={d.summary.state}, err={d.summary.error})\nSCREEN:\n{scr}',
            )
        await asyncio.sleep(0.05)


def test_pty_claude_codex_and_blackbox(tmp_path):
    async def run():
        hub = MuxHub(driver_factory=StandardDriverFactory())
        try:
            # 1. Fake Claude in PTY + JSONL tailer
            s_claude = await hub.create_from_preset(
                'fake-claude-pty',
                name='c-pty',
                cwd=str(tmp_path),
            )
            # 2. Fake Blackbox in PTY (NO ACP, NO JSONL - pure VT100 screen scraping!)
            s_bb = await hub.create_from_preset(
                'fake-blackbox-pty',
                name='bb-pty',
                cwd=str(tmp_path),
            )
            assert s_claude.state == SessionState.IDLE
            assert s_bb.state == SessionState.IDLE

            # Turn 1 on both concurrently
            await hub.send_prompt('c-pty', 'check readme please', source='web')
            await hub.send_prompt('bb-pty', 'explain memory layout', source='tui')

            await _wait_for_state(hub, 'c-pty', SessionState.IDLE)
            await _wait_for_state(hub, 'bb-pty', SessionState.IDLE)

            dc = hub.get_session('c-pty')
            assert dc.screen is not None
            assert dc.summary.usage.input_tokens > 0
            assert any(it.kind == 'tool' and it.tool is not None and it.tool.name == 'Read' for it in dc.items)
            assert any(it.kind == 'assistant' and 'check readme please' in it.text for it in dc.items)

            dbb = hub.get_session('bb-pty')
            assert dbb.screen is not None
            assert any(
                it.kind == 'assistant' and 'explain memory layout' in it.text
                for it in dbb.items
            )

            # Turn 2 on persistent blackbox: interactive [y/n] approval via screen analysis!
            await hub.send_prompt('bb-pty', 'approve deployment', source='telegram')
            await _wait_for_state(hub, 'bb-pty', SessionState.WAITING_PERMISSION)
            perms = hub.get_session('bb-pty').summary.pending_permissions
            assert len(perms) == 1
            await hub.respond_permission(
                'bb-pty',
                perms[0].permission_id,
                PermissionDecision(allow=True, source='telegram'),
            )
            await _wait_for_state(hub, 'bb-pty', SessionState.IDLE)
            dbb2 = hub.get_session('bb-pty')
            assert any(
                it.kind == 'assistant' and 'Blackbox confirmed' in it.text
                for it in dbb2.items
            )

        finally:
            await hub.aclose()

    asyncio.run(run())


@pytest.mark.skipif(shutil.which('tmux') is None, reason='tmux not installed')
def test_tmux_claude_and_codex_simultaneous(tmp_path):
    async def run():
        sock = f'omllm-mux-test-{uuid.uuid7().hex[:8]}'
        hub = MuxHub(driver_factory=StandardDriverFactory())
        try:
            s_claude = await hub.create_from_preset(
                'fake-claude-tmux',
                name='claude-tm',
                cwd=str(tmp_path),
                tmux_socket=sock,
            )
            s_codex = await hub.create_from_preset(
                'fake-codex-tmux',
                name='codex-tm',
                cwd=str(tmp_path),
                tmux_socket=sock,
            )
            assert s_claude.attach_command is not None
            assert 'attach-session' in s_claude.attach_command
            assert sock in s_claude.attach_command
            assert s_codex.attach_command is not None

            # Multi-turn on real tmux sessions without restarting CLIs!
            await hub.send_prompt('claude-tm', 'review git history', source='web')
            await hub.send_prompt('codex-tm', 'check build files', source='web')

            await _wait_for_state(hub, 'claude-tm', SessionState.IDLE)
            await _wait_for_state(hub, 'codex-tm', SessionState.IDLE)

            d_cl = hub.get_session('claude-tm')
            d_cx = hub.get_session('codex-tm')
            assert d_cl.summary.usage.input_tokens > 0
            assert d_cx.summary.usage.input_tokens > 0
            assert any(it.kind == 'assistant' and 'review git history' in it.text for it in d_cl.items)
            assert any(it.kind == 'assistant' and 'check build files' in it.text for it in d_cx.items)

            # Turn 2 on tmux Claude: interactive approval dialog -> approve -> completes!
            await hub.send_prompt('claude-tm', 'run pytest with approve', source='telegram')
            await _wait_for_state(hub, 'claude-tm', SessionState.WAITING_PERMISSION)
            perms = hub.get_session('claude-tm').summary.pending_permissions
            assert len(perms) == 1
            await hub.respond_permission(
                'claude-tm',
                perms[0].permission_id,
                PermissionDecision(allow=True, source='telegram'),
            )
            await _wait_for_state(hub, 'claude-tm', SessionState.IDLE)
            d_cl2 = hub.get_session('claude-tm')
            assert any(it.kind == 'assistant' and '4 passed' in it.text for it in d_cl2.items)

        finally:
            await hub.aclose()

    asyncio.run(run())
