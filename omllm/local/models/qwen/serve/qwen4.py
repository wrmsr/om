"""
Qwen4's chat protocol (Qwen4-35B-A3B and successors): ChatML turns with explicit reasoning effort, separate user
system/developer turns, dedicated `tool` role turns, `<think>...</think>` without surrounding padding newlines, and
`<tool_call>` blocks in the `<function=name><parameter=key>...</parameter></function>` syntax.

Rendering matches the checkpoint's reference format established by rendering its compatibility template as a black box
over conversations (nothing here is derived from template source) and by the public Qwen4 tokenizer documentation:

  - Every conversation opens with a system turn stating the reasoning effort (`Reasoning effort is set to {effort}.`),
    followed (when tools are supplied) by `\n\n` and the `# Tools` block.
  - User `system` and `developer` messages render as separate `<|im_start|>system\n...<|im_end|>\n` turns after the
    initial effort/tools system turn.
  - Assistant turns render `<|im_start|>assistant\n<think>{reasoning}</think>{content}{tool_calls}<|im_end|>\n` with
    reasoning and content trimmed and `<tool_call>` blocks concatenated directly.
  - Tool results render as `<|im_start|>tool\n{content}\n<|im_end|>\n`, reordering consecutive text-only tool runs
    to match the preceding assistant turn's `tool_calls` order when every result carries a matching `tool_call_id`.
  - The generation prompt ends with `<|im_start|>assistant\n<think>` (thinking on, no trailing newline) or
    `<|im_start|>assistant\n<think></think>` (thinking off).

Anti-injection: special tokens (`<|im_start|>`, `<|im_end|>`, `<think>`, `</think>`, `<tool_call>`, `</tool_call>`,
etc.) are protocol framing only. Message text (and tool declaration JSON) is escaped (`qwen4_escape`) in rendered
prompts and encoded with `parse_special=False` in `Qwen4ChatProtocol.encode`, so literal `<think>` or `<|im_end|>` in
user/tool text stays ordinary BPE text tokenized together with surrounding text (matching Qwen4's native tokenizer).
On the output side, `Qwen4Reader` only transitions on special tokens delivered via `ChatReader.mark`, never on plain
text that happens to spell a tag.
"""
import re
import typing as ta

from omcore import check

from ....constrain.grammar import JsonConstraint
from ....constrain.grammar import ToolConstraint
from ....constrain.grammar import response_format_schema
from ....constrain.schemas import schema_only_text
from ....serve.protocols import ChatEvent
from ....serve.protocols import ChatOptions
from ....serve.protocols import ChatProtocol
from ....serve.protocols import ChatProtocolFamily
from ....serve.protocols import ChatReader
from ....serve.protocols import Parsed
from ....tokenizer import Tokenizer
from .chat import _FUNCTION_RE
from .chat import _PARAMETER_CLOSE
from .chat import _PARAMETER_END
from .chat import _PARAMETER_OPEN_RE
from .chat import _PARAMETER_RE
from .chat import _arguments
from .chat import _parameter_schemas
from .chat import _split_think
from .chat import _text_of
from .chat import _tojson
from .chat import parameter_value


##


QWEN4_IM_START = '<|im_start|>'
QWEN4_IM_END = '<|im_end|>'
QWEN4_THINK_OPEN = '<think>'
QWEN4_THINK_CLOSE = '</think>'
QWEN4_TOOL_OPEN = '<tool_call>'
QWEN4_TOOL_CLOSE = '</tool_call>'

QWEN4_REQUIRED_TOKENS = (
    QWEN4_IM_START,
    QWEN4_IM_END,
    QWEN4_THINK_OPEN,
    QWEN4_THINK_CLOSE,
    QWEN4_TOOL_OPEN,
    QWEN4_TOOL_CLOSE,
)

# Every special token in Qwen4 starts with '<'; escaping '<' in message text guarantees no special token survives.
QWEN4_MARKER_OPEN = '<'
QWEN4_ESCAPE = '\u241b'

