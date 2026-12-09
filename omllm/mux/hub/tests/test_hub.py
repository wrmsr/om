import asyncio

import pytest

from ...types.errors import PermissionNotFoundError
from ...types.errors import SessionBusyError
from ...types.errors import SessionNotFoundError
from ...types.events import PermissionRequestedMuxEvent
from ...types.events import PermissionResolvedMuxEvent
from ...types.events import ToolCallMuxEvent
from ...types.events import TurnEndMuxEvent
from ...types.events import UserMessageMuxEvent
from ...types.messages import PermissionDecision
from ...types.messages import PermissionOption
from ...types.messages import PermissionRequest
from ...types.messages import TokenUsage
from ...types.messages import ToolCallRecord
from ...types.screen import ScreenSnapshot
from ...types.specs import AcpDriverConfig
from ...types.specs import SessionSpec
from ...types.states import SessionState
from ..drivers import DriverCallbacks
from ..drivers import DriverFactory
from ..drivers import SessionDriver
from ..hub import MuxHub
from ..store import FsMuxStore
from ..summarizer import HeuristicTurnSummarizer


##


class _FakeDriver(SessionDriver):
    def __init__(
            self,
            session_id: str,
            spec: SessionSpec,
            callbacks: DriverCallbacks,
    ) -> None:
        super().__init__()

        self.session_id = session_id
        self.spec = spec
        self.callbacks = callbacks
        self.prompts: list[str] = []
        self.raw_inputs: list[str] = []
        self.decisions: list[tuple[str, PermissionDecision]] = []
        self.cancelled = 0
        self.stopped = False
        self._screen: ScreenSnapshot | None = None

    async def start(self) -> None:
        self._screen = ScreenSnapshot(rows=24, cols=80, lines=('ready >',))
        self.callbacks.on_screen_update(self._screen)
        self.callbacks.on_state_changed(
            SessionState.IDLE,
            attach_command=('tmux', 'attach', '-t', self.spec.name),
        )

    async def send_prompt(self, text: str) -> None:
        self.prompts.append(text)
        tid = self.callbacks.on_turn_start()
        if 'ask' in text:
            self.callbacks.on_permission_request(PermissionRequest(
                permission_id='perm-1',
                session_id=self.session_id,
                title='Run pytest?',
                options=(
                    PermissionOption(option_id='allow', label='Allow', kind='allow_once'),
                    PermissionOption(option_id='deny', label='Deny', kind='reject_once'),
                ),
            ))
            return

        self.callbacks.on_thought_delta('thinking...')
        self.callbacks.on_tool_call(ToolCallRecord(
            tool_call_id='tc-1',
            name='read_file',
            title='Read foo.py',
            kind='read',
            status='completed',
            raw_output='ok',
        ))
        self.callbacks.on_assistant_delta('Echo: ')
        self.callbacks.on_assistant_delta(text)
        self.callbacks.on_usage_update(TokenUsage(input_tokens=10, output_tokens=5, model='test-model'))
        self.callbacks.on_turn_end(turn_id=tid)

    async def cancel(self) -> None:
        self.cancelled += 1
        self.callbacks.on_turn_end(stop_reason='cancelled')

    async def respond_permission(self, permission_id: str, decision: PermissionDecision) -> None:
        self.decisions.append((permission_id, decision))
        self.callbacks.on_permission_resolved(permission_id, decision)
        self.callbacks.on_assistant_complete('Permission handled: ' + ('allowed' if decision.allow else 'denied'))
        self.callbacks.on_turn_end()

    async def send_raw_input(self, data: str) -> None:
        self.raw_inputs.append(data)

    async def resize(self, rows: int, cols: int) -> None:
        self._screen = ScreenSnapshot(rows=rows, cols=cols, lines=('resized',))
        self.callbacks.on_screen_update(self._screen)

    def get_screen(self) -> ScreenSnapshot | None:
        return self._screen

    def get_attach_command(self):
        return ('tmux', 'attach', '-t', self.spec.name)

    async def stop(self) -> None:
        self.stopped = True


