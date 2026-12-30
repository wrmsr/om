"""
Muse Glimmer 1.5 chat protocol: framed recipient-routed messages with ATEM tool calls and anti-injection escaping.

    <|begin_of_text|><|start|>system<|message|>...<|eot|>
    <|start|>user<|message|>...<|eot|>
    <|start|>assistant to=self<|message|>...<|eom|>
    <|start|>assistant to=user<|message|>...<|eot|>

Tool calls travel on recipient `to=<func_name>` with `<atem:function_calls>` / `<atem:invoke>` / `<atem:parameter>`
XML-like blocks, and tool results return as:

    <|start|>tool <name><|message|><tool_output name="...">...</tool_output><|eot|>

A turn ends on `<|eot|>` (or `<|end_of_text|>`); `<|eom|>` ends a message inside a turn without ending generation.
"""
import html
import json
import re
import typing as ta

from ....constrain.grammar import response_format_schema
from ....constrain.grammar import tool_choice_function
from ....constrain.schemas import schema_only_text
from ....constrain.schemas import schema_takes_text
from ....serve.protocols import ChatEvent
from ....serve.protocols import ChatOptions
from ....serve.protocols import ChatProtocol
from ....serve.protocols import ChatProtocolFamily
from ....serve.protocols import ChatReader
from ....serve.protocols import Parsed
from ....tokenizer import Tokenizer
from ..constrain.atem import MuseFrameTokens
from ..constrain.atem import MuseJsonConstraint
from ..constrain.atem import MusePlainConstraint
from ..constrain.atem import MuseToolConstraint
from ..constrain.atem import muse_flat_tools


##


MUSE_BOS = '<|begin_of_text|>'
MUSE_EOS = '<|end_of_text|>'
MUSE_START = '<|start|>'
MUSE_MESSAGE = '<|message|>'
MUSE_EOM = '<|eom|>'
MUSE_EOT = '<|eot|>'

MUSE_REQUIRED_TOKENS = (
    MUSE_BOS,
    MUSE_EOS,
    MUSE_START,
    MUSE_MESSAGE,
    MUSE_EOM,
    MUSE_EOT,
)

MUSE_EFFORT_MAP: ta.Mapping[str, int] = {
    'low': 8,
    'medium': 32,
    'high': 256,
    'xhigh': 512,
}

MUSE_DEFAULT_EFFORT = 'xhigh'
MUSE_CUTOFF_DATE = '2026-02-28'

_NON_TOOL_RECIPIENTS = frozenset({'', 'self', 'user', 'commentary', 'developer'})

_MARKER_RE = re.compile(r'<\|(?:start|message|eom|eot|end_of_text|begin_of_text)\|>')
_INVOKE_RE = re.compile(r'<atem:invoke\s+name="([^"]*)"\s*>(.*?)</atem:invoke>', re.DOTALL)
_PARAM_RE = re.compile(r'<atem:parameter\s+name="([^"]*)"\s*>(.*?)</atem:parameter>', re.DOTALL)
_RECIPIENT_RE = re.compile(r'(?:^|\s)to=([^\s<]+)\s*$')
_INLINE_TO_RE = re.compile(r'(?:^|\s+)to=([^\s<]+)\s*$')
_INLINE_WS_TO_RE = re.compile(r'\s+to=([^\s<]+)\s*$')
_TAIL_WS_TO_RE = re.compile(r'(?:\s+(?:t|to|to=[^\s<]*\s*)|\s+)$')
_HEAD_TO_RE = re.compile(r'^(?:t|to|to=[^\s<]*\s*)$')


def muse_escape(value: ta.Any) -> str:
    """Neutralise special control sequences and bare media tags in caller-supplied text."""

    return (
        str(value)
        .replace('<|', '< |')
        .replace('<image>', '< image>')
        .replace('<video>', '< video>')
    )


def muse_escape_header(value: ta.Any) -> str:
    return muse_escape(value).replace('\r', ' ').replace('\n', ' ')


def muse_escape_attr(value: ta.Any) -> str:
    return (
        muse_escape_header(value)
        .replace('&', '&amp;')
        .replace('"', '&quot;')
        .replace("'", '&#39;')
        .replace('<', '&lt;')
        .replace('>', '&gt;')
    )