_UNESCAPE_RE = re.compile(f'{QWEN4_ESCAPE}({QWEN4_ESCAPE})?')
_TAG_RE = re.compile(r'<think>|</think>|<tool_call>|</tool_call>')


def qwen4_escape(text: str) -> str:
    """
    Escape message text in a rendered prompt so it holds no protocol special token, while doubling any existing escape
    character so `qwen4_unescape` recovers the original text losslessly.
    """

    text = text.replace(QWEN4_ESCAPE, QWEN4_ESCAPE * 2)
    return text.replace(QWEN4_MARKER_OPEN, QWEN4_MARKER_OPEN + QWEN4_ESCAPE)


def qwen4_unescape(text: str) -> str:
    return _UNESCAPE_RE.sub(lambda m: m.group(1) or '', text)


def _identity(text: str) -> str:
    return text


QWEN4_EFFORTS: tuple[str, ...] = ('off', 'low', 'high', 'xhigh')
QWEN4_DEFAULT_EFFORT = 'high'

QWEN4_EFFORT_ALIASES: ta.Mapping[str, str] = {
    'none': 'off',
    'minimal': 'low',
    'medium': 'high',
    'max': 'xhigh',
}


def qwen4_reasoning_effort(value: ta.Any) -> tuple[str | None, bool | None]:
    """
    Normalize a request's `reasoning_effort` to (Qwen4 effort name or None, settled enable_thinking or None).
    Accepts Qwen4's native levels (`off`, `low`, `high`, `xhigh`) plus OpenAI aliases (`none`, `minimal`, `medium`,
    `max`).
    """

    if value is None:
        return None, None
    v = str(value).lower()
    v = QWEN4_EFFORT_ALIASES.get(v, v)
    if v not in QWEN4_EFFORTS:
        raise ValueError(
            f'reasoning_effort must be one of {", ".join(QWEN4_EFFORTS)} '
            f'(or {", ".join(QWEN4_EFFORT_ALIASES)}): {value!r}',
        )
    if v == 'off':
        return 'off', False
    return v, None


QWEN4_TOOLS_PREAMBLE = (
    '# Tools\n'
    '\n'
    'You may call one or more functions to assist with the user query.\n'
    '\n'
    'You are provided with function signatures within <tools></tools> XML tags:\n'
    '<tools>'
)

QWEN4_TOOLS_POSTAMBLE = (
    '\n'
    '</tools>\n'
    '\n'
    'If you choose to call a function, use exactly this format:\n'
    '<tool_call>\n'
    '<function={function-name}>\n'
    '<parameter={parameter-name}>\n'
    '{parameter-value}\n'
    '</parameter>\n'
    '</function>\n'
    '</tool_call>'
)


def _render_tools_block(tools: ta.Sequence[dict], *, escape: bool = True) -> str:
    esc = qwen4_escape if escape else _identity
    # Escape `<tools>`/`</tools>` and tool JSON bodies so untrusted descriptions never forge special tokens, while
    # keeping the `<tool_call>`/`</tool_call>` protocol markers in the instruction intact.
    pre = esc(QWEN4_TOOLS_PREAMBLE)
    decls = ''.join('\n' + esc(_tojson(t)) for t in tools)
    post = (
        '\n'
        + esc('</tools>')
        + '\n\nIf you choose to call a function, use exactly this format:\n'
        + QWEN4_TOOL_OPEN + '\n'
        + esc('<function={function-name}>\n<parameter={parameter-name}>\n{parameter-value}\n</parameter>\n</function>')
        + '\n' + QWEN4_TOOL_CLOSE
    )
    return pre + decls + post


def _has_non_text_parts(content: ta.Any) -> bool:
    if not isinstance(content, list):
        return False
    return any(not (isinstance(p, dict) and p.get('type') == 'text') for p in content)


