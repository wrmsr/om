import asyncio
import time

from omdev import minitui as mt

from ...drivers.factory import StandardDriverFactory
from ...hub.hub import MuxHub
from ...types.states import SessionState
from ..app import MuxTuiApp
from ..backend import DirectHubTuiBackend


##


async def _wait_state(hub: MuxHub, ref: str, target: SessionState, timeout_s: float = 10.) -> None:
    deadline = time.monotonic() + timeout_s
    while hub.get_session(ref).summary.state != target:
        if time.monotonic() > deadline:
            raise TimeoutError(f'{ref} did not reach {target}')
        await asyncio.sleep(0.03)


def test_tui_app_render_switch_approve_and_screen_peek(tmp_path):
    async def run():
        hub = MuxHub(driver_factory=StandardDriverFactory())
        try:
            await hub.create_from_preset('fake-claude-acp', name='claude-1', cwd=str(tmp_path))
            await hub.create_from_preset('fake-blackbox-pty', name='bb-2', cwd=str(tmp_path))

            backend = DirectHubTuiBackend(hub, default_cwd=str(tmp_path))
            quit_called = False

            def on_quit():
                nonlocal quit_called
                quit_called = True

            app = MuxTuiApp(backend, on_quit=on_quit)
            await app.refresh_initial()
            stop_pump = await backend.start_event_pump(
                after=app.state.last_seq,
                on_event=app.on_event_envelope,
            )

            try:
                # Initial frame renders both sessions in sidebar
                frame = app.render(110, 32)
                text = '\n'.join(ln.text for ln in frame.lines)
                assert 'SESSIONS (2)' in text
                assert 'claude-1' in text
                assert 'bb-2' in text

                # Type a prompt & press Enter to send to claude-1
                for ch in 'fix auth edit':
                    app.handle_event(mt.KeyEvent(mt.key_from_char(ch), text=ch))
                app.handle_event(mt.KeyEvent(mt.Key('enter')))
                # Wait for prompt task to enter BUSY and finish back to IDLE
                deadline = time.monotonic() + 10.
                while not any(it.kind == 'assistant' and not it.streaming for it in hub.get_session('claude-1').items):
                    assert time.monotonic() < deadline
                    await asyncio.sleep(0.03)
                await _wait_state(hub, 'claude-1', SessionState.IDLE)

                frame2 = app.render(110, 32)
                text2 = '\n'.join(ln.text for ln in frame2.lines)
                assert 'hmac.compare_digest' in text2
                assert 'diff: src/auth.py' in text2

                # Switch to session 2 via Alt+2 & toggle live terminal peek via Ctrl+T
                app.handle_event(mt.KeyEvent(mt.Key('2', alt=True)))
                await asyncio.sleep(0.05)
                app.handle_event(mt.KeyEvent(mt.Key('t', ctrl=True)))
                frame3 = app.render(110, 32)
                text3 = '\n'.join(ln.text for ln in frame3.lines)
                assert 'bb-2' in text3
                assert 'Live Terminal Screen' in text3
                assert 'blackbox>' in text3

                # Trigger permission on bb-2 and approve with F10!
                await hub.send_prompt('bb-2', 'approve dangerous step', source='tui')
                await _wait_state(hub, 'bb-2', SessionState.WAITING_PERMISSION)
                await asyncio.sleep(0.05)
                frame4 = app.render(110, 32)
                assert 'APPROVAL' in '\n'.join(ln.text for ln in frame4.lines)

                app.handle_event(mt.KeyEvent(mt.Key('f10')))
                await _wait_state(hub, 'bb-2', SessionState.IDLE)

                # Open help modal with F1 and close with Esc
                app.handle_event(mt.KeyEvent(mt.Key('f1')))
                assert 'omllm.mux Help' in '\n'.join(ln.text for ln in app.render(110, 32).lines)
                app.handle_event(mt.KeyEvent(mt.Key('escape')))
                assert not app.state.show_help

                # Open new-session modal with Ctrl+N and close with Esc
                app.handle_event(mt.KeyEvent(mt.Key('n', ctrl=True)))
                assert 'New Harness Session' in '\n'.join(ln.text for ln in app.render(110, 32).lines)
                app.handle_event(mt.KeyEvent(mt.Key('escape')))

                # Ctrl+D on empty input triggers quit
                app.handle_event(mt.KeyEvent(mt.Key('d', ctrl=True)))
                assert quit_called
            finally:
                await stop_pump()
        finally:
            await hub.aclose()

    asyncio.run(run())