def muse_effort_name(value: ta.Any) -> str:
    if value is None:
        return MUSE_DEFAULT_EFFORT
    if isinstance(value, str) and value in MUSE_EFFORT_MAP:
        return value
    raise ValueError(f'Unsupported reasoning_effort: {value!r}. Expected one of: {", ".join(MUSE_EFFORT_MAP)}.')


def _tojson(v: ta.Any) -> str:
    return json.dumps(v, ensure_ascii=False)


def _render_content(content: ta.Any) -> str:
    if content is None:
        return ''
    if isinstance(content, str):
        return muse_escape(content)

    parts: list[str] = []
    for part in content:
        if not isinstance(part, dict):
            continue
        kind = part.get('type', '')
        if kind in ('text', 'input_text', 'output_text'):
            parts.append(muse_escape(part.get('text', '')))
        elif kind in ('image', 'input_image', 'image_url', 'video', 'input_video', 'video_url'):
            raise ValueError(f'unsupported content part {kind!r}: Muse Glimmer is served text-only')
    return ''.join(parts)


def _call_args_dict(fn: ta.Mapping[str, ta.Any]) -> dict[str, ta.Any]:
    args = fn.get('arguments')
    if isinstance(args, str):
        try:
            args = json.loads(args) if args.strip() else {}
        except json.JSONDecodeError:
            raise ValueError(f'tool call arguments are not JSON: {args[:80]!r}') from None
    if args is None:
        return {}
    if not isinstance(args, dict):
        raise ValueError('tool call arguments must be a mapping')  # noqa: TRY004
    return args


def _render_atem(tc: ta.Mapping[str, ta.Any]) -> str:
    fn = tc.get('function', tc)
    name = str(fn.get('name', ''))
    args = _call_args_dict(fn)
    out = [f'<atem:function_calls>\n<atem:invoke name="{muse_escape_attr(name)}">\n']
    for k, v in args.items():
        if isinstance(v, bool):
            val = 'true' if v else 'false'
        elif v is None:
            val = 'null'
        elif isinstance(v, (dict, list, tuple)):
            val = muse_escape(_tojson(v))
        else:
            val = muse_escape(v)
        out.append(f'<atem:parameter name="{muse_escape_attr(k)}">{val}</atem:parameter>\n')
    out.append('</atem:invoke>\n</atem:function_calls>')
    return ''.join(out)


def _fn_line(name: str, fn: ta.Mapping[str, ta.Any], deferred: bool, deferred_mode: str) -> str:
    desc = str(fn.get('description') or '')
    params = fn.get('parameters') or {}
    if deferred:
        prefix = '' if deferred_mode == 'tool_name_only' else (desc + ' ')
        d_text = prefix + '[deferred: use tool_search to load full schema]'
        return (
            f'\n{{"name": {muse_escape(_tojson(name))}, '
            f'"description": {muse_escape(_tojson(d_text))}, "defer_loading": true}}'
        )

    if isinstance(params, ta.Mapping) and len(params) == 0:
        p_json = '{"type": "object", "properties": {}, "additionalProperties": false}'
    elif isinstance(params, ta.Mapping) and 'additionalProperties' not in params:
        p_json = _tojson(params)[:-1] + ', "additionalProperties": false}'
    else:
        p_json = _tojson(params)
    return (
        f'\n{{"name": {muse_escape(_tojson(name))}, '
        f'"description": {muse_escape(_tojson(desc))}, '
        f'"parameters": {muse_escape(p_json)}}}'
    )


