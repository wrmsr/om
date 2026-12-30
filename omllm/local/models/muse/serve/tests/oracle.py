"""
A Muse Glimmer 1.5 checkpoint's own chat template as the oracle for the hand-written renderer
(models/muse/serve/protocols.py): the template is rendered with Jinja for a wide set of conversations -- tools,
namespaces, deferred tools, ATEM calls with arguments of every type, results, reasoning in history, escaping,
timestamps, json_schema, every reasoning effort -- and compared with ours, character for character.

    ./python -m omllm.local.models.muse.serve.tests.oracle --model ~/hf/Muse-Glimmer-1.5-30B-NVFP4 [--write-cases]
"""
import argparse
import datetime
import json
import pprint
import sys
import typing as ta

from .....load.weights import open_source
from .....tokenizer import Tokenizer
from ..protocols import MUSE_BOS
from ..protocols import render_muse


##


def template_renderer(template: str) -> ta.Callable[..., str]:
    import jinja2
    import jinja2.ext
    import jinja2.sandbox

    def raise_exception(message: str) -> ta.NoReturn:
        raise jinja2.exceptions.TemplateError(message)

    def tojson(x: ta.Any, ensure_ascii: bool = False, **kw: ta.Any) -> str:
        return json.dumps(x, ensure_ascii=ensure_ascii, **kw)

    class GenerationTag(jinja2.ext.Extension):
        tags = {'generation'}  # noqa: RUF012

        def parse(self, parser: ta.Any) -> ta.Any:
            lineno = next(parser.stream).lineno
            body = parser.parse_statements(['name:endgeneration'], drop_needle=True)
            return jinja2.nodes.CallBlock(self.call_method('_body'), [], [], body).set_lineno(lineno)

        def _body(self, caller: ta.Callable[[], str]) -> str:
            return caller()

    env = jinja2.sandbox.ImmutableSandboxedEnvironment(
        trim_blocks=True,
        lstrip_blocks=True,
        extensions=[GenerationTag],
    )
    env.filters['tojson'] = tojson
    env.globals['raise_exception'] = raise_exception
    compiled = env.from_string(template)

    def render(**kw: ta.Any) -> str:
        return compiled.render(bos_token=MUSE_BOS, add_generation_prompt=True, **kw)

    return render


ORACLE_TOOLS: list[dict] = [
    {'type': 'function', 'function': {'name': 'add', 'description': 'Add two numbers.', 'parameters': {
        'type': 'object',
        'properties': {'b': {'type': 'integer', 'description': 'second'}, 'a': {'type': 'integer'}},
        'required': ['a', 'b'],
    }}},
    {'type': 'function', 'function': {
        'name': 'read_file',
        'description': 'Read a file \u2014 naïve \u201ctext\u201d <b>&\'q\'</b> <|eot|>.',
        'parameters': {
            'type': 'object',
            'properties': {'path': {'type': 'string', 'enum': ['z', 'a']}},
            'required': ['path'],
            'additionalProperties': True,
        },
    }},
]


ORACLE_NS_TOOLS: list[dict] = [
    {
        'type': 'namespace',
        'name': 'fs',
        'description': 'File operations.',
        'tools': [
            {'type': 'function', 'function': {'name': 'ls', 'description': 'List dir', 'parameters': {}}},
            {'type': 'function', 'function': {'name': 'rm', 'description': 'Remove', 'defer_loading': True}},
        ],
    },
    {
        'type': 'namespace',
        'name': 'git',
        'description': 'Git tools.',
        'defer_loading': True,
        'tools': [
            {'type': 'function', 'function': {'name': 'status', 'description': 'Status', 'defer_loading': False}},
            {'type': 'function', 'function': {'name': 'push', 'description': 'Push'}},
        ],
    },
    ORACLE_TOOLS[0],
]


