# ruff: noqa: N803 N806
"""
Mistral 5 / Tekken v15 chat protocol:

    <s>[SYSTEM_PROMPT]...[/SYSTEM_PROMPT]
    [AVAILABLE_TOOLS][...][/AVAILABLE_TOOLS]
    [MODEL_SETTINGS]{"reasoning_effort": "high"}[/MODEL_SETTINGS]
    [INST]user message[/INST]
    [THINK]reasoning...[/THINK]answer...[TOOL_CALLS]fn[CALL_ID]id[ARGS]{"a":1}</s>
    [TOOL_RESULTS][CALL_ID]id[TOOL_CONTENT]result[/TOOL_RESULTS]

Control markers are special tokens in Tekken v15 (`ids 1..37`). Caller-supplied text is escaped with an invisible
sentinel in rendered prompts and decoded back to literal text by `encode()`, so user messages or tool outputs that
quote `[INST]` or `[TOOL_CALLS]` are always encoded as ordinary text (`parse_special=False`) and never as control
tokens. Generation ends on `</s>` (`id 2`).
"""
import json
import re
import typing as ta

from ....constrain.grammar import response_format_schema
from ....constrain.grammar import tool_choice_function
from ....serve.protocols import ChatEvent
from ....serve.protocols import ChatOptions
from ....serve.protocols import ChatProtocol
from ....serve.protocols import ChatProtocolFamily
from ....serve.protocols import ChatReader
from ....serve.protocols import Parsed
from ....tokenizer import Tokenizer
from ..constrain.mistral import MistralFrameTokens
from ..constrain.mistral import MistralJsonConstraint
from ..constrain.mistral import MistralPlainConstraint
from ..constrain.mistral import MistralToolConstraint


##


MISTRAL_BOS = '<s>'
MISTRAL_EOS = '</s>'
MISTRAL_INST = '[INST]'
MISTRAL_INST_END = '[/INST]'
MISTRAL_TOOLS = '[AVAILABLE_TOOLS]'
MISTRAL_TOOLS_END = '[/AVAILABLE_TOOLS]'
MISTRAL_TOOL_RESULTS = '[TOOL_RESULTS]'
MISTRAL_TOOL_RESULTS_END = '[/TOOL_RESULTS]'
MISTRAL_TOOL_CALLS = '[TOOL_CALLS]'
MISTRAL_SYSTEM = '[SYSTEM_PROMPT]'
MISTRAL_SYSTEM_END = '[/SYSTEM_PROMPT]'
MISTRAL_TOOL_CONTENT = '[TOOL_CONTENT]'
MISTRAL_ARGS = '[ARGS]'
MISTRAL_CALL_ID = '[CALL_ID]'
MISTRAL_THINK = '[THINK]'
MISTRAL_THINK_END = '[/THINK]'
MISTRAL_SETTINGS = '[MODEL_SETTINGS]'
MISTRAL_SETTINGS_END = '[/MODEL_SETTINGS]'

MISTRAL_REQUIRED_TOKENS = (
    MISTRAL_BOS,
    MISTRAL_EOS,
    MISTRAL_INST,
    MISTRAL_INST_END,
    MISTRAL_TOOLS,
    MISTRAL_TOOLS_END,
    MISTRAL_TOOL_RESULTS,
    MISTRAL_TOOL_RESULTS_END,
    MISTRAL_TOOL_CALLS,
    MISTRAL_SYSTEM,
    MISTRAL_SYSTEM_END,
    MISTRAL_TOOL_CONTENT,
    MISTRAL_ARGS,
    MISTRAL_CALL_ID,
    MISTRAL_THINK,
    MISTRAL_THINK_END,
    MISTRAL_SETTINGS,
    MISTRAL_SETTINGS_END,
)

MISTRAL_EFFORTS: tuple[str, ...] = ('low', 'high', 'max')
MISTRAL_DEFAULT_EFFORT = 'high'

_ESCAPE = '\u241b'
_UNESCAPE_RE = re.compile(f'{_ESCAPE}({_ESCAPE})?')
_CONTROL_RE = re.compile('|'.join(re.escape(t) for t in sorted(MISTRAL_REQUIRED_TOKENS, key=len, reverse=True)))
_ANSWER_MARKER_RE = re.compile(
    '|'.join(
        re.escape(t)
        for t in (MISTRAL_THINK, MISTRAL_THINK_END, MISTRAL_TOOL_CALLS, MISTRAL_CALL_ID, MISTRAL_ARGS, MISTRAL_EOS)
    ),
)