def _render_tool_defs(tools: ta.Sequence[dict], *, deferred_mode: str = 'tool_name_and_description') -> str:
    meta_parts: list[str] = []
    fn_parts: list[str] = []
    loose = False

    for tool in tools:
        if tool.get('type') == 'namespace':
            ns_deferred = bool(tool.get('defer_loading'))
            ns_desc = str(tool.get('description') or '')
            members = tool.get('tools') or []
            has_t = False
            has_f = False
            for m in members:
                mfn = m.get('function', m)
                d = mfn.get('defer_loading')
                has_t = has_t or (d is not False)
                has_f = has_f or (d is False)
            if ns_deferred:
                if deferred_mode == 'tool_name_only':
                    ns_desc = '[deferred: use tool_search to load descriptions and schemas]'
                else:
                    ns_desc = (ns_desc + ' ' if ns_desc else '') + '[deferred: use tool_search to discover functions]'
            suffix = ', "has_deferred_functions": true}' if ns_deferred else '}'
            meta_parts.append(
                f'\n{{"name": {muse_escape(_tojson(tool["name"]))}, '
                f'"description": {muse_escape(_tojson(ns_desc))}{suffix}',
            )
            for m in members:
                mfn = m.get('function', m)
                eager = has_t and has_f and mfn.get('defer_loading') is False
                if not ns_deferred or eager or deferred_mode == 'tool_name_only':
                    is_def = (not eager) if ns_deferred else bool(mfn.get('defer_loading'))
                    fn_parts.append(_fn_line(f'{tool["name"]}.{mfn["name"]}', mfn, is_def, deferred_mode))
        else:
            fn = tool.get('function', tool)
            if not loose:
                meta_parts.append('\n{"name": "", "description": ""}')
                loose = True
            fn_parts.append(_fn_line(str(fn['name']), fn, bool(fn.get('defer_loading')), deferred_mode))

    return (
        'In this environment you have access to a set of tools you can use to answer the user\'s question.\n\n'
        'You can invoke a function by writing a "<atem:function_calls>" block like the following:\n'
        '<atem:function_calls>\n'
        '<atem:invoke name="$FUNCTION_NAME">\n'
        '<atem:parameter name="$PARAMETER_NAME">$PARAMETER_VALUE</atem:parameter>\n'
        '...\n'
        '</atem:invoke>\n'
        '</atem:function_calls>\n\n'
        'String and scalar parameters should be specified as is, while lists and objects should use JSON format. '
        'Note that spaces for string values are not stripped. The output is not expected to be valid XML and is '
        'parsed with regular expressions.\n'
        'Here are the functions available in JSONSchema format:\n'
        f'// Tool metadata{"".join(meta_parts)}\n'
        f'// Function schemas{"".join(fn_parts)}\n\n'
        'Here are examples of how to call functions in the tool set. To make parallel tool calls, emit each call as '
        'its own message (one tool call per message) in consecutive messages, as shown below:\n'
        '(If the tool namespace is not specified, invoke the function directly as `example_function_name_1` rather '
        'than `example_tool_name_1.example_function_name_1`)\n\n'
        'to=example_tool_name_1.example_function_name_1\n\n'
        '<atem:function_calls>\n'
        '<atem:invoke name="example_tool_name_1.example_function_name_1">\n'
        '<atem:parameter name="example_parameter_1">value_1</atem:parameter>\n'
        '</atem:invoke>\n'
        '</atem:function_calls>\n\n'
        'to=example_tool_name_2.example_function_name_2\n\n'
        '<atem:function_calls>\n'
        '<atem:invoke name="example_tool_name_2.example_function_name_2">\n'
        '<atem:parameter name="example_parameter_2">This is the value for the second parameter\n'
        'that can span\n'
        '"multiple" lines\n'
        '</atem:parameter>\n'
        '<atem:parameter name="example_parameter_3">value_3</atem:parameter>\n'
        '</atem:invoke>\n'
        '</atem:function_calls>\n\n'
        'Tool Use Constraints:\n'
        'You can only invoke one tool call in a single message. To invoke multiple tools in parallel, emit them '
        'across separate messages in the same assistant turn, one per message.'
    )


def _render_valid_recipients(tools: ta.Sequence[dict] | None) -> str:
    recipients = ['"self"', '"commentary"']
    lines = [
        'Use the appropriate recipient for each message:\n\n',
        '- "self": private reasoning and tool planning.\n',
        (
            '- "commentary": user-visible intermediate updates while the assistant will continue working, including '
            'messages sent to the user before or between tool calls.\n'
        ),
    ]

    if tools:
        first_fn: str | None = None
        names: list[str] = []
        for tool in tools:
            if tool.get('type') == 'namespace':
                names.append(f'{tool["name"]}.*')
            elif first_fn is None:
                fn = tool.get('function', tool)
                first_fn = str(fn['name'])
                names.append(f'[func_name] (e.g., {first_fn})')
        for name in sorted(set(names)):
            recipients.append(f'"{muse_escape_header(name)}"')
        lines.append('- "tool" or "[tool name]": the name of the tool to call.\n')

    recipients.append('"user"')
    lines.append(
        '- "user": messages that end the assistant turn, such as a completed response or clarification question '
        'that waits for the user\'s reply; do not use for pre-tool updates or partial responses.\n',
    )
    lines.append(f'\n# Valid recipients: {", ".join(recipients)}.')
    return ''.join(lines)