def render_qwen4_tool_call(fn: ta.Mapping[str, ta.Any], *, escape: bool = True) -> str:
    """One tool call in Qwen4 function syntax, `<tool_call>` through `</tool_call>`."""

    esc = qwen4_escape if escape else _identity
    out = [f'{QWEN4_TOOL_OPEN}\n{esc("<function=" + str(fn.get("name")) + ">")}\n']
    for key, value in _arguments(dict(fn)).items():
        val = value if isinstance(value, str) else _tojson(value)
        out.append(f'{esc("<parameter=" + str(key) + ">")}\n{esc(val)}\n{esc("</parameter>")}\n')
    out.append(f'{esc("</function>")}\n{QWEN4_TOOL_CLOSE}')
    return ''.join(out)


def render_qwen4_assistant(
        m: ta.Mapping[str, ta.Any],
        *,
        with_reasoning: bool = True,
        escape: bool = True,
) -> str:
    """One assistant turn, `<|im_start|>assistant\n` through `<|im_end|>\n`."""

    esc = qwen4_escape if escape else _identity
    content = _text_of(m.get('content'))
    reasoning = m.get('reasoning_content')
    if not isinstance(reasoning, str):
        alt = m.get('reasoning')
        if isinstance(alt, str):
            reasoning = alt
        else:
            reasoning, content = _split_think(content)

    r = reasoning.strip() if with_reasoning else ''
    c = content.strip()
    out = [f'{QWEN4_IM_START}assistant\n{QWEN4_THINK_OPEN}{esc(r)}{QWEN4_THINK_CLOSE}{esc(c)}']
    for tc in m.get('tool_calls') or []:
        out.append(render_qwen4_tool_call(tc.get('function', tc), escape=escape))
    out.append(f'{QWEN4_IM_END}\n')
    return ''.join(out)


def render_qwen4(
        messages: ta.Sequence[dict],
        tools: ta.Sequence[dict] | None = None,
        *,
        add_generation_prompt: bool = True,
        enable_thinking: bool = True,
        preserve_thinking: bool = True,
        reasoning_effort: str | None = None,
        open_think: bool = True,
        continuation: bool = False,
        escape: bool = True,
) -> str:
    """
    Render an OpenAI-style conversation in Qwen4's chat protocol. `continuation=True` omits the opening effort/tools
    system turn (used when appending turns to an already-rendered conversation).
    """

    esc = qwen4_escape if escape else _identity
    effort = reasoning_effort
    if effort is None:
        effort = QWEN4_DEFAULT_EFFORT if enable_thinking else 'off'
    else:
        if effort not in QWEN4_EFFORTS:
            raise ValueError(f'unknown Qwen4 reasoning effort: {effort!r}')
        if enable_thinking and effort == 'off':
            raise ValueError('conflicting thinking settings: enable_thinking=True with reasoning_effort="off"')
        if not enable_thinking and effort != 'off':
            raise ValueError(f'conflicting thinking settings: enable_thinking=False with reasoning_effort={effort!r}')

    out: list[str] = []
    if not continuation:
        sys_head = f'Reasoning effort is set to {effort}.'
        if tools:
            sys_head = sys_head + '\n\n' + _render_tools_block(tools, escape=escape)
        out.append(f'{QWEN4_IM_START}system\n{sys_head}{QWEN4_IM_END}\n')

    msgs = list(messages)
    last_user = -1
    for idx in range(len(msgs) - 1, -1, -1):
        if msgs[idx].get('role') == 'user':
            last_user = idx
            break

    last_call_order: list[str] | None = None
    i = 0
    while i < len(msgs):
        m = msgs[i]
        role = m.get('role')

        if role in ('system', 'developer'):
            last_call_order = None
            content = _text_of(m.get('content'))
            out.append(f'{QWEN4_IM_START}system\n{esc(content)}{QWEN4_IM_END}\n')
            i += 1

        elif role == 'user':
            last_call_order = None
            content = _text_of(m.get('content'))
            out.append(f'{QWEN4_IM_START}user\n{esc(content)}{QWEN4_IM_END}\n')
            i += 1

        elif role == 'assistant':
            keep = preserve_thinking or i > last_user
            out.append(render_qwen4_assistant(m, with_reasoning=keep, escape=escape))
            calls = m.get('tool_calls') or []
            if calls and all(tc.get('id') is not None for tc in calls):
                last_call_order = [str(tc['id']) for tc in calls]
            else:
                last_call_order = None
            i += 1

        elif role == 'tool':
            j = i
            while j < len(msgs) and msgs[j].get('role') == 'tool':
                j += 1
            run = msgs[i:j]
            if last_call_order:
                rank = {cid: pos for pos, cid in enumerate(last_call_order)}
                if all(
                        tm.get('tool_call_id') is not None and
                        str(tm['tool_call_id']) in rank and
                        not _has_non_text_parts(tm.get('content'))
                        for tm in run
                ):
                    run = sorted(run, key=lambda tm: rank[str(tm['tool_call_id'])])
            for tm in run:
                raw_content = tm.get('content')
                if raw_content is not None and not isinstance(raw_content, (str, list)):
                    content = _tojson(raw_content)
                else:
                    content = _text_of(raw_content)
                out.append(f'{QWEN4_IM_START}tool\n{esc(content)}\n{QWEN4_IM_END}\n')
            last_call_order = None
            i = j

        else:
            raise ValueError(f'unknown message role: {role!r}')

    if add_generation_prompt:
        out.append(f'{QWEN4_IM_START}assistant\n')
        if not enable_thinking:
            out.append(f'{QWEN4_THINK_OPEN}{QWEN4_THINK_CLOSE}')
        elif open_think:
            out.append(QWEN4_THINK_OPEN)

    return ''.join(out)


