import asyncio
import json
import os.path

from ...docker.runner import DockerCli
from ...docker.runner import DockerCommandResult
from ...hub.drivers import DriverCallbacks
from ...types.messages import PermissionDecision
from ...types.messages import PermissionRequest
from ...types.messages import PlanStep
from ...types.messages import TokenUsage
from ...types.messages import ToolCallRecord
from ...types.screen import ScreenSnapshot
from ...types.specs import DockerExecutionTarget
from ...types.specs import DockerMount
from ...types.states import SessionState
from ..parsers import ClaudeJsonlParser
from ..parsers import CodexJsonlParser
from ..parsers import encode_claude_project_dir
from ..reader import DockerExecLogFileReader
from ..reader import LocalLogFileReader
from ..tailer import JsonlTailer
from ..watcher import SessionLogWatcher


##


class _RecordingCallbacks(DriverCallbacks):
    def __init__(self) -> None:
        super().__init__()

        self.users: list[str] = []
        self.assistants: list[str] = []
        self.thoughts: list[str] = []
        self.tools: list[ToolCallRecord] = []
        self.usages: list[TokenUsage] = []

    def on_state_changed(self, state: SessionState, *, error=None, attach_command=None) -> None:
        pass

    def on_user_message(self, text: str, *, source='external') -> None:
        self.users.append(text)

    def on_turn_start(self, *, turn_id=None) -> str:
        return turn_id or 't1'

    def on_assistant_delta(self, text: str, *, item_id=None) -> str:
        self.assistants.append(text)
        return item_id or 'a1'

    def on_assistant_complete(self, text: str, *, item_id=None) -> str:
        self.assistants.append(text)
        return item_id or 'a1'

    def on_thought_delta(self, text: str, *, item_id=None) -> str:
        self.thoughts.append(text)
        return item_id or 'th1'

    def on_tool_call(self, record: ToolCallRecord) -> None:
        self.tools.append(record)

    def on_plan_update(self, steps: list[PlanStep]) -> None:  # type: ignore[override]
        pass

    def on_permission_request(self, request: PermissionRequest) -> None:
        pass

    def on_permission_resolved(self, permission_id: str, decision: PermissionDecision) -> None:
        pass

    def on_usage_update(self, usage: TokenUsage, *, cumulative: bool = False) -> None:
        self.usages.append(usage)

    def on_screen_update(self, snapshot: ScreenSnapshot) -> None:
        pass

    def on_turn_end(self, *, turn_id=None, stop_reason='end_turn', final_text=None, error=None) -> None:
        pass

    def on_notice(self, text: str, *, level='info') -> None:
        pass


def test_claude_jsonl_parser_and_usage_dedup(tmp_path):
    async def run():
        assert encode_claude_project_dir('/work/git') == '-work-git'

        log_file = os.path.join(str(tmp_path), 'sess-1.jsonl')
        lines = [
            {
                'type': 'user',
                'uuid': 'u1',
                'message': {'role': 'user', 'content': 'Fix auth test'},
            },
            # Two streaming lines with the SAME message.id and repeated usage (must NOT double-count!)
            {
                'type': 'assistant',
                'uuid': 'a1',
                'message': {
                    'id': 'msg_01',
                    'role': 'assistant',
                    'model': 'claude-sonnet-4-6',
                    'content': [{'type': 'thinking', 'thinking': 'Checking auth.py'}],
                    'usage': {'input_tokens': 100, 'output_tokens': 20, 'cache_read_input_tokens': 50},
                },
            },
            {
                'type': 'assistant',
                'uuid': 'a2',
                'message': {
                    'id': 'msg_01',
                    'role': 'assistant',
                    'model': 'claude-sonnet-4-6',
                    'content': [
                        {'type': 'thinking', 'thinking': 'Checking auth.py'},
                        {'type': 'tool_use', 'id': 'toolu_1', 'name': 'Read', 'input': {'file_path': 'auth.py'}},
                    ],
                    'usage': {'input_tokens': 100, 'output_tokens': 35, 'cache_read_input_tokens': 50},
                },
            },
            {
                'type': 'user',
                'uuid': 'u2',
                'message': {
                    'role': 'user',
                    'content': [
                        {'type': 'tool_result', 'tool_use_id': 'toolu_1', 'content': 'def login(): pass'},
                    ],
                },
            },
            {
                'type': 'assistant',
                'uuid': 'a3',
                'message': {
                    'id': 'msg_02',
                    'role': 'assistant',
                    'model': 'claude-sonnet-4-6',
                    'content': [{'type': 'text', 'text': 'Fixed login()!'}],
                    'usage': {'input_tokens': 150, 'output_tokens': 10},
                },
            },
        ]

        # Write first half with partial trailing line to test incremental tailing
        encoded = '\n'.join(json.dumps(x) for x in lines) + '\n'
        split_at = len(encoded) // 2

        def _write(mode: str, chunk: bytes) -> None:
            with open(log_file, mode) as f:
                f.write(chunk)

        _write('wb', encoded[:split_at].encode())

        cb = _RecordingCallbacks()
        tailer = JsonlTailer(LocalLogFileReader(), root_path=str(tmp_path))
        watcher = SessionLogWatcher(tailer, ClaudeJsonlParser(), cb)

        await watcher.poll_once()
        _write('ab', encoded[split_at:].encode())
        await watcher.poll_once()

        assert cb.users == ['Fix auth test']
        assert cb.thoughts == ['Checking auth.py']
        assert cb.assistants == ['Fixed login()!']
        assert len(cb.tools) == 2
        assert cb.tools[0].status == 'in_progress'
        assert cb.tools[1].status == 'completed'
        assert cb.tools[1].raw_output == 'def login(): pass'

        total_in = sum(u.input_tokens for u in cb.usages)
        total_out = sum(u.output_tokens for u in cb.usages)
        assert total_in == 250  # 100 + 150 (NOT 100 + 100 + 150!)
        assert total_out == 45  # 20 + 15 delta + 10

    asyncio.run(run())