def mistral_escape(text: str) -> str:
    """Escape any sequence in caller-supplied text that could collide with a Tekken v15 control token."""

    text = text.replace(_ESCAPE, _ESCAPE * 2)
    text = text.replace('[', '[' + _ESCAPE)
    text = text.replace('<', '<' + _ESCAPE)
    return text


def mistral_unescape(text: str) -> str:
    return _UNESCAPE_RE.sub(lambda m: m.group(1) or '', text)


def mistral_effort_name(value: ta.Any) -> str:
    if value is None:
        return MISTRAL_DEFAULT_EFFORT
    if isinstance(value, str) and value in MISTRAL_EFFORTS:
        return value
    raise ValueError(f'Unsupported reasoning_effort: {value!r}. Expected one of: {", ".join(MISTRAL_EFFORTS)}.')


def _render_content(content: ta.Any) -> str:
    if content is None:
        return ''
    if isinstance(content, str):
        return mistral_escape(content)

    parts: list[str] = []
    for part in content:
        if not isinstance(part, dict):
            continue
        kind = part.get('type', '')
        if kind in ('text', 'input_text', 'output_text'):
            parts.append(mistral_escape(str(part.get('text', ''))))
        elif kind in ('image', 'input_image', 'image_url', 'video', 'input_video', 'video_url', 'audio', 'input_audio'):
            raise ValueError(f'unsupported content part {kind!r}: Mistral 5 is served text-only')
    return ''.join(parts)


def _call_args_json(fn: ta.Mapping[str, ta.Any]) -> str:
    args = fn.get('arguments')
    if args is None:
        return '{}'
    if isinstance(args, str):
        s = args.strip()
        if not s:
            return '{}'
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            raise ValueError(f'tool call arguments are not JSON: {s[:80]!r}') from None
        return json.dumps(obj, ensure_ascii=False)
    if isinstance(args, ta.Mapping):
        return json.dumps(dict(args), ensure_ascii=False)
    raise ValueError('tool call arguments must be a JSON object or string')


def render_mistral_assistant(message: ta.Mapping[str, ta.Any], *, close: bool = True) -> str:
    """Render one assistant turn (optional `[THINK]...[/THINK]`, content, and `[TOOL_CALLS]...`)."""

    out: list[str] = []
    reasoning = message.get('reasoning_content') or message.get('reasoning')
    if reasoning:
        out.append(f'{MISTRAL_THINK}{mistral_escape(str(reasoning))}{MISTRAL_THINK_END}')

    body = _render_content(message.get('content'))
    if body:
        out.append(body)

    for tc in message.get('tool_calls') or ():
        fn = tc.get('function', tc)
        name = mistral_escape(str(fn.get('name', '')))
        args_json = mistral_escape(_call_args_json(fn))
        out.append(f'{MISTRAL_TOOL_CALLS}{name}{MISTRAL_ARGS}{args_json}')

    if close:
        out.append(MISTRAL_EOS)
    return ''.join(out)


def render_mistral(
        messages: ta.Sequence[dict],
        tools: ta.Sequence[dict] | None = None,
        *,
        reasoning_effort: ta.Any = None,
        continuation: bool = False,
) -> str:
    """Render an OpenAI-style conversation in Mistral Tekken v15 format."""

    effort = mistral_effort_name(reasoning_effort)
    out: list[str] = []
    rest = list(messages)

    if not continuation:
        out.append(MISTRAL_BOS)
        sys_parts: list[str] = []
        while rest and rest[0].get('role') in ('system', 'developer'):
            txt = _render_content(rest[0].get('content'))
            if txt:
                sys_parts.append(txt)
            rest = rest[1:]
        if sys_parts:
            out.append(f'{MISTRAL_SYSTEM}' + '\n\n'.join(sys_parts) + f'{MISTRAL_SYSTEM_END}')
        if tools:
            tools_json = mistral_escape(json.dumps(list(tools), ensure_ascii=False))
            out.append(f'{MISTRAL_TOOLS}{tools_json}{MISTRAL_TOOLS_END}')
        settings_json = mistral_escape(json.dumps({'reasoning_effort': effort}, ensure_ascii=False))
        out.append(f'{MISTRAL_SETTINGS}{settings_json}{MISTRAL_SETTINGS_END}')

    for msg in rest:
        role = msg.get('role')
        if role in ('system', 'developer'):
            txt = _render_content(msg.get('content'))
            out.append(f'{MISTRAL_SYSTEM}{txt}{MISTRAL_SYSTEM_END}')
        elif role == 'user':
            out.append(f'{MISTRAL_INST}{_render_content(msg.get("content"))}{MISTRAL_INST_END}')
        elif role == 'tool':
            body = _render_content(msg.get('content'))
            out.append(f'{MISTRAL_TOOL_RESULTS}{body}{MISTRAL_TOOL_RESULTS_END}')
        elif role == 'assistant':
            out.append(render_mistral_assistant(msg, close=True))

    return ''.join(out)