##


class Qwen4Reader(ChatReader):
    """
    Incremental token-marker-aware reader for Qwen4 answers: special tokens (`<think>`, `</think>`, `<tool_call>`,
    `</tool_call>`) arrive via `mark`, while ordinary text arrives via `feed` and never triggers state transitions even
    if it spells a tag. Streamed deltas concatenate identically to `parsed()`.
    """

    def __init__(
            self,
            tools: ta.Sequence[dict] | None = None,
            *,
            think_open: bool = True,
    ) -> None:
        super().__init__()

        self._tools = tools
        self._events: list[ChatEvent] = []
        self._state = 'think' if think_open else 'content'  # 'think' | 'content' | 'call'

        self._n_calls = 0
        self._call_text = ''
        self._call_name = ''
        self._call_head_done = False
        self._call_args_sent = 0
        self._call_args_any = False
        self._call_param_open = False

    def feed(self, text: str) -> list[ChatEvent]:
        return self._keep(self._take(text) if text else [])

    def mark(self, marker: str) -> list[ChatEvent]:
        return self._keep(self._mark(marker))

    def finish(self) -> list[ChatEvent]:
        out: list[ChatEvent] = []
        if self._state == 'call':
            out.extend(self._end_call())
            self._state = 'content'
        return self._keep(out)

    def _keep(self, events: list[ChatEvent]) -> list[ChatEvent]:
        self._events.extend(events)
        return events

    def parsed(self, text: str = '') -> Parsed:
        reasoning: list[str] = []
        content: list[str] = []
        calls: list[dict] = []

        for kind, payload in self._events:
            if kind == 'reasoning':
                reasoning.append(payload)
            elif kind == 'content':
                content.append(payload)
            else:
                i = payload['index']
                if 'id' in payload:
                    calls.append({
                        'id': payload['id'],
                        'type': 'function',
                        'function': {'name': payload['function']['name'], 'arguments': ''},
                    })
                calls[i]['function']['arguments'] += payload['function']['arguments']

        for c in calls:
            c['function']['arguments'] = c['function']['arguments'] or '{}'

        return Parsed(
            ''.join(content),
            ''.join(reasoning) if reasoning else None,
            calls,
        )

    def _take(self, text: str) -> list[ChatEvent]:
        if self._state == 'think':
            return [('reasoning', text)]
        if self._state == 'call':
            self._call_text += text
            return self._stream_call(final=False)
        return [('content', text)]

    def _mark(self, marker: str) -> list[ChatEvent]:
        out: list[ChatEvent] = []
        if marker == QWEN4_THINK_OPEN:
            if self._state == 'call':
                out.extend(self._end_call())
            self._state = 'think'
            return out
        if marker == QWEN4_THINK_CLOSE:
            if self._state == 'call':
                out.extend(self._end_call())
            self._state = 'content'
            return out
        if marker == QWEN4_TOOL_OPEN:
            if self._state == 'call':
                out.extend(self._end_call())
            self._state = 'call'
            return out
        if marker == QWEN4_TOOL_CLOSE:
            if self._state == 'call':
                out.extend(self._end_call())
                self._state = 'content'
            return out
        return self._take(marker)

    def _stream_call(self, final: bool) -> list[ChatEvent]:
        out: list[ChatEvent] = []
        idx = self._n_calls
        text = self._call_text

        if not self._call_head_done:
            m = _FUNCTION_RE.match(text)
            if m is None:
                return out
            self._call_name = m.group(1).strip()
            out.append(('tool_call', {
                'index': idx,
                'id': f'call_{idx}',
                'type': 'function',
                'function': {'name': self._call_name, 'arguments': ''},
            }))
            self._call_head_done = True
            self._call_args_sent = m.end()

        schemas = _parameter_schemas(self._tools, self._call_name)
        pieces: list[str] = []

        while True:
            if self._call_param_open:
                end = text.find(_PARAMETER_CLOSE, self._call_args_sent)
                if end < 0:
                    stop = len(text)
                    for n in range(min(len(_PARAMETER_END), stop - self._call_args_sent), 0, -1):
                        if _PARAMETER_END.startswith(text[stop - n:]):
                            stop -= n
                            break
                    if stop > self._call_args_sent:
                        pieces.append(_tojson(text[self._call_args_sent:stop])[1:-1])
                        self._call_args_sent = stop
                    break

                stop = end - 1 if end > self._call_args_sent and text[end - 1] == '\n' else end
                pieces.append(_tojson(text[self._call_args_sent:stop])[1:-1] + '"')
                self._call_args_sent = end + len(_PARAMETER_CLOSE)
                self._call_param_open = False
                continue

            om = _PARAMETER_OPEN_RE.match(text, self._call_args_sent)
            if om is None:
                break
            if om.end() == len(text) and not om.group(0).endswith('\n') and not final:
                break
            key = om.group(1).strip()
            lead = ('{' if not self._call_args_any else ', ') + _tojson(key) + ': '

            if schema_only_text(schemas.get(key)):
                pieces.append(lead + '"')
                self._call_param_open = True
                self._call_args_any = True
                self._call_args_sent = om.end()
                continue

            pm = _PARAMETER_RE.match(text, om.start(1) - len('<parameter='))
            if pm is None:
                break
            pieces.append(lead + _tojson(parameter_value(pm.group(2), schemas.get(key))))
            self._call_args_any = True
            self._call_args_sent = pm.end()

        if final and self._call_head_done:
            pieces.append('}' if self._call_args_any else '{}')
            self._n_calls += 1

        if pieces:
            out.append(('tool_call', {'index': idx, 'function': {'arguments': ''.join(pieces)}}))

        return out

    def _end_call(self) -> list[ChatEvent]:
        out = self._stream_call(final=True)
        self._call_text = ''
        self._call_name = ''
        self._call_head_done = False
        self._call_args_sent = 0
        self._call_args_any = False
        self._call_param_open = False
        return out