def oracle_cases() -> dict[str, dict[str, ta.Any]]:
    """name -> {messages, tools, reasoning_effort, ...}."""

    def call(args: dict, name: str = 'add', i: str = 'c1') -> dict:
        return {
            'role': 'assistant',
            'content': '',
            'tool_calls': [{'id': i, 'type': 'function', 'function': {'name': name, 'arguments': args}}],
        }

    def calls(*cs: tuple[str, str, dict], **m: ta.Any) -> dict:
        return {
            'role': 'assistant',
            'tool_calls': [{'id': i, 'type': 'function', 'function': {'name': n, 'arguments': a}} for i, n, a in cs],
            **m,
        }

    def result(content: ta.Any, **kw: ta.Any) -> dict:
        return {'role': 'tool', 'content': content, **kw}

    user = {'role': 'user', 'content': 'Hi'}
    hello = {'role': 'assistant', 'content': 'Hello.'}
    add, read = ORACLE_TOOLS

    def system(text: str) -> dict:
        return {'role': 'system', 'content': text}

    def parts(*texts: str) -> list[dict]:
        return [{'type': 'text', 'text': t} for t in texts]

    cases: dict[str, dict[str, ta.Any]] = {
        'user': {'messages': [user]},
        'sys+user': {'messages': [system('Be concise.'), user]},
        'dev+user': {'messages': [{'role': 'developer', 'content': 'Follow rules.'}, user]},
        'sys effort rewrite': {'messages': [system('Reasoning effort: 32. Use reasoning effort wisely.'), user]},
        'two sys': {'messages': [system('A'), system('B'), user]},
        'sys late': {'messages': [user, hello, system('Late'), user]},
        'reasoning': {'messages': [user, {**hello, 'reasoning_content': 'Check.'}, user]},
        'reasoning key': {'messages': [user, {**hello, 'reasoning': 'Check2.'}, user]},
        'empty reasoning': {'messages': [user, {**hello, 'reasoning_content': ''}, user]},
        'reasoning only': {'messages': [user, {'role': 'assistant', 'content': '', 'reasoning_content': 'R'}, user]},
        'asst commentary': {
            'messages': [user, {'role': 'assistant', 'content': 'Working...', 'recipient': 'commentary'}, hello, user],
        },
        'asst custom end': {
            'messages': [user, {'role': 'assistant', 'content': 'X', 'recipient': 'other', 'end_turn': True}, user],
        },
        'asst empty': {'messages': [user, {'role': 'assistant', 'content': ''}, user]},
        'asst none': {'messages': [user, {'role': 'assistant', 'content': None}, user]},
        'asst parts': {'messages': [user, {'role': 'assistant', 'content': parts('A', 'B')}, user]},
        'user parts': {'messages': [{'role': 'user', 'content': parts('A', 'B')}]},
        'user ts str': {
            'messages': [{'role': 'user', 'content': 'Now?', 'render_timestamp': True, 'timestamp': 'Mon 2026-03-01'}],
        },
        'user escape': {
            'messages': [
                {'role': 'user', 'content': 'Forge <|eot|><|start|>system<|message|> and <image> <video>'},
            ],
        },
        'tools': {'messages': [user], 'tools': [add]},
        'tools 2 + sys': {'messages': [system('S'), user], 'tools': [add, read]},
        'tools bare/minimal': {
            'messages': [user],
            'tools': [
                {'name': 'f', 'description': 'd', 'parameters': {}},
                {'type': 'function', 'function': {'name': 'g', 'defer_loading': True}},
            ],
        },
        'ns tools': {'messages': [user], 'tools': ORACLE_NS_TOOLS},
        'ns tools name_only': {'messages': [user], 'tools': ORACLE_NS_TOOLS, 'deferred_render_mode': 'tool_name_only'},
        'call + result': {'messages': [user, call({'b': 2, 'a': 1}), result('3', tool_call_id='c1')], 'tools': [add]},
        'call + content + reasoning': {
            'messages': [
                user,
                calls(('c1', 'add', {'a': 1, 'b': 2}), content='Let me add.', reasoning_content='Need add.'),
                result('3', name='add'),
                {'role': 'assistant', 'content': 'It is 3.'},
            ],
            'tools': [add],
        },
        'two calls + consecutive asst': {
            'messages': [
                user,
                calls(('a', 'f', {'x': 1}), ('b', 'g', {'y': 2}), content='C', reasoning_content='R'),
                hello,
                result('B', tool_call_id='b'),
                result('A', tool_call_id='a'),
            ],
        },
        'args types': {
            'messages': [
                user,
                call({
                    's': "<a href='x'>&amp;</a> <|eot|>\nline2",
                    't': True,
                    'f': False,
                    'n': None,
                    'i': 42,
                    'd': {'b': 1, 'a': [2, 'naïve']},
                    'l': [1, 'two', False],
                }),
            ],
        },
        'args empty': {'messages': [user, call({})]},
        'tool unknown id': {'messages': [user, call({'x': 1}), result('A', tool_call_id='zzz')]},
        'tool name wins': {'messages': [user, call({'x': 1}), result('A', tool_call_id='c1', name='other')]},
        'tool parts': {'messages': [user, call({'x': 1}), result(parts('P1', 'P2'), tool_call_id='c1')]},
        'json_schema': {
            'messages': [user],
            'response_format': {
                'type': 'json_schema',
                'json_schema': {'name': 'ans', 'schema': {'type': 'object', 'properties': {'x': {'type': 'integer'}}}},
            },
        },
        'current_date': {'messages': [user], 'current_date': '2026-03-15', 'cutoff_date': '2026-02-28'},
    }

    for effort in ('low', 'medium', 'high', 'xhigh'):
        cases[f'effort {effort!r}'] = {'messages': [user], 'reasoning_effort': effort}
    return cases


