"""
Parsers translating harness-native JSONL session logs into normalized `DriverCallbacks`:
 - `ClaudeJsonlParser`: `~/.claude/projects/<encoded-cwd>/<session>.jsonl` (with `message.id` usage deduplication!)
 - `CodexJsonlParser`: `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl`
 - `GenericJsonlParser`: simple `{role, content}` / `{type, text}` JSONL fallback
"""
import abc
import os.path
import re
import typing as ta

from omcore import lang
from omcore.formats.json import all as json

from ..hub.drivers import DriverCallbacks
from ..types.messages import TokenUsage
from ..types.messages import ToolCallRecord


##


def encode_claude_project_dir(cwd: str) -> str:
    """Encode an absolute workspace path to Claude Code's project folder slug (e.g. `/work/git` -> `-work-git`)."""

    norm = os.path.normpath(cwd)
    return re.sub(r'[^a-zA-Z0-9_-]', '-', norm)


def _compact_str(v: ta.Any, limit: int = 4000) -> str:
    if isinstance(v, str):
        s = v
    else:
        try:
            s = json.dumps_compact(v)
        except Exception:  # noqa: BLE001
            s = str(v)
    if len(s) > limit:
        return s[:limit - 3] + '...'
    return s


def _tool_kind_for_name(name: str) -> str:
    low = name.lower()
    if any(k in low for k in ('read', 'view', 'cat', 'ls', 'glob')):
        return 'read'
    if any(k in low for k in ('edit', 'write', 'patch', 'replace')):
        return 'edit'
    if any(k in low for k in ('grep', 'search', 'find', 'rg')):
        return 'search'
    if any(k in low for k in ('bash', 'shell', 'exec', 'run', 'terminal', 'command')):
        return 'execute'
    if any(k in low for k in ('fetch', 'web', 'http')):
        return 'fetch'
    return 'other'


def _tool_title(name: str, args: ta.Any) -> str:
    if isinstance(args, dict):
        for key in ('command', 'cmd', 'file_path', 'path', 'pattern', 'query', 'url'):
            if key in args and isinstance(args[key], str):
                val = args[key].strip().splitlines()[0]
                if len(val) > 80:
                    val = val[:77] + '...'
                return f'{name}: {val}'
    return name


class SessionLogParser(lang.Abstract):
    """Stateful parser feeding JSONL session entries into `DriverCallbacks`."""

    @abc.abstractmethod
    def parse(self, entry: ta.Mapping[str, ta.Any], callbacks: DriverCallbacks) -> bool:
        """Process one JSONL object; return True if assistant/tool output was emitted."""

        raise NotImplementedError