def _resolve_tool_name(message: ta.Mapping[str, ta.Any], all_messages: ta.Sequence[dict]) -> str:
    tname = message.get('name')
    if tname:
        return str(tname)
    tcid = message.get('tool_call_id')
    resolved = str(tcid) if tcid else ''
    for m in all_messages:
        for tc in m.get('tool_calls') or ():
            if tcid is not None and tc.get('id') == tcid:
                fn = tc.get('function', tc)
                resolved = str(fn.get('name', resolved))
    if not resolved:
        raise ValueError('tool message has no name and no matching tool_call_id')
    return resolved


def render_muse_assistant(
        message: ta.Mapping[str, ta.Any],
        *,
        end_token: str = MUSE_EOT,
) -> str:
    """Render one assistant turn (reasoning, commentary/tool calls, or user reply)."""

    out: list[str] = []
    reasoning = message.get('reasoning_content') or message.get('reasoning')
    if reasoning:
        out.append(f'{MUSE_START}assistant to=self{MUSE_MESSAGE}{muse_escape(reasoning)}{MUSE_EOM}')

    body = _render_content(message.get('content'))
    tool_calls = message.get('tool_calls') or []
    if tool_calls:
        if body:
            out.append(f'{MUSE_START}assistant to=commentary{MUSE_MESSAGE}{body}{MUSE_EOM}')
        for idx, tc in enumerate(tool_calls):
            fn = tc.get('function', tc)
            fname = str(fn.get('name', ''))
            term = end_token if idx == len(tool_calls) - 1 else MUSE_EOM
            out.append(f'{MUSE_START}assistant to={muse_escape_header(fname)}{MUSE_MESSAGE}{_render_atem(tc)}{term}')
    elif body or not reasoning:
        recipient = str(message.get('recipient') or 'user')
        if recipient == 'user':
            end_turn = True
        elif recipient in ('self', 'commentary'):
            end_turn = False
        elif message.get('end_turn') is not None:
            end_turn = bool(message['end_turn'])
        else:
            end_turn = False
        term = MUSE_EOT if end_turn else MUSE_EOM
        out.append(f'{MUSE_START}assistant to={muse_escape_header(recipient)}{MUSE_MESSAGE}{body}{term}')

    return ''.join(out)