##
# Answer reader (streaming + batch)


class MistralReader(ChatReader):
    """
    Incremental reader for a Mistral Tekken v15 assistant turn:

    - `[THINK] ... [/THINK]` -> `('reasoning', delta)`
    - plain text outside `[THINK]` / `[TOOL_CALLS]` -> `('content', delta)`
    - `[TOOL_CALLS]<name>[CALL_ID]<id>[ARGS]<json_args>` (repeatable) -> streaming OpenAI `('tool_call', delta)`
    """

    def __init__(self, *, enable_thinking: bool = True) -> None:
        super().__init__()

        self._enable_thinking = enable_thinking
        self._state: str = 'content'  # 'content' | 'reasoning' | 'call_name' | 'call_id' | 'call_args'
        self._reasoning_parts: list[str] = []
        self._content_parts: list[str] = []
        self._tool_calls: list[dict[str, ta.Any]] = []

        self._call_name_buf: list[str] = []
        self._call_id_buf: list[str] = []
        self._call_args_buf: list[str] = []
        self._call_idx: int = -1
        self._call_opened: bool = False

    def _open_call(self) -> list[ChatEvent]:
        if self._call_opened:
            return []
        name = ''.join(self._call_name_buf).strip()
        cid = ''.join(self._call_id_buf).strip()
        idx = len(self._tool_calls)
        if not cid:
            cid = f'call_{idx}'
        self._call_idx = idx
        self._call_opened = True
        self._tool_calls.append({
            'id': cid,
            'type': 'function',
            'function': {'name': name, 'arguments': ''},
        })
        return [(
            'tool_call',
            {
                'index': idx,
                'id': cid,
                'type': 'function',
                'function': {'name': name, 'arguments': ''},
            },
        )]

    def _finish_call(self) -> list[ChatEvent]:
        out: list[ChatEvent] = []
        if self._state == 'call_name':
            raw = ''.join(self._call_name_buf).strip()
            self._call_name_buf.clear()
            self._call_id_buf.clear()
            self._call_args_buf.clear()
            # Legacy JSON-array fallback: `[TOOL_CALLS][{"name": ..., "arguments": ...}]`
            if raw.startswith('['):
                try:
                    items = json.loads(raw)
                except json.JSONDecodeError:
                    items = None
                if isinstance(items, list):
                    for item in items:
                        if not isinstance(item, dict) or 'name' not in item:
                            continue
                        idx = len(self._tool_calls)
                        cid = str(item.get('id') or f'call_{idx}')
                        name = str(item['name'])
                        args = item.get('arguments', {})
                        args_s = args if isinstance(args, str) else json.dumps(args, ensure_ascii=False)
                        self._tool_calls.append({
                            'id': cid,
                            'type': 'function',
                            'function': {'name': name, 'arguments': args_s},
                        })
                        out.append((
                            'tool_call',
                            {'index': idx, 'id': cid, 'type': 'function', 'function': {'name': name, 'arguments': ''}},
                        ))
                        out.append(('tool_call', {'index': idx, 'function': {'arguments': args_s}}))
                    return out
            if raw:
                self._call_name_buf.append(raw)
                out.extend(self._open_call())
                self._tool_calls[self._call_idx]['function']['arguments'] = '{}'
                out.append(('tool_call', {'index': self._call_idx, 'function': {'arguments': '{}'}}))
        elif self._state == 'call_id':
            out.extend(self._open_call())
            self._tool_calls[self._call_idx]['function']['arguments'] = '{}'
            out.append(('tool_call', {'index': self._call_idx, 'function': {'arguments': '{}'}}))
        elif self._state == 'call_args':
            if not self._call_opened:
                out.extend(self._open_call())
            args_s = ''.join(self._call_args_buf)
            self._tool_calls[self._call_idx]['function']['arguments'] = args_s or '{}'

        self._call_name_buf.clear()
        self._call_id_buf.clear()
        self._call_args_buf.clear()
        self._call_opened = False
        self._call_idx = -1
        return out

    def feed(self, text: str) -> list[ChatEvent]:
        if not text:
            return []
        if self._state == 'reasoning':
            self._reasoning_parts.append(text)
            return [('reasoning', text)]
        if self._state == 'content':
            self._content_parts.append(text)
            return [('content', text)]
        if self._state == 'call_name':
            self._call_name_buf.append(text)
            return []
        if self._state == 'call_id':
            self._call_id_buf.append(text)
            return []
        if self._state == 'call_args':
            out = self._open_call()
            self._call_args_buf.append(text)
            out.append(('tool_call', {'index': self._call_idx, 'function': {'arguments': text}}))
            return out
        return []

    def mark(self, marker: str) -> list[ChatEvent]:
        out: list[ChatEvent] = []
        if marker == MISTRAL_THINK:
            if self._state in ('call_name', 'call_id', 'call_args'):
                out.extend(self._finish_call())
            self._state = 'reasoning'
            return out
        if marker == MISTRAL_THINK_END:
            if self._state == 'reasoning':
                self._state = 'content'
            return out
        if marker == MISTRAL_TOOL_CALLS:
            if self._state in ('call_name', 'call_id', 'call_args'):
                out.extend(self._finish_call())
            self._state = 'call_name'
            self._call_name_buf.clear()
            self._call_id_buf.clear()
            self._call_args_buf.clear()
            self._call_opened = False
            return out
        if marker == MISTRAL_CALL_ID and self._state == 'call_name':
            self._state = 'call_id'
            return out
        if marker == MISTRAL_ARGS and self._state in ('call_name', 'call_id'):
            self._state = 'call_args'
            out.extend(self._open_call())
            return out
        if marker == MISTRAL_EOS:
            if self._state in ('call_name', 'call_id', 'call_args'):
                out.extend(self._finish_call())
            self._state = 'content'
            return out
        return self.feed(marker)

    def finish(self) -> list[ChatEvent]:
        out: list[ChatEvent] = []
        if self._state in ('call_name', 'call_id', 'call_args'):
            out.extend(self._finish_call())
        self._state = 'content'
        return out

    def parsed(self, text: str) -> Parsed:
        return Parsed(
            content=''.join(self._content_parts),
            reasoning=''.join(self._reasoning_parts) or None,
            tool_calls=list(self._tool_calls),
        )