class ClaudeJsonlParser(SessionLogParser):
    """
    Parses Claude Code `~/.claude/projects/.../<session>.jsonl` entries.

    Handles:
     - `user` entries with plain string content (human prompts) and `tool_result` content blocks
     - `assistant` entries with `thinking`, `text`, and `tool_use` content blocks
     - Deduplication of `message.usage` across consecutive streaming lines sharing the same `message.id`
    """

    def __init__(self) -> None:
        super().__init__()

        self._usage_by_msg_id: dict[str, TokenUsage] = {}
        self._tool_names: dict[str, str] = {}
        self._tool_titles: dict[str, str] = {}
        self._emitted_blocks: set[tuple[str, int]] = set()

    def parse(self, entry: ta.Mapping[str, ta.Any], callbacks: DriverCallbacks) -> bool:
        etype = entry.get('type')
        msg = entry.get('message')
        if not isinstance(msg, dict):
            return False

        if etype == 'user':
            content = msg.get('content')
            if isinstance(content, str):
                callbacks.on_user_message(content, source='external')
                return False

            emitted = False
            if isinstance(content, list):
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    btype = block.get('type')
                    if btype == 'text' and isinstance(block.get('text'), str):
                        callbacks.on_user_message(block['text'], source='external')
                    elif btype == 'tool_result':
                        tid = str(block.get('tool_use_id') or '')
                        if not tid:
                            continue
                        is_err = bool(block.get('is_error', False))
                        raw_content = block.get('content')
                        if isinstance(raw_content, list):
                            text_parts = [
                                str(p.get('text', ''))
                                for p in raw_content
                                if isinstance(p, dict) and p.get('type') == 'text'
                            ]
                            out_str = '\n'.join(text_parts) if text_parts else _compact_str(raw_content)
                        else:
                            out_str = _compact_str(raw_content) if raw_content is not None else ''
                        name = self._tool_names.get(tid, 'tool')
                        callbacks.on_tool_call(ToolCallRecord(
                            tool_call_id=tid,
                            name=name,
                            title=self._tool_titles.get(tid, name),
                            kind=_tool_kind_for_name(name),
                            status='failed' if is_err else 'completed',
                            raw_output=out_str,
                            is_error=is_err,
                        ))
                        emitted = True
            return emitted

        if etype == 'assistant':
            emitted = False
            msg_id = str(msg.get('id') or entry.get('uuid') or '')
            model = msg.get('model') if isinstance(msg.get('model'), str) else None

            # Deduplicate repeated usage snapshots for the same message.id by computing positive deltas.
            usage_raw = msg.get('usage')
            if isinstance(usage_raw, dict) and msg_id:
                cur = TokenUsage(
                    input_tokens=int(usage_raw.get('input_tokens') or 0),
                    output_tokens=int(usage_raw.get('output_tokens') or 0),
                    cache_read_tokens=int(usage_raw.get('cache_read_input_tokens') or 0),
                    cache_creation_tokens=int(usage_raw.get('cache_creation_input_tokens') or 0),
                    model=model,
                )
                prev = self._usage_by_msg_id.get(msg_id)
                self._usage_by_msg_id[msg_id] = cur
                if prev is None:
                    callbacks.on_usage_update(cur)
                else:
                    delta = TokenUsage(
                        input_tokens=max(0, cur.input_tokens - prev.input_tokens),
                        output_tokens=max(0, cur.output_tokens - prev.output_tokens),
                        cache_read_tokens=max(0, cur.cache_read_tokens - prev.cache_read_tokens),
                        cache_creation_tokens=max(0, cur.cache_creation_tokens - prev.cache_creation_tokens),
                        model=model,
                    )
                    if (
                        delta.input_tokens or
                        delta.output_tokens or
                        delta.cache_read_tokens or
                        delta.cache_creation_tokens
                    ):
                        callbacks.on_usage_update(delta)

            content = msg.get('content')
            if isinstance(content, list):
                for idx, block in enumerate(content):
                    if not isinstance(block, dict):
                        continue
                    key = (msg_id, idx)
                    if msg_id and key in self._emitted_blocks:
                        continue
                    btype = block.get('type')
                    if btype == 'thinking':
                        txt = str(block.get('thinking') or block.get('text') or '')
                        if txt:
                            callbacks.on_thought_delta(txt)
                            if msg_id:
                                self._emitted_blocks.add(key)
                            emitted = True
                    elif btype == 'text':
                        txt = str(block.get('text') or '')
                        if txt:
                            callbacks.on_assistant_complete(txt)
                            if msg_id:
                                self._emitted_blocks.add(key)
                            emitted = True
                    elif btype == 'tool_use':
                        tid = str(block.get('id') or f'tool-{msg_id}-{idx}')
                        name = str(block.get('name') or 'tool')
                        inp = block.get('input')
                        title = _tool_title(name, inp)
                        self._tool_names[tid] = name
                        self._tool_titles[tid] = title
                        callbacks.on_tool_call(ToolCallRecord(
                            tool_call_id=tid,
                            name=name,
                            title=title,
                            kind=_tool_kind_for_name(name),
                            status='in_progress',
                            raw_input=_compact_str(inp) if inp is not None else None,
                        ))
                        if msg_id:
                            self._emitted_blocks.add(key)
                        emitted = True
            return emitted

        return False


