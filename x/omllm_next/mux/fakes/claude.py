"""
Realistic fake Claude Code CLI for developing and testing `omllm.mux` without touching real Anthropic CLIs or APIs.

Modes:
 - Interactive TUI (default): renders a Claude-style ANSI terminal UI with bracketed paste (`?2004h`), synchronized
   output (`?2026h`), spinner, interactive approval dialog, and `\u276f ` prompt, while simultaneously appending real
   Claude Code JSONL entries under `<log-dir>/<encoded-cwd>/<session-id>.jsonl`.
 - ACP server (`--acp`): runs `FakeAcpServer(flavor='claude')` over stdio JSON-RPC 2.0.
"""
import argparse
import asyncio
import datetime
import json
import os
import os.path
import signal
import sys
import time
import uuid

from ..logs.parsers import encode_claude_project_dir
from .acpserver import run_fake_acp_server


##


class _ClaudeJsonlWriter:
    def __init__(self, log_root: str | None, cwd: str, session_id: str) -> None:
        super().__init__()

        self._cwd = cwd
        self._session_id = session_id
        self._parent_uuid: str | None = None
        self._path: str | None = None

        if log_root:
            proj_dir = os.path.join(log_root, encode_claude_project_dir(cwd))
            os.makedirs(proj_dir, exist_ok=True)
            self._path = os.path.join(proj_dir, f'{session_id}.jsonl')

    def _write(self, obj: dict) -> str:
        uid = str(uuid.uuid7())
        rec = {
            'uuid': uid,
            'parentUuid': self._parent_uuid,
            'timestamp': datetime.datetime.now(datetime.UTC).isoformat(),
            'sessionId': self._session_id,
            'cwd': self._cwd,
            'version': '2.1.319-fake',
            **obj,
        }
        self._parent_uuid = uid
        if self._path is not None:
            with open(self._path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(rec) + '\n')
                f.flush()
        return uid

    def write_user(self, text: str) -> None:
        self._write({
            'type': 'user',
            'message': {'role': 'user', 'content': text},
        })

    def write_assistant_turn(
            self,
            *,
            thinking: str,
            tool_name: str | None,
            tool_input: dict | None,
            tool_output: str | None,
            tool_error: bool,
            reply: str,
            input_tokens: int,
            output_tokens: int,
    ) -> None:
        msg_id = f'msg_{uuid.uuid7().hex}'
        blocks: list[dict] = []
        if thinking:
            blocks.append({'type': 'thinking', 'thinking': thinking})
            self._write({
                'type': 'assistant',
                'message': {
                    'id': msg_id,
                    'role': 'assistant',
                    'model': 'claude-sonnet-4-6-fake',
                    'content': list(blocks),
                    'usage': {
                        'input_tokens': input_tokens,
                        'output_tokens': max(5, output_tokens // 2),
                        'cache_read_input_tokens': 128,
                    },
                },
            })

        if tool_name is not None:
            tool_id = f'toolu_{uuid.uuid7().hex}'
            blocks.append({
                'type': 'tool_use',
                'id': tool_id,
                'name': tool_name,
                'input': tool_input or {},
            })
            self._write({
                'type': 'assistant',
                'message': {
                    'id': msg_id,
                    'role': 'assistant',
                    'model': 'claude-sonnet-4-6-fake',
                    'content': list(blocks),
                    'usage': {
                        'input_tokens': input_tokens,
                        'output_tokens': output_tokens,
                        'cache_read_input_tokens': 128,
                    },
                },
            })
            self._write({
                'type': 'user',
                'message': {
                    'role': 'user',
                    'content': [
                        {
                            'type': 'tool_result',
                            'tool_use_id': tool_id,
                            'content': tool_output or '',
                            'is_error': tool_error,
                        },
                    ],
                },
            })

        msg2_id = f'msg_{uuid.uuid7().hex}'
        self._write({
            'type': 'assistant',
            'message': {
                'id': msg2_id,
                'role': 'assistant',
                'model': 'claude-sonnet-4-6-fake',
                'stop_reason': 'end_turn',
                'content': [{'type': 'text', 'text': reply}],
                'usage': {
                    'input_tokens': input_tokens + 40,
                    'output_tokens': output_tokens,
                    'cache_read_input_tokens': 256,
                },
            },
        })


def _emit(s: str) -> None:
    sys.stdout.write(s)
    sys.stdout.flush()


def _read_prompt_line() -> str | None:
    """Read one logical user prompt, supporting bracketed paste (`ESC[200~ ... ESC[201~`)."""

    buf: list[str] = []
    in_paste = False
    while True:
        line = sys.stdin.readline()
        if line == '':
            return None if not buf else ''.join(buf).strip()
        if '\x1b[200~' in line:
            in_paste = True
            line = line.replace('\x1b[200~', '')
        if '\x1b[201~' in line:
            in_paste = False
            line = line.replace('\x1b[201~', '')
            buf.append(line)
            return ''.join(buf).strip()
        buf.append(line)
        if not in_paste:
            return ''.join(buf).strip()


def _run_interactive_tui(*, log_dir: str | None, cwd: str, step_delay_s: float) -> None:
    session_id = str(uuid.uuid7())
    writer = _ClaudeJsonlWriter(log_dir, cwd, session_id)
    interrupted = False

    def _on_sigint(_signum, _frame) -> None:
        nonlocal interrupted
        interrupted = True

    signal.signal(signal.SIGINT, _on_sigint)

    # Set title + enable bracketed paste mode.
    _emit('\x1b]2;Claude Code (fake)\x07\x1b[?2004h')
    _emit('\x1b[?2026h')
    _emit('\x1b[1;38;2;217;119;87mClaude Code\x1b[0m \x1b[2mv2.1.319-fake\x1b[0m\n')
    _emit(f'\x1b[2mWorkspace: {cwd}  Session: {session_id[-8:]}\x1b[0m\n')
    _emit('\u2500' * 56 + '\n')
    _emit('\u276f ')
    _emit('\x1b[?2026l')

    turn = 0
    while True:
        interrupted = False
        try:
            prompt = _read_prompt_line()
        except KeyboardInterrupt:
            _emit('\n\x1b[2m(interrupted)\x1b[0m\n\u276f ')
            continue

        if prompt is None:
            break
        if not prompt:
            _emit('\u276f ')
            continue
        if prompt in ('/exit', '/quit'):
            _emit('Goodbye.\n')
            break

        turn += 1
        writer.write_user(prompt)
        low = prompt.lower()

        # Render transient spinner / working indicator (cleared once turn completes, like Ink).
        _emit('\n\x1b[?2026h\x1b[33m\u280b Thinking... (esc to interrupt)\x1b[0m\x1b[?2026l\n')

        if 'slow' in low:
            for _ in range(30):
                if interrupted:
                    break
                time.sleep(0.1)
            if interrupted:
                _emit('\x1b[1A\r\x1b[2K\x1b[2mInterrupted.\x1b[0m\n\u276f ')
                continue
        else:
            time.sleep(step_delay_s)

        # Clear transient spinner line.
        _emit('\x1b[1A\r\x1b[2K')

        tool_name: str | None = 'Read'
        tool_input: dict | None = {'file_path': 'README.md'}
        tool_output: str | None = '# Overview\nProject docs.'
        tool_error = False

        if any(k in low for k in ('approve', 'permission', 'run ', 'delete')):
            cmd = 'pytest -q' if 'run' in low else 'rm -rf tmp/cache'
            tool_name = 'Bash'
            tool_input = {'command': cmd}
            _emit('\x1b[?2026h')
            _emit('\x1b[1;33mDo you want to run bash command?\x1b[0m\n')
            _emit(f'  $ {cmd}\n')
            _emit('  1. Yes\n')
            _emit('  2. Yes, and don\'t ask again\n')
            _emit('  3. No\n')
            _emit('\x1b[?2026l')

            try:
                ans = _read_prompt_line()
            except KeyboardInterrupt:
                ans = '3'

            if ans is None:
                break
            # Clear permission dialog (5 lines + user echo) so it doesn't linger in screen analysis.
            _emit('\x1b[6A\x1b[J')
            ans_low = ans.strip().lower()
            if ans_low in ('1', '2', 'y', 'yes'):
                tool_output = '4 passed in 0.18s'
                reply = f'Ran `{cmd}` (approved via `{ans.strip()}`): **4 passed in 0.18s**.'
            else:
                tool_output = 'Permission denied by user.'
                tool_error = True
                reply = f'Skipped `{cmd}` because permission was denied.'
        else:
            reply = (
                f'Claude (turn {turn}) handled: `{prompt}`.\n'
                f'Inspected `README.md` in `{cwd}` and everything looks consistent.'
            )

        writer.write_assistant_turn(
            thinking=f'Analyzing turn {turn}: {prompt[:80]}',
            tool_name=tool_name,
            tool_input=tool_input,
            tool_output=tool_output,
            tool_error=tool_error,
            reply=reply,
            input_tokens=180 + turn * 20,
            output_tokens=45 + len(reply) // 4,
        )

        # Clear screen or render fresh settled response + prompt
        _emit('\x1b[?2026h')
        _emit(f'\x1b[2m[{tool_name}] {tool_output}\x1b[0m\n')
        _emit(f'{reply}\n')
        _emit('\u2500' * 56 + '\n')
        _emit('\u276f ')
        _emit('\x1b[?2026l')


def _main() -> None:
    parser = argparse.ArgumentParser(description='Fake Claude Code CLI (TUI + JSONL or ACP).')
    parser.add_argument('--acp', action='store_true', help='Run as an ACP JSON-RPC 2.0 stdio server.')
    parser.add_argument('--log-dir', default=None, help='Root directory for Claude projects JSONL logs.')
    parser.add_argument('--cwd', default=None, help='Workspace directory.')
    parser.add_argument('--delay', type=float, default=0.04, help='Simulated thinking delay in seconds.')
    args = parser.parse_args()

    if args.acp:
        asyncio.run(run_fake_acp_server(flavor='claude', step_delay_s=args.delay))
        return

    log_dir = args.log_dir or os.environ.get('OMLLM_MUX_FAKE_CLAUDE_DIR')
    cwd = args.cwd or os.getcwd()
    _run_interactive_tui(log_dir=log_dir, cwd=cwd, step_delay_s=args.delay)


if __name__ == '__main__':
    _main()