def render_muse(
        messages: ta.Sequence[dict],
        tools: ta.Sequence[dict] | None = None,
        *,
        reasoning_effort: ta.Any = None,
        add_generation_prompt: bool = True,
        continuation: bool = False,
        cutoff_date: str = MUSE_CUTOFF_DATE,
        current_date: str | None = None,
        response_format: ta.Mapping[str, ta.Any] | None = None,
        deferred_render_mode: str = 'tool_name_and_description',
) -> str:
    """Render an OpenAI-style conversation in Muse Glimmer 1.5's framed chat format."""

    effort = muse_effort_name(reasoning_effort)
    out: list[str] = []
    rest = list(messages)

    if not continuation:
        out.append(MUSE_BOS)
        instructions: str | None = None
        if rest and rest[0].get('role') in ('system', 'developer'):
            instructions = (
                _render_content(rest[0].get('content'))
                .replace('Reasoning effort', 'Reasoning strength')
                .replace('Reasoning Effort', 'Reasoning Strength')
                .replace('reasoning effort', 'reasoning strength')
                .replace('REASONING EFFORT', 'REASONING STRENGTH')
            )
            rest = rest[1:]

        sys_parts = [
            'You are an open source large language model trained by Meta Superintelligence Labs',
            f'Knowledge cutoff: {cutoff_date}.',
        ]
        if current_date:
            sys_parts.append(f'Current date: {current_date}.')
        if instructions:
            sys_parts.append(instructions)
        if tools:
            sys_parts.append(_render_tool_defs(tools, deferred_mode=deferred_render_mode).strip())
        if (
                isinstance(response_format, ta.Mapping) and
                response_format.get('type') == 'json_schema' and
                isinstance(response_format.get('json_schema'), ta.Mapping) and
                isinstance(response_format['json_schema'].get('schema'), ta.Mapping)
        ):
            schema_json = _tojson(response_format['json_schema']['schema'])
            sys_parts.append(
                "In your final response to the user's latest message the output must adhere to the following "
                f'json schema: {muse_escape(schema_json)}',
            )
        if 'reasoning strength:' not in (instructions or '').lower():
            sys_parts.append(f'Reasoning strength: {MUSE_EFFORT_MAP[effort]}.')
        sys_parts.append(_render_valid_recipients(tools).strip())
        out.append(f'{MUSE_START}system{MUSE_MESSAGE}' + '\n\n'.join(sys_parts) + MUSE_EOT)

    for idx, msg in enumerate(rest):
        role = msg.get('role')
        end_token = MUSE_EOM if (idx + 1 < len(rest) and rest[idx + 1].get('role') == role) else MUSE_EOT
        if role in ('system', 'developer'):
            out.append(f'{MUSE_START}{role}{MUSE_MESSAGE}{_render_content(msg.get("content"))}{MUSE_EOT}')
        elif role == 'user':
            prefix = ''
            if msg.get('render_timestamp') and msg.get('timestamp'):
                ts = msg['timestamp']
                if isinstance(ts, str):
                    prefix = f'[{muse_escape_header(ts)}] '
                elif hasattr(ts, 'strftime'):
                    prefix = f'[{ts.strftime("%a %Y-%m-%d %H:%M %Z").strip()}] '
            out.append(f'{MUSE_START}user{MUSE_MESSAGE}{prefix}{_render_content(msg.get("content"))}{MUSE_EOT}')
        elif role == 'tool':
            tname = _resolve_tool_name(msg, messages)
            out.append(
                f'{MUSE_START}tool {muse_escape_header(tname)}{MUSE_MESSAGE}'
                f'<tool_output name="{muse_escape_attr(tname)}">\n'
                f'{_render_content(msg.get("content"))}\n'
                f'</tool_output>{MUSE_EOT}',
            )
        elif role == 'assistant':
            out.append(render_muse_assistant(msg, end_token=end_token))

    if add_generation_prompt:
        out.append(f'{MUSE_START}assistant')

    return ''.join(out)


##
# Answer reader (streaming + batch)


def _tool_param_schemas(tools: ta.Sequence[dict] | None) -> dict[str, dict[str, ta.Any]]:
    """Map tool name -> {param_name: schema} for typed ATEM parameter decoding."""

    out: dict[str, dict[str, ta.Any]] = {}
    if not tools:
        return out
    for tool in tools:
        if tool.get('type') == 'namespace':
            ns = str(tool.get('name', ''))
            for m in tool.get('tools') or ():
                mfn = m.get('function', m)
                _collect_fn_schemas(out, f'{ns}.{mfn["name"]}', mfn)
        else:
            fn = tool.get('function', tool)
            if 'name' in fn:
                _collect_fn_schemas(out, str(fn['name']), fn)
    return out


def _collect_fn_schemas(dst: dict[str, dict[str, ta.Any]], name: str, fn: ta.Mapping[str, ta.Any]) -> None:
    params = fn.get('parameters') or {}
    props = params.get('properties') if isinstance(params, ta.Mapping) else None
    if not isinstance(props, ta.Mapping):
        return
    dst[name] = {
        str(k): dict(v)
        for k, v in props.items()
        if isinstance(v, ta.Mapping)
    }


def _decode_atem_param(raw: str, schema: ta.Any) -> ta.Any:
    if isinstance(schema, ta.Mapping):
        if schema_only_text(schema):
            return raw
        if not schema_takes_text(schema):
            try:
                return json.loads(raw.strip())
            except json.JSONDecodeError:
                return raw
    stripped = raw.strip()
    if stripped in ('true', 'false', 'null') or (stripped[:1] in ('{', '[') and stripped[-1:] in ('}', ']')):
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            return raw
    return raw


def _parse_atem_invokes(
        body: str,
        fallback_name: str,
        param_schemas: ta.Mapping[str, dict[str, ta.Any]],
) -> list[tuple[str, dict[str, ta.Any]]]:
    calls: list[tuple[str, dict[str, ta.Any]]] = []
    for m in _INVOKE_RE.finditer(body):
        name = html.unescape(m.group(1)).strip() or fallback_name
        inner = m.group(2)
        schemas = param_schemas.get(name, {})
        args: dict[str, ta.Any] = {}
        for pm in _PARAM_RE.finditer(inner):
            pname = html.unescape(pm.group(1))
            pval = _decode_atem_param(pm.group(2), schemas.get(pname))
            args[pname] = pval
        calls.append((name, args))
    return calls