class CodexJsonlParser(SessionLogParser):
    """Parses Codex CLI `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl` envelopes (`{timestamp, type, payload}`)."""

    def __init__(self) -> None:
        super().__init__()

        self._model: str | None = None
        self._tool_names: dict[str, str] = {}
        self._tool_titles: dict[str, str] = {}

    @staticmethod
    def _extract_text(payload: ta.Mapping[str, ta.Any]) -> str:
        if isinstance(payload.get('message'), str):
            return payload['message']
        if isinstance(payload.get('text'), str):
            return payload['text']
        content = payload.get('content')
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict) and isinstance(item.get('text'), str):
                    parts.append(item['text'])
            return '\n'.join(parts)
        return ''

    def parse(self, entry: ta.Mapping[str, ta.Any], callbacks: DriverCallbacks) -> bool:
        etype = entry.get('type')
        payload = entry.get('payload')
        if not isinstance(payload, dict):
            return False

        if etype == 'session_meta':
            if isinstance(payload.get('model'), str):
                self._model = payload['model']
                callbacks.on_usage_update(TokenUsage(model=self._model))
            return False

        ptype = payload.get('type')

        if etype == 'event_msg' and ptype == 'token_count':
            info = payload.get('info')
            if isinstance(info, dict):
                last = info.get('last_token_usage') or info.get('total_token_usage')
                if isinstance(last, dict):
                    callbacks.on_usage_update(
                        TokenUsage(
                            input_tokens=int(last.get('input_tokens') or 0),
                            output_tokens=int(last.get('output_tokens') or 0),
                            cache_read_tokens=int(last.get('cached_input_tokens') or 0),
                            model=self._model,
                        ),
                        cumulative=('total_token_usage' in info and 'last_token_usage' not in info),
                    )
            return False

        if etype == 'event_msg' and ptype == 'user_message':
            txt = self._extract_text(payload)
            if txt:
                callbacks.on_user_message(txt, source='external')
            return False

        if etype == 'event_msg' and ptype == 'agent_message':
            txt = self._extract_text(payload)
            if txt:
                callbacks.on_assistant_complete(txt)
                return True
            return False

        if etype == 'event_msg' and ptype == 'agent_reasoning':
            txt = self._extract_text(payload)
            if txt:
                callbacks.on_thought_delta(txt)
                return True
            return False

        if etype == 'response_item':
            if ptype == 'message':
                role = payload.get('role')
                txt = self._extract_text(payload)
                if role == 'user' and txt:
                    callbacks.on_user_message(txt, source='external')
                    return False
                if role == 'assistant' and txt:
                    callbacks.on_assistant_complete(txt)
                    return True
                return False

            if ptype == 'reasoning':
                summary = payload.get('summary')
                if isinstance(summary, list):
                    txt = '\n'.join(
                        str(s.get('text', ''))
                        for s in summary
                        if isinstance(s, dict) and s.get('text')
                    )
                else:
                    txt = self._extract_text(payload)
                if txt:
                    callbacks.on_thought_delta(txt)
                    return True
                return False

            if ptype in ('function_call', 'custom_tool_call', 'exec_command', 'shell_command'):
                call_id = str(payload.get('call_id') or payload.get('id') or 'codex-call')
                name = str(payload.get('name') or ptype)
                raw_args = payload.get('arguments') or payload.get('input') or payload.get('command')
                parsed_args: ta.Any = raw_args
                if isinstance(raw_args, str):
                    try:
                        parsed_args = json.loads(raw_args)
                    except Exception:  # noqa: BLE001
                        parsed_args = raw_args
                title = _tool_title(name, parsed_args)
                self._tool_names[call_id] = name
                self._tool_titles[call_id] = title
                callbacks.on_tool_call(ToolCallRecord(
                    tool_call_id=call_id,
                    name=name,
                    title=title,
                    kind=_tool_kind_for_name(name),
                    status='in_progress',
                    raw_input=_compact_str(parsed_args) if parsed_args is not None else None,
                ))
                return True

            if ptype in ('function_call_output', 'custom_tool_call_output'):
                call_id = str(payload.get('call_id') or payload.get('id') or 'codex-call')
                output = payload.get('output')
                exit_code = payload.get('exit_code')
                is_err = (isinstance(exit_code, int) and exit_code != 0) or bool(payload.get('is_error', False))
                name = self._tool_names.get(call_id, 'tool')
                callbacks.on_tool_call(ToolCallRecord(
                    tool_call_id=call_id,
                    name=name,
                    title=self._tool_titles.get(call_id, name),
                    kind=_tool_kind_for_name(name),
                    status='failed' if is_err else 'completed',
                    raw_output=_compact_str(output) if output is not None else '',
                    is_error=is_err,
                ))
                return True

        return False


class GenericJsonlParser(SessionLogParser):
    """Best-effort JSONL parser for custom harnesses emitting `{role, content}` or `{type, text}` records."""

    def parse(self, entry: ta.Mapping[str, ta.Any], callbacks: DriverCallbacks) -> bool:
        role = entry.get('role') or entry.get('type')
        text = entry.get('content') or entry.get('text') or entry.get('message')
        if not isinstance(text, str) or not text.strip():
            return False

        if role == 'user':
            callbacks.on_user_message(text, source='external')
            return False
        if role in ('assistant', 'ai', 'agent'):
            callbacks.on_assistant_complete(text)
            return True
        if role in ('thought', 'thinking', 'reasoning'):
            callbacks.on_thought_delta(text)
            return True
        return False


def build_log_parser(name: str) -> SessionLogParser:
    if name == 'claude':
        return ClaudeJsonlParser()
    if name == 'codex':
        return CodexJsonlParser()
    return GenericJsonlParser()