def parse_qwen4(
        text: str,
        *,
        think_open: bool = True,
        tools: ta.Sequence[dict] | None = None,
) -> Parsed:
    """
    Parse a finished Qwen4 answer from plain text by feeding literal `<think>`, `</think>`, `<tool_call>`,
    `</tool_call>` tags to `Qwen4Reader.mark`. The serving engine reads token streams directly via `Qwen4Reader`.
    """

    reader = Qwen4Reader(tools, think_open=think_open)
    at = 0
    for m in _TAG_RE.finditer(text):
        if m.start() > at:
            reader.feed(text[at:m.start()])
        reader.mark(m.group(0))
        at = m.end()
    if at < len(text):
        reader.feed(text[at:])
    reader.finish()
    return reader.parsed(text)


##


def speaks_qwen4(tok: Tokenizer) -> bool:
    """Whether `tok` belongs to a Qwen4 checkpoint."""

    if not all(t in tok.special for t in QWEN4_REQUIRED_TOKENS):
        return False
    if tok.tokenizer_class == 'Qwen4Tokenizer':
        return True
    tmpl = tok.chat_template or ''
    return '<|im_start|>tool' in tmpl and 'Reasoning effort is set to' in tmpl


class Qwen4ChatProtocol(ChatProtocol):
    def __init__(
            self,
            tok: Tokenizer,
            *,
            open_think: bool | None = None,
            preserve_thinking: bool = True,
            reasoning_effort: ta.Any = None,
    ) -> None:
        super().__init__()

        missing = [t for t in QWEN4_REQUIRED_TOKENS if t not in tok.special]
        if missing:
            raise ValueError(f'the tokenizer has no {", ".join(missing)}')

        unbroken = [t for t in tok.special if QWEN4_MARKER_OPEN not in t]
        if unbroken:
            raise ValueError(f'special tokens that do not contain {QWEN4_MARKER_OPEN!r}: {", ".join(unbroken[:8])}')

        norm_effort, _ = qwen4_reasoning_effort(reasoning_effort)

        self._tok = tok
        self._open_think = True if open_think is None else open_think
        self._preserve_thinking = preserve_thinking
        self._reasoning_effort = norm_effort

        self._im_end = tok.special[QWEN4_IM_END]
        self._eos = frozenset(
            i
            for i in (
                self._im_end,
                tok.eos_id,
                tok.special.get('<|endoftext|>'),
            )
            if i is not None
        )

    @property
    def name(self) -> str:
        return 'qwen4'

    @property
    def open_think(self) -> bool:
        return self._open_think

    @property
    def eos_ids(self) -> ta.AbstractSet[int]:
        return self._eos

    def reasoning_effort(self, value: ta.Any) -> tuple[ta.Any, bool | None]:
        return qwen4_reasoning_effort(value)

    def _opened(self, enable_thinking: bool) -> bool:
        return self._open_think and enable_thinking

    def _resolve_effort(self, enable_thinking: bool, reasoning_effort: ta.Any) -> str:
        if reasoning_effort is not None:
            norm, _ = qwen4_reasoning_effort(reasoning_effort)
            eff = check.not_none(norm)
            if enable_thinking and eff == 'off':
                raise ValueError('conflicting thinking settings: enable_thinking=True with reasoning_effort="off"')
            if not enable_thinking and eff != 'off':
                raise ValueError(f'conflicting thinking settings: enable_thinking=False with reasoning_effort={eff!r}')
            return eff
        if not enable_thinking:
            return 'off'
        if self._reasoning_effort is not None and self._reasoning_effort != 'off':
            return self._reasoning_effort
        return QWEN4_DEFAULT_EFFORT

    # prompts

    def render(
            self,
            messages: ta.Sequence[dict],
            tools: ta.Sequence[dict] | None = None,
            *,
            enable_thinking: bool = True,
            reasoning_effort: ta.Any = None,
            continuation: bool = False,
    ) -> str:
        eff = self._resolve_effort(enable_thinking, reasoning_effort)
        return render_qwen4(
            messages,
            tools,
            add_generation_prompt=True,
            enable_thinking=enable_thinking,
            preserve_thinking=self._preserve_thinking,
            reasoning_effort=eff,
            open_think=self._open_think,
            continuation=continuation,
            escape=True,
        )

    def encode(self, text: str) -> list[int]:
        """
        Encode a rendered prompt: protocol special tokens become their special IDs, and everything between them is
        unescaped and encoded as plain text (`parse_special=False`) so user/tool text never injects special tokens.
        """

        tok = self._tok
        ids: list[int] = []
        if tok.add_bos and tok.bos_id is not None:
            ids.append(tok.bos_id)
        for chunk in check.not_none(tok.special_re).split(text):
            if not chunk:
                continue
            sid = tok.special.get(chunk)
            if sid is not None:
                ids.append(sid)
            else:
                ids.extend(tok.encode(qwen4_unescape(chunk), add_bos=False, parse_special=False))
        return ids

    def generation_prompt(self, rendered: str) -> str:
        at = rendered.rfind(f'{QWEN4_IM_START}assistant')
        return rendered[at:] if at >= 0 else ''

    def answer_prefix(self, *, enable_thinking: bool = True) -> str:
        return QWEN4_THINK_OPEN if self._opened(enable_thinking) else ''

    # answers

    def reader(self, tools: ta.Sequence[dict] | None = None, *, enable_thinking: bool = True) -> ChatReader:
        return Qwen4Reader(tools, think_open=self._opened(enable_thinking))

    def parse(self, text: str, tools: ta.Sequence[dict] | None = None, *, enable_thinking: bool = True) -> Parsed:
        return parse_qwen4(text, think_open=self._opened(enable_thinking), tools=tools)

    def constraint(
            self,
            tools: ta.Sequence[dict] | None,
            tool_choice: ta.Any,
            response_format: ta.Any,
            *,
            enable_thinking: bool = True,
    ) -> ta.Any:
        opened = self._opened(enable_thinking)
        if tools:
            return ToolConstraint(
                self._tok,
                tools,
                tool_choice or 'auto',
                thinking=enable_thinking,
                think_open=opened,
                syntax='function',
            )
        schema = response_format_schema(response_format)
        if schema is not None:
            return JsonConstraint(self._tok, schema, thinking=enable_thinking, think_open=opened)
        return None

    def check(self, tools: ta.Sequence[dict] | None, tool_choice: ta.Any, response_format: ta.Any) -> None:
        pass

    # the conversation continued

    def answer_segment(self, msg: dict) -> str:
        return render_qwen4_assistant(msg, with_reasoning=True, escape=True)

    def close_answer(self, out_ids: ta.Sequence[int]) -> list[int]:
        ids = list(out_ids)
        if not ids or ids[-1] != self._im_end:
            ids.append(self._im_end)
        ids.extend(self._tok.encode('\n', add_bos=False, parse_special=False))
        return ids

    def describe(self) -> dict[str, ta.Any]:
        return {
            'chat_format': self.name,
            'open_think': self._open_think,
            'reasoning_effort': (
                self._reasoning_effort if self._reasoning_effort is not None else QWEN4_DEFAULT_EFFORT
            ),
        }


def _make_qwen4_protocol(tok: Tokenizer, options: ChatOptions) -> ChatProtocol:
    return Qwen4ChatProtocol(
        tok,
        open_think=options.open_think,
        preserve_thinking=options.preserve_thinking,
        reasoning_effort=options.reasoning_effort,
    )


QWEN4_CHAT_FAMILY = ChatProtocolFamily(
    name='qwen4',
    speaks=speaks_qwen4,
    make=_make_qwen4_protocol,
    format_names=('qwen4',),
    priority=5,
)