class MuseReader(ChatReader):
    """
    Incremental reader for a Muse Glimmer 1.5 assistant turn. Generation begins right after `<|start|>assistant`, so
    the reader opens in `'header'` state waiting for `to=<recipient><|message|>`, routes `self` to reasoning,
    `user`/`commentary` to content, and tool recipients to ATEM tool calls.
    """

    def __init__(self, tools: ta.Sequence[dict] | None = None) -> None:
        super().__init__()

        self._param_schemas = _tool_param_schemas(tools)
        self._state: str = 'header'  # 'header' | 'reasoning' | 'content' | 'call' | 'between'
        self._header_buf: list[str] = []
        self._body_buf: str = ''
        self._at_ws: bool = True
        self._call_name: str = ''
        self._call_buf: list[str] = []

        self._reasoning_parts: list[str] = []
        self._content_parts: list[str] = []
        self._tool_calls: list[dict[str, ta.Any]] = []
        self._fresh_reasoning = False
        self._fresh_content = False

    def _emit_text(self, kind: str, text: str) -> list[ChatEvent]:
        if not text:
            return []
        self._at_ws = text[-1].isspace()
        if kind == 'reasoning':
            if self._fresh_reasoning and self._reasoning_parts:
                text = '\n\n' + text
            self._fresh_reasoning = False
            self._reasoning_parts.append(text)
        else:
            if self._fresh_content and self._content_parts:
                text = '\n\n' + text
            self._fresh_content = False
            self._content_parts.append(text)
        return [(kind, text)]

    def _flush_body(self, *, final: bool) -> list[ChatEvent]:
        if not self._body_buf or self._state not in ('reasoning', 'content'):
            return []
        if final:
            text = self._body_buf
            self._body_buf = ''
            return self._emit_text(self._state, text)
        # Hold back trailing whitespace or a partial `to=...` sequence in case the model switches channels
        # without `<|eom|>`.
        if self._at_ws and _HEAD_TO_RE.match(self._body_buf) is not None:
            return []
        m = _TAIL_WS_TO_RE.search(self._body_buf)
        cut = m.start() if m is not None else len(self._body_buf)
        if cut <= 0:
            return []
        emit = self._body_buf[:cut]
        self._body_buf = self._body_buf[cut:]
        return self._emit_text(self._state, emit)

    def _flush_call(self) -> list[ChatEvent]:
        body = ''.join(self._call_buf)
        self._call_buf.clear()
        calls = _parse_atem_invokes(body, self._call_name, self._param_schemas)
        out: list[ChatEvent] = []
        for name, args in calls:
            idx = len(self._tool_calls)
            call_id = f'call_{idx}'
            args_json = json.dumps(args, ensure_ascii=False)
            self._tool_calls.append({
                'id': call_id,
                'type': 'function',
                'function': {'name': name, 'arguments': args_json},
            })
            out.append(('tool_call', {
                'index': idx,
                'id': call_id,
                'type': 'function',
                'function': {'name': name, 'arguments': ''},
            }))
            out.append(('tool_call', {
                'index': idx,
                'function': {'arguments': args_json},
            }))
        self._call_name = ''
        return out

    def _enter_channel(self, recipient: str) -> None:
        self._at_ws = True
        if recipient == 'self':
            self._state = 'reasoning'
            self._fresh_reasoning = True
        elif recipient in _NON_TOOL_RECIPIENTS:
            self._state = 'content'
            self._fresh_content = True
        else:
            self._state = 'call'
            self._call_name = recipient
            self._call_buf.clear()

    def feed(self, text: str) -> list[ChatEvent]:
        if not text:
            return []
        if self._state == 'header':
            self._header_buf.append(text)
            return []
        if self._state == 'between':
            if not text.strip():
                return []
            self._header_buf.append(text)
            self._state = 'header'
            return []
        if self._state == 'call':
            self._call_buf.append(text)
            return []
        self._body_buf += text
        return self._flush_body(final=False)

    def mark(self, marker: str) -> list[ChatEvent]:
        out: list[ChatEvent] = []
        if marker in (MUSE_EOM, MUSE_EOT, MUSE_EOS):
            if self._state == 'call':
                out.extend(self._flush_call())
            elif self._state in ('reasoning', 'content'):
                out.extend(self._flush_body(final=True))
            self._header_buf.clear()
            self._state = 'between'
            return out

        if marker == MUSE_START:
            if self._state == 'call':
                out.extend(self._flush_call())
            elif self._state in ('reasoning', 'content'):
                out.extend(self._flush_body(final=True))
            self._header_buf.clear()
            self._state = 'header'
            return out

        if marker == MUSE_MESSAGE:
            if self._state == 'header':
                hdr = ''.join(self._header_buf).strip()
                self._header_buf.clear()
                m = _RECIPIENT_RE.search(hdr)
                recipient = m.group(1) if m is not None else ''
                self._enter_channel(recipient)
                return out
            if self._state in ('reasoning', 'content'):
                # Unterminated channel followed directly by `to=<recipient><|message|>`.
                pat = _INLINE_TO_RE if self._at_ws else _INLINE_WS_TO_RE
                m = pat.search(self._body_buf)
                if m is not None:
                    before = self._body_buf[:m.start()]
                    recipient = m.group(1)
                    self._body_buf = ''
                    out.extend(self._emit_text(self._state, before))
                    self._enter_channel(recipient)
                    return out
                out.extend(self._flush_body(final=True))
                self._enter_channel('')
                return out
            if self._state == 'between':
                self._enter_channel('')
                return out

        return self.feed(marker)

    def finish(self) -> list[ChatEvent]:
        out: list[ChatEvent] = []
        if self._state == 'call':
            out.extend(self._flush_call())
        elif self._state in ('reasoning', 'content'):
            out.extend(self._flush_body(final=True))
        elif self._state == 'header' and self._header_buf:
            leftover = ''.join(self._header_buf)
            self._header_buf.clear()
            if leftover.strip():
                out.extend(self._emit_text('content', leftover))
        self._state = 'between'
        return out

    def parsed(self, text: str) -> Parsed:
        reasoning = ''.join(self._reasoning_parts) or None
        content = ''.join(self._content_parts)
        return Parsed(
            content=content,
            reasoning=reasoning,
            tool_calls=list(self._tool_calls),
        )