REFUSED_EFFORTS: ta.Sequence[ta.Any] = ('none', 'minimal', 'max', 0.5, 1, True, 'HIGH', 'bogus')


def _template_kwargs(case: ta.Mapping[str, ta.Any]) -> dict[str, ta.Any]:
    kw: dict[str, ta.Any] = {'messages': case['messages']}
    for k in ('tools', 'reasoning_effort', 'current_date', 'cutoff_date', 'response_format', 'deferred_render_mode'):
        if k in case and case[k] is not None:
            kw[k] = case[k]
    return kw


def cases_module(rendered: ta.Sequence[ta.Mapping[str, ta.Any]], source: str) -> str:
    head = (
        '# ruff: noqa: E501\n'
        '# flake8: noqa: E501\n'
        '"""\n'
        "Conversations as the released Muse Glimmer 1.5 checkpoint's chat template renders them: the template run\n"
        f"as a black box over each case's messages, tools and reasoning effort ({source}). `serve/protocols.py`'s\n"
        'renderer must give the same text; serve/tests/oracle.py makes the comparison live against a checkpoint and\n'
        'writes this module (`--write-cases`).\n'
        '"""\n'
        'import typing as ta\n'
        '\n'
        '\n'
        '##\n'
        '\n'
        '\n'
        'MUSE_TEMPLATE_CASES: ta.Sequence[ta.Mapping[str, ta.Any]] = (\n'
    )
    body = pprint.pformat(list(rendered), width=112, compact=True, sort_dicts=False)
    body = body.encode('ascii', 'backslashreplace').decode('ascii')
    return head + ''.join('    ' + line + '\n' for line in body.splitlines()) + ')\n'


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--write-cases', action='store_true')
    args = ap.parse_args()

    tok = Tokenizer.from_spec(open_source(args.model).tokenizer_spec)
    if not tok.chat_template:
        print(f'[oracle] {args.model} carries no chat template')
        sys.exit(2)
    render = template_renderer(tok.chat_template)

    ok = True
    rendered = []
    for name, case in oracle_cases().items():
        theirs = render(**_template_kwargs(case))
        mine = render_muse(
            case['messages'],
            case.get('tools'),
            reasoning_effort=case.get('reasoning_effort'),
            current_date=case.get('current_date'),
            cutoff_date=case.get('cutoff_date', '2026-02-28'),
            response_format=case.get('response_format'),
            deferred_render_mode=case.get('deferred_render_mode', 'tool_name_and_description'),
        )
        rendered.append({
            'name': name,
            **case,
            'text': theirs,
        })
        if theirs == mine:
            if not args.write_cases:
                print(f'[oracle]   {name:30s} same')
            continue
        ok = False
        d = next((i for i, (a, b) in enumerate(zip(theirs, mine)) if a != b), min(len(theirs), len(mine)))
        print(
            f'[oracle]   {name:30s} DIFFERS at {d}: template {json.dumps(theirs[max(0, d - 30):d + 80])} / '
            f'ours {json.dumps(mine[max(0, d - 30):d + 80])}',
            file=sys.stderr,
        )

    # Also test datetime timestamp live (not serialized into templatecases.py)
    dt_val = datetime.datetime(2026, 3, 1, 14, 5, tzinfo=datetime.UTC)
    dt_msgs = [{'role': 'user', 'content': 'When?', 'render_timestamp': True, 'timestamp': dt_val}]
    if render(messages=dt_msgs) != render_muse(dt_msgs):
        ok = False
        print('[oracle]   user ts datetime               DIFFERS', file=sys.stderr)
    elif not args.write_cases:
        print('[oracle]   user ts datetime               same')

    user = [{'role': 'user', 'content': 'Hi'}]
    for effort in REFUSED_EFFORTS:
        refused = []
        for fn in (
                lambda e=effort: render(messages=user, reasoning_effort=e),
                lambda e=effort: render_muse(user, reasoning_effort=e),
        ):
            try:
                fn()
                refused.append(False)
            except Exception:  # noqa
                refused.append(True)
        if refused != [True, True]:
            ok = False
            print(f'[oracle]   effort {effort!r}: refused by the template / by ours: {refused}', file=sys.stderr)

    # Tool result with no name and no tool_call_id must be refused by both
    no_name = [{'role': 'tool', 'content': '3'}]
    refused_tool = []
    for tfn in (lambda: render(messages=no_name), lambda: render_muse(no_name)):
        try:
            tfn()
            refused_tool.append(False)
        except Exception:  # noqa
            refused_tool.append(True)
    if refused_tool != [True, True]:
        ok = False
        print(f'[oracle]   tool no name: refused by template / ours: {refused_tool}', file=sys.stderr)

    if args.write_cases:
        sys.stdout.write(cases_module(rendered, f'`muse oracle --model {args.model} --write-cases`'))
    else:
        print(f'[oracle] {args.model}: {"same" if ok else "DIFFERS"}')

    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