class _FakeDriverFactory(DriverFactory):
    def __init__(self) -> None:
        super().__init__()

        self.drivers: dict[str, _FakeDriver] = {}

    def create(self, session_id: str, spec: SessionSpec, callbacks: DriverCallbacks) -> SessionDriver:
        drv = _FakeDriver(session_id, spec, callbacks)
        self.drivers[session_id] = drv
        return drv


def _make_spec(name: str) -> SessionSpec:
    return SessionSpec(
        name=name,
        harness='claude',
        driver_kind='acp',
        cwd='/work',
        driver=AcpDriverConfig(argv=('fake',)),
    )


def test_hub_multi_session_lifecycle_and_store(tmp_path):
    async def run():
        factory = _FakeDriverFactory()
        store = FsMuxStore(str(tmp_path))
        hub = MuxHub(driver_factory=factory, store=store)

        s1 = await hub.create_session(_make_spec('alpha'))
        s2 = await hub.create_session(_make_spec('beta'))

        assert s1.state == SessionState.IDLE
        assert s2.state == SessionState.IDLE
        assert len(hub.list_sessions()) == 2
        assert hub.resolve_session('alpha').session_id == s1.session_id
        assert hub.resolve_session(s2.session_id[-8:]).session_id == s2.session_id

        await hub.send_prompt('alpha', 'hello world', source='web')
        await hub.send_prompt('beta', 'please ask permission', source='telegram')

        d1 = hub.get_session('alpha')
        assert d1.summary.state == SessionState.IDLE
        assert d1.summary.usage.input_tokens == 10
        assert d1.summary.usage.output_tokens == 5
        assert d1.summary.model == 'test-model'
        assert any(it.kind == 'assistant' and it.text == 'Echo: hello world' for it in d1.items)
        assert any(it.kind == 'tool' and it.tool is not None and it.tool.name == 'read_file' for it in d1.items)

        # Deduplicates external echo of just-sent prompt
        hub.resolve_session('alpha').on_user_message('hello world', source='external')
        assert sum(1 for it in hub.get_session('alpha').items if it.kind == 'user') == 1

        # Second session is waiting for permission and rejects concurrent prompts
        d2 = hub.get_session('beta')
        assert d2.summary.state == SessionState.WAITING_PERMISSION
        assert len(d2.summary.pending_permissions) == 1

        with pytest.raises(SessionBusyError):
            await hub.send_prompt('beta', 'another prompt')

        resolved_sid = await hub.respond_permission_by_id(
            'perm-1',
            PermissionDecision(option_id='allow', allow=True, source='telegram'),
        )
        assert resolved_sid == s2.session_id
        assert hub.get_session('beta').summary.state == SessionState.IDLE

        # Verify summary & durable FsMuxStore roundtrip
        summary = await hub.summarize_last_turn('alpha')
        assert 'read_file' in summary
        assert 'Echo: hello world' in summary

        stored_sessions = store.list_sessions()
        assert len(stored_sessions) == 2
        stored_events = store.load_events()
        assert any(isinstance(e.event, UserMessageMuxEvent) for e in stored_events)
        assert any(isinstance(e.event, ToolCallMuxEvent) for e in stored_events)
        assert any(isinstance(e.event, PermissionRequestedMuxEvent) for e in stored_events)
        assert any(isinstance(e.event, PermissionResolvedMuxEvent) for e in stored_events)
        assert any(isinstance(e.event, TurnEndMuxEvent) for e in stored_events)

        await hub.remove_session('alpha')
        assert len(hub.list_sessions()) == 1
        assert len(store.list_sessions()) == 1

        with pytest.raises(SessionNotFoundError):
            hub.resolve_session('alpha')

        with pytest.raises(PermissionNotFoundError):
            await hub.respond_permission_by_id('missing', PermissionDecision(allow=False))

        await hub.aclose()
        assert hub.closing
        assert factory.drivers[s2.session_id].stopped

    asyncio.run(run())


def test_heuristic_summarizer():
    async def run():
        summ = HeuristicTurnSummarizer()
        out = await summ.summarize(session_name='s1', items=[], max_chars=100)
        assert 's1' in out

    asyncio.run(run())