def test_codex_jsonl_parser():
    cb = _RecordingCallbacks()
    parser = CodexJsonlParser()
    entries = [
        {'type': 'session_meta', 'payload': {'id': 's1', 'model': 'gpt-5-codex'}},
        {
            'type': 'response_item',
            'payload': {
                'type': 'message',
                'role': 'user',
                'content': [{'type': 'input_text', 'text': 'Run tests'}],
            },
        },
        {'type': 'response_item', 'payload': {'type': 'reasoning', 'summary': [{'text': 'Will run pytest'}]}},
        {
            'type': 'response_item',
            'payload': {
                'type': 'function_call',
                'call_id': 'c1',
                'name': 'exec_command',
                'arguments': '{"cmd": "pytest"}',
            },
        },
        {
            'type': 'response_item',
            'payload': {
                'type': 'function_call_output',
                'call_id': 'c1',
                'output': '5 passed',
                'exit_code': 0,
            },
        },
        {
            'type': 'response_item',
            'payload': {
                'type': 'message',
                'role': 'assistant',
                'content': [{'type': 'output_text', 'text': 'All 5 tests passed.'}],
            },
        },
        {
            'type': 'event_msg',
            'payload': {
                'type': 'token_count',
                'info': {'last_token_usage': {'input_tokens': 80, 'output_tokens': 12}},
            },
        },
    ]
    for e in entries:
        parser.parse(e, cb)

    assert cb.users == ['Run tests']
    assert cb.thoughts == ['Will run pytest']
    assert cb.assistants == ['All 5 tests passed.']
    assert len(cb.tools) == 2
    assert cb.tools[0].name == 'exec_command'
    assert cb.tools[1].status == 'completed'
    assert cb.tools[1].raw_output == '5 passed'
    assert sum(u.input_tokens for u in cb.usages) == 80
    assert sum(u.output_tokens for u in cb.usages) == 12


class _FakeDockerCliForLogs(DockerCli):
    def __init__(self, file_bytes: bytes) -> None:
        super().__init__()

        self._file_bytes = file_bytes
        self.calls: list[tuple[str, ...]] = []

    async def run(self, argv, *, timeout_s: float = 30.) -> DockerCommandResult:
        self.calls.append(tuple(argv))
        if 'find' in ' '.join(argv):
            out = f'1700000000.0 {len(self._file_bytes)} /home/agent/.claude/projects/p/s1.jsonl\n'.encode()
            return DockerCommandResult(argv=tuple(argv), returncode=0, stdout=out, stderr=b'')
        if 'tail' in argv:
            idx = argv.index('-c')
            start = int(argv[idx + 1].lstrip('+')) - 1
            return DockerCommandResult(argv=tuple(argv), returncode=0, stdout=self._file_bytes[start:], stderr=b'')
        return DockerCommandResult(argv=tuple(argv), returncode=1, stdout=b'', stderr=b'unexpected')


def test_docker_exec_log_reader_mount_and_exec_fallback(tmp_path):
    mounted_file = os.path.join(str(tmp_path), 'mounted.jsonl')
    with open(mounted_file, 'w', encoding='utf-8') as f:
        f.write('{"role": "assistant", "content": "from mount"}\n')

    async def run():
        # Fast path: bind mounted -> zero docker exec calls
        cli_mount = _FakeDockerCliForLogs(b'')
        t_mount = DockerExecutionTarget(
            container='c1',
            mounts=(DockerMount(source=str(tmp_path), target='/home/agent/.claude'),),
        )
        r_mount = DockerExecLogFileReader(t_mount, cli=cli_mount)
        files = await r_mount.list_jsonl_files('/home/agent/.claude')
        assert len(files) == 1
        assert cli_mount.calls == []

        # Fallback path: not bind mounted -> uses docker exec
        payload = b'{"type":"user","message":{"role":"user","content":"hi"}}\n'
        cli_exec = _FakeDockerCliForLogs(payload)
        t_unmounted = DockerExecutionTarget(container='c2')
        r_exec = DockerExecLogFileReader(t_unmounted, cli=cli_exec)
        tailer = JsonlTailer(r_exec, root_path='/home/agent/.claude/projects')
        objs = await tailer.poll()
        assert len(objs) == 1
        assert objs[0]['message']['content'] == 'hi'
        assert len(cli_exec.calls) == 2

    asyncio.run(run())
