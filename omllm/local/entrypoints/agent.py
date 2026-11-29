"""
A small local agent: drives the chat server with a tool loop over a working directory.

    python -m omllm.local.entrypoints.agent --url http://localhost:8000 --cwd ~/src/thing \\
        "Find where the config is parsed and add a --verbose flag"

Each turn sends the conversation with the tool schemas below; a `tool_calls` finish runs the calls (shell commands are
shown and need a y/N unless --yes) and feeds the results back as `tool` messages; a `stop` finish prints the answer. It
prints per turn what the server reported: prompt tokens, how many of them the prefix cache reused, and generation time
-- which is how to see that the loop stays warm (every turn after the first should reuse the whole previous prompt plus
its answer).

This exists to exercise and time the engine end to end; it is deliberately a thin loop, not a product.
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
import typing as ta

from omcore.logs import all as logs

from ..serve.serving import client


##


TOOLS: list[dict] = [
    {
        'type': 'function',
        'function': {
            'name': 'read_file',
            'description': (
                'Read a text file relative to the working directory: the whole file as it is, or, with start / end, '
                'that range of lines, numbered.'
            ),
            'parameters': {
                'type': 'object',
                'properties': {
                    'path': {'type': 'string'},
                    'start': {'type': 'integer', 'description': '1-based first line'},
                    'end': {'type': 'integer', 'description': '1-based last line, inclusive'},
                },
                'required': ['path'],
                'additionalProperties': False,
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'write_file',
            'description': 'Write a text file (creating directories), replacing its content.',
            'parameters': {
                'type': 'object',
                'properties': {'path': {'type': 'string'}, 'content': {'type': 'string'}},
                'required': ['path', 'content'],
                'additionalProperties': False,
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'list_dir',
            'description': 'List a directory (names, sizes).',
            'parameters': {
                'type': 'object',
                'properties': {'path': {'type': 'string'}},
                'required': [],
                'additionalProperties': False,
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'grep',
            'description': 'Search files under a directory for a regular expression; returns file:line: text.',
            'parameters': {
                'type': 'object',
                'properties': {
                    'pattern': {'type': 'string'},
                    'path': {'type': 'string', 'description': 'file or directory, default the working directory'},
                    'glob': {'type': 'string', 'description': "file name pattern, e.g. '*.py'"},
                },
                'required': ['pattern'],
                'additionalProperties': False,
            },
        },
    },
]

SHELL_TOOL: dict = {
    'type': 'function',
    'function': {
        'name': 'shell',
        'description': 'Run a shell command in the working directory and return its output (stdout and stderr, '
                       'truncated) and exit code.',
        'parameters': {
            'type': 'object',
            'properties': {
                'command': {'type': 'string', 'description': 'the command line, run with /bin/sh -c'},
                'timeout': {'type': 'integer', 'description': 'seconds before the command is killed'},
            },
            'required': ['command'],
            'additionalProperties': False,
        },
    },
}


MAX_OUT = 8000  # characters of tool output sent back


class Tools:
    def __init__(
            self,
            cwd: str | os.PathLike[str],
            *,
            shell: ta.Literal['ask', 'unsafe-allow'] | None = None,
    ) -> None:
        super().__init__()

        self.cwd: str = os.path.realpath(os.path.expanduser(os.fspath(cwd)))
        self.shell = shell

    def _path(self, p: str | None) -> str:
        q = os.path.realpath(os.path.join(self.cwd, p or '.'))
        try:
            common = os.path.commonpath([self.cwd, q])
        except ValueError:
            common = ''
        if common != self.cwd:
            raise ValueError(f'{p!r} is outside the working directory')
        return q

    def run(self, name: str, args: dict) -> str:
        fn = getattr(self, 't_' + name, None)
        if fn is None:
            return f'error: no such tool {name!r}'
        try:
            out = fn(**args)
        except Exception as e:  # noqa
            out = f'error: {type(e).__name__}: {e}'
        if len(out) > MAX_OUT:
            out = out[:MAX_OUT // 2] + f'\n... [{len(out) - MAX_OUT} characters elided] ...\n' + out[-MAX_OUT // 2:]
        return out

    def t_shell(self, command: str, timeout: int = 60) -> str:
        if not self.shell:
            raise RuntimeError('Shell tool not permitted')
        elif self.shell == 'ask':
            sys.stderr.write(f'\n$ {command}\nrun? [y/N] ')
            sys.stderr.flush()
            if sys.stdin.readline().strip().lower() not in ('y', 'yes'):
                return 'error: the user declined to run this command'
        elif self.shell == 'unsafe-allow':
            pass
        else:
            raise ValueError(self.shell)

        try:
            p = subprocess.run(  # noqa
                command,
                shell=True,
                cwd=self.cwd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return f'error: timed out after {timeout}s'
        out = p.stdout
        if p.stderr:
            out += ('\n' if out else '') + '[stderr]\n' + p.stderr
        return f'{out}\n[exit {p.returncode}]'

    def t_read_file(
            self,
            path: str,
            start: int | None = None,
            end: int | None = None,
    ) -> str:
        with open(self._path(path), errors='replace') as f:
            text = f.read()
        if start is None and end is None:
            # The whole file, as it is: what the model writes back is then what it read, character for character --
            # nothing to strip, and a prompt-lookup draft source can draft the unchanged lines (NEXT.md 1.1).
            return text

        lines = text.split('\n')
        a = max(1, start or 1)
        b = min(len(lines), end or len(lines))
        # A range is numbered as `cat -n` numbers: a tab after the number, the line as it is. (A '| ' gutter once had
        # the 27B conclude that every line of a file began with a space, and write them back that way.)
        return '\n'.join(f'{i:6d}\t{lines[i - 1]}' for i in range(a, b + 1))

    def t_write_file(self, path: str, content: str) -> str:
        p = self._path(path)
        parent = os.path.dirname(p)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(p, 'w') as f:
            f.write(content)
        return f'wrote {len(content)} characters to {path}'

    def t_list_dir(self, path: str | None = None) -> str:
        p = self._path(path)
        rows = []
        for name in sorted(os.listdir(p)):
            q = os.path.join(p, name)
            rows.append(f'{name}/' if os.path.isdir(q) else f'{name}  {os.stat(q).st_size}')
        return '\n'.join(rows) or '(empty)'

    def t_grep(
            self,
            pattern: str,
            path: str | None = None,
            glob: str | None = None,
    ) -> str:
        rx = re.compile(pattern)
        root = self._path(path)
        if os.path.isfile(root):
            files = [root]
        else:
            files = []
            pat = glob or '*'
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = sorted(d for d in dirnames if d != '.git')
                for fn in sorted(filenames):
                    if fnmatch.fnmatch(fn, pat):
                        files.append(os.path.join(dirpath, fn))
        hits = []
        for fp in files:
            if not os.path.isfile(fp):
                continue
            try:
                with open(fp, errors='replace') as f:
                    text = f.read()
                for i, line in enumerate(text.split('\n'), 1):
                    if rx.search(line):
                        hits.append(f'{os.path.relpath(fp, self.cwd)}:{i}: {line.strip()}')
                        if len(hits) >= 200:
                            return '\n'.join(hits) + '\n... (stopped at 200 matches)'
            except OSError:
                continue
        return '\n'.join(hits) or '(no matches)'


##


def run(
        url: str,
        task: str,
        cwd: str | os.PathLike[str],
        *,
        max_turns: int = 20,
        shell: ta.Literal['ask', 'unsafe-allow'] | None = None,
        system: str | None = None,
        thinking: bool = True,
        write: ta.Callable[[str], None] = sys.stdout.write,  # type: ignore[assignment]
        **params: ta.Any,
) -> list[dict]:
    """The loop; returns the final message list."""

    tools = Tools(
        cwd,
        shell=shell,
    )

    messages: list[dict] = []
    if system:
        messages.append({'role': 'system', 'content': system})
    messages.append({'role': 'user', 'content': task})

    for turn in range(1, max_turns + 1):
        t0 = time.time()
        got = client(
            url,
            messages,
            stream=True,
            write=write,
            tools=[*TOOLS, *([SHELL_TOOL] if shell else [])],
            enable_thinking=thinking,
            **params,
        )
        dt = time.time() - t0

        msg = got['message']
        usage = got.get('usage') or {}
        write(
            f"\n[turn {turn}] {got['finish_reason']}; prompt {usage.get('prompt_tokens')} "
            f"(reused {usage.get('prompt_tokens_reused')}), {usage.get('completion_tokens')} tokens in {dt:.1f}s\n",
        )

        assistant: dict = {'role': 'assistant', 'content': msg['content'] or None}
        if msg.get('reasoning_content'):
            assistant['reasoning_content'] = msg['reasoning_content']
        if msg['tool_calls']:
            assistant['tool_calls'] = msg['tool_calls']
        messages.append(assistant)

        if got['finish_reason'] != 'tool_calls' or not msg['tool_calls']:
            return messages

        for call in msg['tool_calls']:
            fn = call['function']

            try:
                args = json.loads(fn['arguments'] or '{}')
            except json.JSONDecodeError as e:
                result = f'error: arguments are not valid JSON: {e}'
            else:
                write(f"  -> {fn['name']}({', '.join(f'{k}={v!r}' for k, v in args.items())})\n")
                result = tools.run(fn['name'], args)

            messages.append({'role': 'tool', 'tool_call_id': call.get('id', ''), 'content': result})

    write(f'\n[stopped after {max_turns} turns]\n')

    return messages


##


def main() -> None:
    logs.configure_standard_logging('INFO')

    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        'task',
        help='what to do',
    )
    ap.add_argument(
        '--url',
        default='http://localhost:8000',
    )
    ap.add_argument(
        '--cwd',
        default='.',
        help='working directory the tools operate in',
    )
    ap.add_argument(
        '--max-turns',
        type=int,
        default=20,
    )
    ap.add_argument(
        '--shell',
        action='store_true',
        help='allow running shell commands',
    )
    ap.add_argument(
        '--unsafe-shell',
        action='store_true',
        help='allow running shell commands without asking',
    )
    ap.add_argument(
        '--no-thinking',
        action='store_true',
    )
    ap.add_argument(
        '--reasoning-effort',
        default=None,
        help="sent as the requests' `reasoning_effort` (low / medium / xhigh on qwen3.8; default: the server's)",
    )
    ap.add_argument(
        '--temperature',
        type=float,
        default=None,
    )
    ap.add_argument(
        '--system',
        default=None,
        help='system prompt (default: a short one naming the directory)',
    )
    ap.add_argument(
        '--transcript',
        default=None,
        help='write the final message list as JSON here',
    )
    args = ap.parse_args()

    cwd = os.path.realpath(os.path.expanduser(args.cwd))

    system = args.system or (
        f'You are a coding agent working in the directory {cwd}. Use the tools to look before you change anything, '
        f'make the smallest change that does the job, verify it, and then answer with what you did.'
    )

    params: dict[str, ta.Any] = {}
    if args.temperature is not None:
        params['temperature'] = args.temperature
    if args.reasoning_effort is not None:
        params['reasoning_effort'] = args.reasoning_effort

    messages = run(
        args.url,
        args.task,
        cwd,
        max_turns=args.max_turns,
        shell='unsafe-allow' if args.unsafe_shell else 'ask' if args.shell else None,
        system=system,
        thinking=not args.no_thinking,
        **params,
    )

    if args.transcript:
        with open(args.transcript, 'w') as f:
            json.dump(messages, f, indent=2)


if __name__ == '__main__':
    main()