def parse_muse(text: str, tools: ta.Sequence[dict] | None = None) -> Parsed:
    reader = MuseReader(tools)
    at = 0
    for m in _MARKER_RE.finditer(text):
        reader.feed(text[at:m.start()])
        reader.mark(m.group(0))
        at = m.end()
    reader.feed(text[at:])
    reader.finish()
    return reader.parsed(text)


##


def speaks_muse(tok: Tokenizer) -> bool:
    return all(t in tok.special for t in MUSE_REQUIRED_TOKENS)


class MuseChatProtocol(ChatProtocol):
    def __init__(self, tok: Tokenizer, *, reasoning_effort: ta.Any = None) -> None:
        super().__init__()

        missing = [t for t in MUSE_REQUIRED_TOKENS if t not in tok.special]
        if missing:
            raise ValueError(f'the tokenizer has no {", ".join(missing)}')

        muse_effort_name(reasoning_effort)

        self._tok = tok
        self._reasoning_effort = reasoning_effort
        self._eot = tok.special[MUSE_EOT]
        self._eos = frozenset(
            i
            for i in (
                self._eot,
                tok.special.get(MUSE_EOS),
                tok.eos_id,
            )
            if i is not None
        )
        sp = tok.special
        self._frames = MuseFrameTokens(
            start=sp[MUSE_START],
            message=sp[MUSE_MESSAGE],
            eom=sp[MUSE_EOM],
            eot=self._eot,
            ends=self._eos,
        )

    @property
    def name(self) -> str:
        return 'muse'

    @property
    def eos_ids(self) -> ta.AbstractSet[int]:
        return self._eos

    def reasoning_effort(self, value: ta.Any) -> tuple[ta.Any, bool | None]:
        if value is None:
            return None, None
        muse_effort_name(value)
        return value, None

    def _effort(self, enable_thinking: bool, reasoning_effort: ta.Any) -> str:
        if reasoning_effort is not None:
            return muse_effort_name(reasoning_effort)
        if not enable_thinking:
            return 'low'
        return muse_effort_name(self._reasoning_effort)

    def render(
            self,
            messages: ta.Sequence[dict],
            tools: ta.Sequence[dict] | None = None,
            *,
            enable_thinking: bool = True,
            reasoning_effort: ta.Any = None,
            continuation: bool = False,
    ) -> str:
        return render_muse(
            messages,
            tools,
            reasoning_effort=self._effort(enable_thinking, reasoning_effort),
            add_generation_prompt=True,
            continuation=continuation,
        )

    def encode(self, text: str) -> list[int]:
        return self._tok.encode(text, add_bos=False, parse_special=True)

    def generation_prompt(self, rendered: str) -> str:
        tag = f'{MUSE_START}assistant'
        return tag if rendered.endswith(tag) else ''

    def answer_prefix(self, *, enable_thinking: bool = True) -> str:
        return ''

    def reader(self, tools: ta.Sequence[dict] | None = None, *, enable_thinking: bool = True) -> ChatReader:
        return MuseReader(tools)

    def parse(self, text: str, tools: ta.Sequence[dict] | None = None, *, enable_thinking: bool = True) -> Parsed:
        return parse_muse(text, tools)

    def constraint(
            self,
            tools: ta.Sequence[dict] | None,
            tool_choice: ta.Any,
            response_format: ta.Any,
            *,
            enable_thinking: bool = True,
    ) -> ta.Any:
        """
        ATEM grammar constraint for Muse Glimmer 1.5:
        - With `tools` (unless `tool_choice='none'` alongside JSON `response_format`): constrains every tool call's
          header and ATEM body to declared tools and JSON schemas, enforcing `tool_choice` (`'auto'`, `'none'`,
          `'required'`, or a named function).
        - With `response_format` (`json_object` / `json_schema`): holds the `'user'` message to one JSON value
          matching the schema.
        - Otherwise: holds headers to valid non-tool recipients (`'self'`, `'commentary'`, `'user'`), omitting
          `'self'` whenever `enable_thinking=False`.
        """

        schema = response_format_schema(response_format)
        if tools and tool_choice != 'none':
            return MuseToolConstraint(
                self._tok,
                self._frames,
                tools,
                tool_choice or 'auto',
                thinking=enable_thinking,
            )
        if schema is not None:
            return MuseJsonConstraint(self._tok, self._frames, schema, thinking=enable_thinking)
        if tools:
            return MuseToolConstraint(
                self._tok,
                self._frames,
                tools,
                'none',
                thinking=enable_thinking,
            )
        return MusePlainConstraint(self._tok, self._frames, thinking=enable_thinking)

    def check(self, tools: ta.Sequence[dict] | None, tool_choice: ta.Any, response_format: ta.Any) -> None:
        only = tool_choice_function(tool_choice)
        if tool_choice not in (None, 'auto', 'none', 'required') and only is None:
            raise ValueError(f'unsupported tool_choice: {tool_choice!r}')
        if only is not None:
            declared = {str(t.get('function', t).get('name')) for t in muse_flat_tools(tools or ())}
            if only not in declared:
                raise ValueError(f'tool_choice {only!r} is not declared in tools')
        if response_format is not None:
            if not isinstance(response_format, ta.Mapping):
                raise ValueError(f'unsupported response_format: {response_format!r}')  # noqa: TRY004
            rtype = response_format.get('type')
            if rtype not in (None, 'text', 'json_object', 'json_schema'):
                raise ValueError(f'unsupported response_format type: {rtype!r}')

    def answer_segment(self, msg: dict) -> str:
        return render_muse_assistant(msg)

    def close_answer(self, out_ids: ta.Sequence[int]) -> list[int]:
        ids = list(out_ids)
        if not ids or ids[-1] != self._eot:
            ids.append(self._eot)
        return ids

    def describe(self) -> dict[str, ta.Any]:
        return {
            'chat_format': self.name,
            'open_think': False,
            'reasoning_effort': self._reasoning_effort or MUSE_DEFAULT_EFFORT,
        }


def _make_muse_protocol(tok: Tokenizer, options: ChatOptions) -> ChatProtocol:
    return MuseChatProtocol(tok, reasoning_effort=options.reasoning_effort)


MUSE_CHAT_FAMILY = ChatProtocolFamily(
    name='muse',
    speaks=speaks_muse,
    make=_make_muse_protocol,
    format_names=('muse',),
    priority=10,
)
