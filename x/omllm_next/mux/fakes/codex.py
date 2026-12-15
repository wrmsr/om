"""
Realistic fake OpenAI Codex CLI for developing and testing `omllm.mux` without touching real Codex CLIs or APIs.

Modes:
 - Interactive TUI (default): renders a Codex/Ratatui-style ANSI UI with `\u203a ` prompt, approval dialog, and
   synchronized output, while simultaneously appending authentic Codex rollout JSONL envelopes under
   `<log-dir>/YYYY/MM/DD/rollout-<ts>-<id>.jsonl`.
 - ACP server (`--acp`): runs `FakeAcpServer(flavor='codex')` over stdio JSON-RPC 2.0.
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

from .acpserver import run_fake_acp_server


##


class _CodexRolloutWriter:
    def __init__(self, log_root: str | None, cwd: str, session_id: str) -> None:
        super().__init__()

        self._path: str | None = None
        if log_root:
            now = datetime.datetime.now(datetime.UTC)
            day_dir = os.path.join(log_root, f'{now.year:04d}', f'{now.month:02d}', f'{now.day:02d}')
            os.makedirs(day_dir, exist_ok=True)
            ts_slug = now.strftime('%Y-%m-%dT%H-%M-%S')
            self._path = os.path.join(day_dir, f'rollout-{ts_slug}-{session_id[-8:]}.jsonl')
            self._write('session_meta', {
                'id': session_id,
                'cwd': cwd,
                'model': 'gpt-5-codex-fake',
                'cli_version': '0.167.0-fake',
            })

    def _write(self, etype: str, payload: dict) -> None:
        if self._path is None:
            return
        rec = {
            'timestamp': datetime.datetime.now(datetime.UTC).isoformat(),
            'type': etype,
            'payload': payload,
        }
        with open(self._path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec) + '\n')
            f.flush()

    def write_user(self, text: str) -> None:
        self._write('response_item', {
            'type': 'message',
            'role': 'user',
            'content': [{'type': 'input_text', 'text': text}],
        })

    def write_turn(
            self,
            *,
            reasoning: str,
            tool_name: str,
            tool_args: dict,
            tool_output: str,
            exit_code: int,
            reply: str,
            input_tokens: int,
            output_tokens: int,
    ) -> None:
        call_id = f'call_{uuid.uuid7().hex}'
        self._write('response_item', {
            'type': 'reasoning',
            'summary': [{'type': 'summary_text', 'text': reasoning}],
        })
        self._write('response_item', {
            'type': 'function_call',
            'call_id': call_id,
            'name': tool_name,
            'arguments': json.dumps(tool_args),
        })
        self._write('response_item', {
            'type': 'function_call_output',
            'call_id': call_id,
            'output': tool_output,
            'exit_code': exit_code,
        })
        self._write('response_item', {
            'type': 'message',
            'role': 'assistant',
            'content': [{'type': 'output_text', 'text': reply}],
        })
        self._write('event_msg', {
            'type': 'token_count',
            'info': {
                'last_token_usage': {
                    'input_tokens': input_tokens,
                    'output_tokens': output_tokens,
                    'cached_input_tokens': 64,
                },
            },
        })


def _emit(s: str) -> None:
    sys.stdout.write(s)
    sys.stdout.flush()


def _read_prompt_line() -> str | None:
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
    writer = _CodexRolloutWriter(log_dir, cwd, session_id)
    interrupted = False

    def _on_sigint(_signum, _frame) -> None:
        nonlocal interrupted
        interrupted = True

    signal.signal(signal.SIGINT, _on_sigint)

    _emit('\x1b]2;OpenAI Codex (fake)\x07\x1b[?2004h')
    _emit('\x1b[?2026h')
    _emit('\x1b[1;36mOpenAI Codex\x1b[0m \x1b[2mv0.167.0-fake (gpt-5-codex-fake)\x1b[0m\n')
    _emit(f'\x1b[2mdir: {cwd}\x1b[0m\n')
    _emit('\u2500' * 56 + '\n')
    _emit('\u203a ')
    _emit('\x1b[?2026l')

    turn = 0
    while True:
        interrupted = False
        try:
            prompt = _read_prompt_line()
        except KeyboardInterrupt:
            _emit('\n\x1b[2m(cancelled)\x1b[0m\n\u203a ')
            continue

        if prompt is None:
            break
        if not prompt:
            _emit('\u203a ')
            continue
        if prompt in ('/exit', '/quit'):
            _emit('Bye.\n')
            break

        turn += 1
        writer.write_user(prompt)
        low = prompt.lower()

        _emit('\n\x1b[?2026h\x1b[36m\u280b Working... (esc to interrupt)\x1b[0m\x1b[?2026l\n')

        if 'slow' in low:
            for _ in range(30):
                if interrupted:
                    break
                time.sleep(0.1)
            if interrupted:
                _emit('\x1b[1A\r\x1b[2K\x1b[2mInterrupted.\x1b[0m\n\u203a ')
                continue
        else:
            time.sleep(step_delay_s)

        _emit('\x1b[1A\r\x1b[2K')

        tool_name = 'exec_command'
        tool_args = {'cmd': 'git status -sb'}
        tool_output = '## master\n'
        exit_code = 0

        if any(k in low for k in ('approve', 'permission', 'run ', 'delete')):
            cmd = 'pytest -q' if 'run' in low else 'rm -rf dist'
            tool_args = {'cmd': cmd}
            _emit('\x1b[?2026h')
            _emit(f'\x1b[1;33mAllow command: {cmd}\x1b[0m\n')
            _emit('  1. Yes\n')
            _emit('  2. Always\n')
            _emit('  3. No\n')
            _emit('\x1b[?2026l')

            try:
                ans = _read_prompt_line()
            except KeyboardInterrupt:
                ans = '3'

            if ans is None:
                break
            # Clear approval dialog so it doesn't linger on screen.
            _emit('\x1b[5A\x1b[J')
            if ans.strip().lower() in ('1', '2', 'y', 'yes', 'a'):
                tool_output = '6 passed in 0.21s'
                reply = f'Codex executed `{cmd}` -> `6 passed in 0.21s`.'
            else:
                tool_output = 'Rejected by user'
                exit_code = 1
                reply = f'Codex aborted `{cmd}` per your denial.'
        else:
            reply = f'Codex (turn {turn}) processed `{prompt}` in `{cwd}`.'

        writer.write_turn(
            reasoning=f'Planning execution for turn {turn}: {prompt[:80]}',
            tool_name=tool_name,
            tool_args=tool_args,
            tool_output=tool_output,
            exit_code=exit_code,
            reply=reply,
            input_tokens=210 + turn * 25,
            output_tokens=50 + len(reply) // 4,
        )

        _emit('\x1b[?2026h')
        _emit(f'\x1b[2m[{tool_name}] exit={exit_code}\x1b[0m\n')
        _emit(f'{reply}\n')
        _emit('\u2500' * 56 + '\n')
        _emit('\u203a ')
        _emit('\x1b[?2026l')


def _main() -> None:
    parser = argparse.ArgumentParser(description='Fake Codex CLI (TUI + JSONL or ACP).')
    parser.add_argument('--acp', action='store_true', help='Run as an ACP JSON-RPC 2.0 stdio server.')
    parser.add_argument('--log-dir', default=None, help='Root directory for Codex rollout JSONL logs.')
    parser.add_argument('--cwd', default=None, help='Workspace directory.')
    parser.add_argument('--delay', type=float, default=0.04, help='Simulated thinking delay in seconds.')
    args = parser.parse_args()

    if args.acp:
        asyncio.run(run_fake_acp_server(flavor='codex', step_delay_s=args.delay))
        return

    log_dir = args.log_dir or os.environ.get('OMLLM_MUX_FAKE_CODEX_DIR')
    cwd = args.cwd or os.getcwd()
    _run_interactive_tui(log_dir=log_dir, cwd=cwd, step_delay_s=args.delay)


if __name__ == '__main__':
    _main()