def parse_mistral(text: str, *, enable_thinking: bool = True) -> Parsed:
    reader = MistralReader(enable_thinking=enable_thinking)
    at = 0
    for m in _ANSWER_MARKER_RE.finditer(text):
        reader.feed(text[at:m.start()])
        reader.mark(m.group(0))
        at = m.end()
    reader.feed(text[at:])
    reader.finish()
    return reader.parsed(text)


##


def speaks_mistral(tok: Tokenizer) -> bool:
    return all(t in tok.special for t in MISTRAL_REQUIRED_TOKENS)


class MistralChatProtocol(ChatProtocol):
    def __init__(self, tok: Tokenizer, *, reasoning_effort: ta.Any = None) -> None:
        super().__init__()

        missing = [t for t in MISTRAL_REQUIRED_TOKENS if t not in tok.special]
        if missing:
            raise ValueError(f'the tokenizer has no {", ".join(missing)}')

        mistral_effort_name(reasoning_effort)

        self._tok = tok
        self._reasoning_effort = reasoning_effort
        self._eos_id = tok.special[MISTRAL_EOS]
        self._eos = frozenset(i for i in (self._eos_id, tok.eos_id) if i is not None)
        self._frames = MistralFrameTokens(
            think=tok.special[MISTRAL_THINK],
            think_end=tok.special[MISTRAL_THINK_END],
            tool_calls=tok.special[MISTRAL_TOOL_CALLS],
            args=tok.special[MISTRAL_ARGS],
            ends=self._eos,
        )

    @property
    def name(self) -> str:
        return 'mistral'

    @property
    def eos_ids(self) -> ta.AbstractSet[int]:
        return self._eos

    def reasoning_effort(self, value: ta.Any) -> tuple[ta.Any, bool | None]:
        if value is None:
            return None, None
        mistral_effort_name(value)
        return value, None

    def _effort(self, enable_thinking: bool, reasoning_effort: ta.Any) -> str:
        if reasoning_effort is not None:
            return mistral_effort_name(reasoning_effort)
        if not enable_thinking:
            return 'low'
        return mistral_effort_name(self._reasoning_effort)

    def render(
            self,
            messages: ta.Sequence[dict],
            tools: ta.Sequence[dict] | None = None,
            *,
            enable_thinking: bool = True,
            reasoning_effort: ta.Any = None,
            continuation: bool = False,
    ) -> str:
        return render_mistral(
            messages,
            tools,
            reasoning_effort=self._effort(enable_thinking, reasoning_effort),
            continuation=continuation,
        )

    def encode(self, text: str) -> list[int]:
        ids: list[int] = []
        at = 0
        for m in _CONTROL_RE.finditer(text):
            plain = text[at:m.start()]
            if plain:
                ids.extend(self._tok.encode(mistral_unescape(plain), add_bos=False, parse_special=False))
            ids.append(self._tok.special[m.group(0)])
            at = m.end()
        tail = text[at:]
        if tail:
            ids.extend(self._tok.encode(mistral_unescape(tail), add_bos=False, parse_special=False))
        return ids

    def generation_prompt(self, rendered: str) -> str:
        return ''

    def answer_prefix(self, *, enable_thinking: bool = True) -> str:
        return ''

    def reader(self, tools: ta.Sequence[dict] | None = None, *, enable_thinking: bool = True) -> ChatReader:
        return MistralReader(enable_thinking=enable_thinking)

    def parse(self, text: str, tools: ta.Sequence[dict] | None = None, *, enable_thinking: bool = True) -> Parsed:
        return parse_mistral(text, enable_thinking=enable_thinking)

    def constraint(
            self,
            tools: ta.Sequence[dict] | None,
            tool_choice: ta.Any,
            response_format: ta.Any,
            *,
            enable_thinking: bool = True,
    ) -> ta.Any:
        """
        Tekken v15 grammar constraint for Mistral 5:
        - With `tools` (unless `tool_choice='none'` alongside JSON `response_format`): constrains every
          `[TOOL_CALLS]<name>[ARGS]<json>` call to declared tools and JSON schemas, enforcing `tool_choice` (`'auto'`,
          `'none'`, `'required'`, or a named function).
        - With `response_format` (`json_object` / `json_schema`): holds the answer after optional `[THINK]...[/THINK]`
          to one JSON value matching the schema, then `</s>`.
        - Otherwise: forbids undeclared `[TOOL_CALLS]` / stray control tokens, and with `enable_thinking=False`
          forbids `[THINK]` / `[/THINK]`.
        """

        schema = response_format_schema(response_format)
        if tools and tool_choice != 'none':
            return MistralToolConstraint(
                self._tok,
                self._frames,
                tools,
                tool_choice or 'auto',
                thinking=enable_thinking,
            )
        if schema is not None:
            return MistralJsonConstraint(
                self._tok,
                self._frames,
                schema,
                thinking=enable_thinking,
            )
        if tools:
            return MistralToolConstraint(
                self._tok,
                self._frames,
                tools,
                'none',
                thinking=enable_thinking,
            )
        return MistralPlainConstraint(
            self._tok,
            self._frames,
            thinking=enable_thinking,
        )

    def check(self, tools: ta.Sequence[dict] | None, tool_choice: ta.Any, response_format: ta.Any) -> None:
        only = tool_choice_function(tool_choice)
        if tool_choice not in (None, 'auto', 'none', 'required') and only is None:
            raise ValueError(f'unsupported tool_choice: {tool_choice!r}')
        if tool_choice == 'required' and not tools:
            raise ValueError('tool_choice="required" requires tools')
        if only is not None:
            declared = {str(t.get('function', t).get('name')) for t in (tools or ())}
            if only not in declared:
                raise ValueError(f'tool_choice {only!r} is not declared in tools')
        if response_format is not None:
            if not isinstance(response_format, ta.Mapping):
                raise ValueError(f'unsupported response_format: {response_format!r}')  # noqa: TRY004
            rtype = response_format.get('type')
            if rtype not in (None, 'text', 'json_object', 'json_schema'):
                raise ValueError(f'unsupported response_format type: {rtype!r}')

    def answer_segment(self, msg: dict) -> str:
        return render_mistral_assistant(msg, close=True)

    def close_answer(self, out_ids: ta.Sequence[int]) -> list[int]:
        ids = list(out_ids)
        if not ids or ids[-1] != self._eos_id:
            ids.append(self._eos_id)
        return ids

    def describe(self) -> dict[str, ta.Any]:
        return {
            'chat_format': self.name,
            'open_think': False,
            'reasoning_effort': self._reasoning_effort or MISTRAL_DEFAULT_EFFORT,
        }


def _make_mistral_protocol(tok: Tokenizer, options: ChatOptions) -> ChatProtocol:
    return MistralChatProtocol(tok, reasoning_effort=options.reasoning_effort)


MISTRAL_CHAT_FAMILY = ChatProtocolFamily(
    name='mistral',
    speaks=speaks_mistral,
    make=_make_mistral_protocol,
    format_names=('mistral',),
    priority=10,
)
