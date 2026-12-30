"""
Constrained decoding for Muse Glimmer 1.5's framed recipient-routed ATEM protocol
(`models/muse/constrain/atem.py` + `Acceptor(..., syntax='atem')`):
- Byte-level ATEM acceptor tests (typed params, enums, unions, zero-param, additionalProperties, XML attr escaping)
- Controller state-machine tests (`auto`, `required`, `none`, named function, namespaced tools, `json_schema`,
  `json_object`, `enable_thinking=False`, layout whitespace rationing, `clone()` lookahead isolation)
- Random fuzz walks asserting 100% of admitted token streams read cleanly via `MuseReader` with schema-valid calls
  and JSON values
- End-to-end `Engine` tests (plain, prompt-lookup, and DFlash-2 speculative decoding, batch & streaming)
"""
import json
import random
import tempfile
import typing as ta

import pytest

from .....api import ManualGenerationRunner
from .....arch.loading import load_qwen35
from .....constrain.grammar import Acceptor
from .....constrain.grammar import TokenMasks
from .....constrain.grammar import Vocab
from .....load.weights import open_source
from .....serve.registry import chat_protocol_for
from .....serve.serving import Engine
from .....serve.serving import Request
from .....serve.serving import SamplingDefaults
from .....spec.dflash.tests.test_dflash import dflash_test_config
from .....spec.dflash.tests.test_dflash import write_dflash_checkpoint
from .....tokenizer import Tokenizer
from ...arch.tests.checkpoints import write_muse_checkpoint
from ...serve.protocols import MUSE_EOM
from ...serve.protocols import MUSE_EOT
from ...serve.protocols import MUSE_MESSAGE
from ...serve.protocols import MUSE_START
from ...serve.protocols import MuseChatProtocol
from ..atem import MuseJsonConstraint
from ..atem import MusePlainConstraint
from ..atem import MuseToolConstraint
from ..atem import muse_flat_tools


##


TOOLS: list[dict[str, ta.Any]] = [
    {'type': 'function', 'function': {'name': 'get_weather', 'parameters': {
        'type': 'object',
        'properties': {
            'city': {'type': 'string', 'enum': ['Oslo', 'Rome']},
            'days': {'type': 'integer'},
            'detailed': {'type': 'boolean'},
        },
        'required': ['city'],
        'additionalProperties': False,
    }}},
    {'type': 'function', 'function': {'name': 'get', 'parameters': {
        'type': 'object',
        'properties': {
            'x': {'type': 'number'},
            'flags': {'type': 'array', 'items': {'type': 'boolean'}},
            'opt': {'type': ['integer', 'null']},
        },
        'required': ['x'],
        'additionalProperties': False,
    }}},
    {'type': 'namespace', 'name': 'fs', 'description': 'File ops', 'tools': [
        {'type': 'function', 'function': {'name': 'stat', 'parameters': {
            'type': 'object',
            'properties': {'kind': {'type': 'string', 'enum': ['file', 'dir']}},
            'required': ['kind'],
            'additionalProperties': False,
        }}},
    ]},
]

NAMED = {'type': 'function', 'function': {'name': 'get'}}
NAMED_NS = {'type': 'function', 'function': {'name': 'fs.stat'}}

SCHEMA = {
    'type': 'object',
    'properties': {'a': {'type': 'integer'}, 'b': {'type': 'array', 'items': {'type': 'boolean'}}},
    'required': ['a'],
    'additionalProperties': False,
}


def _check_args(name: str, args: ta.Any) -> None:
    if name == 'get_weather':
        assert args['city'] in ('Oslo', 'Rome') and set(args) <= {'city', 'days', 'detailed'}
        assert isinstance(args.get('days', 0), int) and not isinstance(args.get('days', 0), bool)
        if 'detailed' in args:
            assert isinstance(args['detailed'], bool)
    elif name == 'get':
        assert isinstance(args['x'], (int, float)) and not isinstance(args['x'], bool)
        assert all(isinstance(f, bool) for f in args.get('flags', []))
        if 'opt' in args:
            v = args['opt']
            assert v is None or (isinstance(v, int) and not isinstance(v, bool))
        assert set(args) <= {'x', 'flags', 'opt'}
    elif name == 'fs.stat':
        assert args == {'kind': 'file'} or args == {'kind': 'dir'}
    else:
        raise AssertionError(name)


def _check_value(v: ta.Any) -> None:
    assert isinstance(v['a'], int) and not isinstance(v['a'], bool) and set(v) <= {'a', 'b'}
    assert all(isinstance(x, bool) for x in v.get('b', []))


def _protocol(tmp: str) -> tuple[Tokenizer, MuseChatProtocol]:
    write_muse_checkpoint(tmp)
    tok = Tokenizer.from_spec(open_source(tmp).tokenizer_spec)
    protocol = chat_protocol_for(tok)
    assert isinstance(protocol, MuseChatProtocol)
    return tok, protocol


def _read_tokens(protocol: MuseChatProtocol, tok: Tokenizer, ids: ta.Sequence[int], tools: ta.Sequence[dict] | None):
    """Feed token ids through MuseReader exactly as Engine does (special ids via mark, text ids via feed)."""

    reader = protocol.reader(tools)
    for tid in ids:
        if tid in protocol.eos_ids:
            reader.mark(tok.tokens[tid])
            break
        if tid in tok.special_ids:
            reader.mark(tok.tokens[tid])
        else:
            reader.feed(tok.token_bytes(tid).decode('utf-8', 'replace'))
    reader.finish()
    return reader.parsed('')


def test_atem_acceptor():
    flat = muse_flat_tools(TOOLS)
    acc = Acceptor(flat, syntax='atem')

    def accepts(text: str, names: ta.Any = None) -> bool:
        st = acc.initial(names)
        for c in text.encode():
            st = acc.advance(st, c)
            if not st:
                return False
        return acc.is_complete(st)

    # Valid calls: enum, int, bool, array, union [int, null], namespaced
    assert accepts(
        '<atem:function_calls>\n'
        '<atem:invoke name="get_weather">\n'
        '<atem:parameter name="city">Oslo</atem:parameter>\n'
        '<atem:parameter name="days">3</atem:parameter>\n'
        '<atem:parameter name="detailed">true</atem:parameter>\n'
        '</atem:invoke>\n'
        '</atem:function_calls>',
    )
    assert accepts(
        '<atem:function_calls>\n'
        '<atem:invoke name="get">\n'
        '<atem:parameter name="x"> -1.5 </atem:parameter>\n'
        '<atem:parameter name="flags">[true, false]</atem:parameter>\n'
        '<atem:parameter name="opt">null</atem:parameter>\n'
        '</atem:invoke>\n'
        '</atem:function_calls>',
        ('get',),
    )
    assert accepts(
        '<atem:function_calls>\n'
        '<atem:invoke name="fs.stat">\n'
        '<atem:parameter name="kind">dir</atem:parameter>\n'
        '</atem:invoke>\n'
        '</atem:function_calls>',
        ('fs.stat',),
    )

    # Invalid: wrong tool, missing required, duplicate param, Python True instead of JSON true, trailing bytes
    assert not accepts(
        '<atem:function_calls>\n<atem:invoke name="get_weather">\n'
        '<atem:parameter name="city">Oslo</atem:parameter>\n</atem:invoke>\n</atem:function_calls>',
        ('get',),
    )
    assert not accepts(
        '<atem:function_calls>\n<atem:invoke name="get_weather">\n'
        '<atem:parameter name="days">2</atem:parameter>\n</atem:invoke>\n</atem:function_calls>',
    )
    assert not accepts(
        '<atem:function_calls>\n<atem:invoke name="get_weather">\n'
        '<atem:parameter name="city">Oslo</atem:parameter>\n'
        '<atem:parameter name="city">Rome</atem:parameter>\n</atem:invoke>\n</atem:function_calls>',
    )
    assert not accepts(
        '<atem:function_calls>\n<atem:invoke name="get_weather">\n'
        '<atem:parameter name="city">Oslo</atem:parameter>\n'
        '<atem:parameter name="detailed">True</atem:parameter>\n</atem:invoke>\n</atem:function_calls>',
    )
    assert not accepts(
        '<atem:function_calls>\n<atem:invoke name="get_weather">\n'
        '<atem:parameter name="city">Oslo</atem:parameter>\n</atem:invoke>\n</atem:function_calls>\n',
    )

    # Zero-parameter tool, free string (may include quotes/newlines/spaces, not </atem:parameter>), additionalProperties
    extra_tools = [
        {'type': 'function', 'function': {'name': 'ping', 'parameters': {'type': 'object', 'properties': {}}}},
        {'type': 'function', 'function': {'name': 'note', 'parameters': {
            'type': 'object',
            'properties': {'body': {'type': 'string'}},
            'required': ['body'],
            'additionalProperties': True,
        }}},
    ]
    acc2 = Acceptor(extra_tools, syntax='atem')
    st = acc2.initial(('ping',))
    for c in b'<atem:function_calls>\n<atem:invoke name="ping">\n</atem:invoke>\n</atem:function_calls>':
        st = acc2.advance(st, c)
    assert acc2.is_complete(st)

    st = acc2.initial(('note',))
    body_call = (
        '<atem:function_calls>\n'
        '<atem:invoke name="note">\n'
        '<atem:parameter name="body">  line 1 "quoted"\nline 2 <tag>  </atem:parameter>\n'
        '<atem:parameter name="extra_k">anything</atem:parameter>\n'
        '</atem:invoke>\n'
        '</atem:function_calls>'
    )
    for c in body_call.encode():
        st = acc2.advance(st, c)
    assert acc2.is_complete(st)

    # Brute-force TokenMasks verification for ATEM shortcuts (ptext, pfree, pkey, JSON value)
    with tempfile.TemporaryDirectory() as tmp:
        tok, _ = _protocol(tmp)
        vocab = Vocab.for_tokenizer(tok)
        masks = TokenMasks(acc2, vocab)

        def brute(state) -> frozenset[int]:
            out: set[int] = set()
            for i in range(vocab.n):
                if i in tok.special_ids and tok.tokens[i] != '</tool_call>':
                    continue
                b = vocab.bytes[i]
                if not b:
                    continue
                s = state
                for c in b:
                    s = acc2.advance(s, c)
                    if not s:
                        break
                if s:
                    out.add(i)
            return frozenset(out)

        prefixes = (
            b'',
            b'<atem:function_calls>\n<atem:invoke name="note">\n<atem:parameter name="',
            b'<atem:function_calls>\n<atem:invoke name="note">\n<atem:parameter name="bo',
            b'<atem:function_calls>\n<atem:invoke name="note">\n<atem:parameter name="ex',
            b'<atem:function_calls>\n<atem:invoke name="note">\n<atem:parameter name="body">',
            b'<atem:function_calls>\n<atem:invoke name="note">\n<atem:parameter name="body">hello</atem:param',
        )
        for pref in prefixes:
            st = acc2.initial(('note',))
            for c in pref:
                st = acc2.advance(st, c)
            assert masks.allowed(st) == brute(st), pref


def test_controller():
    with tempfile.TemporaryDirectory() as tmp:
        tok, protocol = _protocol(tmp)
        sp = tok.special

        def names(c: ta.Any) -> list[str] | None:
            al = c.allowed()
            return None if al is None else sorted(tok.tokens[i] for i in al)

        def feed(c: ta.Any, text: str, *, checked: bool = True) -> None:
            for t in protocol.encode(text):
                al = c.allowed()
                if checked:
                    assert al is None or t in al, (text, tok.tokens[t], (names(c) or [])[:10])
                c.feed(t)

        # 1. auto: reasoning -> commentary -> parallel ATEM calls -> <|eot|>
        c = protocol.constraint(TOOLS, 'auto', None)
        assert isinstance(c, MuseToolConstraint)
        feed(c, f' to=self{MUSE_MESSAGE}let me check{MUSE_EOM}')
        assert names(c) == [MUSE_START]
        feed(c, f'{MUSE_START}assistant to=commentary{MUSE_MESSAGE}Checking weather.{MUSE_EOM}')
        feed(c, f'{MUSE_START}assistant to=get')
        # 'get' is complete (so <|message|> allowed) AND prefix of 'get_weather' (so '_' allowed)
        assert set(names(c) or ()) == {MUSE_MESSAGE, '_'}
        feed(c, f'_weather{MUSE_MESSAGE}')
        assert names(c) == ['<']
        feed(
            c,
            '<atem:function_calls>\n'
            '<atem:invoke name="get_weather">\n'
            '<atem:parameter name="city">Oslo</atem:parameter>\n'
            '</atem:invoke>\n'
            '</atem:function_calls>',
        )
        assert c.calls == 1 and set(names(c) or ()) == {MUSE_EOM, MUSE_EOT, '<|end_of_text|>'}
        feed(c, f'{MUSE_EOM}{MUSE_START}assistant to=fs.stat{MUSE_MESSAGE}')
        feed(
            c,
            '<atem:function_calls>\n'
            '<atem:invoke name="fs.stat">\n'
            '<atem:parameter name="kind">file</atem:parameter>\n'
            '</atem:invoke>\n'
            '</atem:function_calls>' + MUSE_EOT,
        )
        assert c.calls == 2 and c.done and c.violations == 0

        # 2. required: at most one reasoning message (no <|eot|> during reasoning), then must call a declared tool
        c = protocol.constraint(TOOLS, 'required', None)
        feed(c, ' to=')
        assert set(names(c) or ()) == {'s', 'g', 'f'}  # self, get/get_weather, fs.stat (no user/commentary!)
        feed(c, f'self{MUSE_MESSAGE}')
        al = c.allowed()
        assert al is not None and sp[MUSE_EOT] not in al and sp[MUSE_MESSAGE] not in al and sp[MUSE_EOM] in al
        feed(c, f'thinking{MUSE_EOM}{MUSE_START}assistant to=')
        assert set(names(c) or ()) == {'g', 'f'}  # reasoning spent -> must call a tool
        feed(
            c,
            f'get{MUSE_MESSAGE}<atem:function_calls>\n<atem:invoke name="get">\n'
            '<atem:parameter name="x">1</atem:parameter>\n</atem:invoke>\n</atem:function_calls>',
        )
        assert c.calls == 1 and set(names(c) or ()) == {MUSE_EOM, MUSE_EOT, '<|end_of_text|>'}
        feed(c, MUSE_EOT)
        assert c.done and c.violations == 0

        # required with thinking=False: cannot open 'self' on message 1
        c = protocol.constraint(TOOLS, 'required', None, enable_thinking=False)
        feed(c, ' to=')
        assert set(names(c) or ()) == {'g', 'f'}

        # 3. named function: only that tool, turn ends immediately on <|eot|> after the call
        c = protocol.constraint(TOOLS, NAMED_NS, None, enable_thinking=False)
        feed(c, ' to=')
        assert names(c) == ['f']
        feed(
            c,
            f'fs.stat{MUSE_MESSAGE}<atem:function_calls>\n<atem:invoke name="fs.stat">\n'
            '<atem:parameter name="kind">dir</atem:parameter>\n</atem:invoke>\n</atem:function_calls>',
        )
        assert c.calls == 1 and set(names(c) or ()) == {MUSE_EOT, '<|end_of_text|>'}
        feed(c, MUSE_EOT)
        assert c.done and c.violations == 0

        # 4. none: no tool recipients offered; with thinking=False also no 'self'
        c = protocol.constraint(TOOLS, 'none', None)
        feed(c, ' to=')
        assert set(names(c) or ()) == {'s', 'c', 'u'}
        c = protocol.constraint(TOOLS, 'none', None, enable_thinking=False)
        feed(c, ' to=')
        assert set(names(c) or ()) == {'c', 'u'}

        # 5. layout whitespace rationing inside ATEM JSON parameter values, untouched inside string params
        text_tool = [{'type': 'function', 'function': {'name': 'say', 'parameters': {
            'type': 'object',
            'properties': {'msg': {'type': 'string'}, 'n': {'type': 'integer'}},
            'required': ['msg', 'n'],
            'additionalProperties': False,
        }}}]
        c = protocol.constraint(text_tool, 'required', None, enable_thinking=False)
        feed(
            c,
            f' to=say{MUSE_MESSAGE}<atem:function_calls>\n<atem:invoke name="say">\n'
            '<atem:parameter name="msg">a     b</atem:parameter>\n'
            '<atem:parameter name="n">',
        )
        space = tok.encode(' ', add_bos=False, parse_special=False)[0]
        assert space in (c.allowed() or ())
        feed(c, '  ')
        assert space not in (c.allowed() or ())  # rationed after 2 layout whitespace tokens
        feed(c, '42</atem:parameter>\n</atem:invoke>\n</atem:function_calls>' + MUSE_EOT)
        assert c.calls == 1 and c.done and c.violations == 0

        # 6. clone isolation on grammar violation
        c = protocol.constraint(TOOLS, 'required', None, enable_thinking=False)
        feed(c, f' to=get{MUSE_MESSAGE}')
        look = c.clone()
        feed(look, 'x', checked=False)
        assert look.violations == 1 and c.violations == 0 and names(c) == ['<']

        # 7. JSON mode: reasoning once -> user JSON -> <|eot|>
        j = protocol.constraint(None, None, {'type': 'json_schema', 'json_schema': {'schema': SCHEMA}})
        assert isinstance(j, MuseJsonConstraint)
        feed(j, ' to=')
        assert set(names(j) or ()) == {'s', 'u'}
        feed(j, f'self{MUSE_MESSAGE}hm{MUSE_EOM}{MUSE_START}assistant to=')
        assert names(j) == ['u']
        feed(j, f'user{MUSE_MESSAGE}')
        assert MUSE_EOT not in (names(j) or ())
        feed(j, '{"a": 7')
        assert MUSE_EOT not in (names(j) or ())
        feed(j, '}')
        assert MUSE_EOT in (names(j) or ())
        feed(j, '\n\n')
        assert set(names(j) or ()) == {MUSE_EOT, '<|end_of_text|>'}
        feed(j, MUSE_EOT)
        assert j.done and j.violations == 0

        # tools + tool_choice='none' + response_format=json_schema uses MuseJsonConstraint
        j2 = protocol.constraint(TOOLS, 'none', {'type': 'json_object'}, enable_thinking=False)
        assert isinstance(j2, MuseJsonConstraint)
        feed(j2, ' to=')
        assert names(j2) == ['u']

        # 8. Plain constraint suppresses reasoning when thinking=False
        p = protocol.constraint(None, None, None, enable_thinking=False)
        assert isinstance(p, MusePlainConstraint)
        feed(p, ' to=')
        assert set(names(p) or ()) == {'c', 'u'}

        # 9. protocol.check validates choices and response formats cleanly
        protocol.check(TOOLS, 'auto', None)
        protocol.check(TOOLS, 'required', None)
        protocol.check(TOOLS, 'none', {'type': 'json_schema', 'json_schema': {'schema': SCHEMA}})
        protocol.check(TOOLS, NAMED_NS, None)
        with pytest.raises(ValueError, match='tool_choice'):
            protocol.check(TOOLS, 'bogus', None)
        with pytest.raises(ValueError, match='not declared'):
            protocol.check(TOOLS, {'type': 'function', 'function': {'name': 'missing'}}, None)
        with pytest.raises(ValueError, match='response_format'):
            protocol.check(None, None, {'type': 'xml'})


def _walk(c: ta.Any, rng: random.Random, n_tokens: int, n_vocab: int, bias: ta.Sequence[int]) -> list[int]:
    out: list[int] = []
    for _ in range(n_tokens):
        if c.done:
            break
        al = c.allowed()
        pool = sorted(al) if al is not None else list(range(n_vocab))
        if len(pool) > 50:
            pool = [*[i for i in bias if al is None or i in al] * 8, *rng.sample(pool, 20)]
        t = rng.choice(pool)
        out.append(t)
        c.feed(t)
    return out


def test_what_is_admitted_reads_well():
    with tempfile.TemporaryDirectory() as tmp:
        tok, protocol = _protocol(tmp)
        bias = [tok.special[t] for t in (MUSE_START, MUSE_MESSAGE, MUSE_EOM, MUSE_EOT)]
        rng = random.Random(0)
        n_vocab = len(tok.tokens)

        made: dict[str, int] = {}
        for choice in ('auto', 'required', 'none', NAMED, NAMED_NS):
            n_calls = 0
            for seed in range(120):
                rng.seed(seed)
                thinking = bool(seed % 2)
                c = protocol.constraint(TOOLS, choice, None, enable_thinking=thinking)
                ids = _walk(c, rng, 500, n_vocab, bias)
                assert c.violations == 0
                parsed = _read_tokens(protocol, tok, ids, TOOLS)
                assert thinking or not parsed.reasoning, (choice, seed, parsed)

                calls = parsed.tool_calls
                if not c.done and c.kind == 'call' and c.calls < len(calls):
                    calls = calls[:-1]
                assert len(calls) == c.calls, (choice, seed, calls, c.calls)
                for call in calls:
                    _check_args(call['function']['name'], json.loads(call['function']['arguments']))
                n_calls += len(calls)

                if choice == 'none':
                    assert not parsed.tool_calls
                elif choice != 'auto' and c.done:
                    assert calls
                    if choice is NAMED:
                        assert [call['function']['name'] for call in calls] == ['get']
                    elif choice is NAMED_NS:
                        assert [call['function']['name'] for call in calls] == ['fs.stat']

            made[str(choice)] = n_calls

        assert (
            made['auto']
            and made['required'] >= 80
            and made[str(NAMED)] >= 80
            and made[str(NAMED_NS)] >= 80
            and not made['none']
        ), made

        done = 0
        for seed in range(120):
            rng.seed(seed)
            thinking = bool(seed % 2)
            c = protocol.constraint(
                None,
                None,
                {'type': 'json_schema', 'json_schema': {'schema': SCHEMA}},
                enable_thinking=thinking,
            )
            ids = _walk(c, rng, 500, n_vocab, bias)
            assert c.violations == 0
            if not c.done:
                continue
            parsed = _read_tokens(protocol, tok, ids, None)
            _check_value(json.loads(parsed.content))
            assert not parsed.tool_calls
            assert thinking or not parsed.reasoning
            done += 1
        assert done >= 80, done


def test_engine_plain_lookup_and_dflash():
    """
    Serving engine on a synthetic Muse + DFlash-2 checkpoint: plain decode, prompt-lookup speculative decoding, and
    DFlash-2 speculative decoding all obey ATEM tool_choice ('required', named, 'none'), `enable_thinking=False`,
    and JSON schema `response_format` (batch & streaming).
    """

    try:
        from .....backends.torch import TorchOps
    except ImportError:
        pytest.skip('torch not installed')

    with tempfile.TemporaryDirectory() as tmp:
        model_dir = tmp + '/muse-tiny'
        draft_dir = model_dir + '-assistant'
        write_muse_checkpoint(model_dir, nvfp4=False)
        write_dflash_checkpoint(draft_dir, dflash_test_config(), nvfp4=False)

        src = open_source(model_dir)
        tok = Tokenizer.from_spec(src.tokenizer_spec)
        ops = TorchOps('cpu', capture_mode='static', triton=False)
        model = load_qwen35(src, ops, dtype='f32', mtp=True, verbose=False)
        defaults = SamplingDefaults(temperature=40.0, top_k=0, top_p=1.0, max_tokens=260)
        msgs = [{'role': 'user', 'content': 'weather? weather? weather?'}]

        spec_rounds_total = 0
        for spec, lookup_ngram, lookup_k in (
                (0, 0, 3),
                (0, 1, 3),
                (5, 0, 3),
        ):
            engine = Engine(
                ManualGenerationRunner(
                    model,
                    capacity=1024,
                    spec=spec,
                    lookup_ngram=lookup_ngram,
                    lookup_k=lookup_k,
                ),
                tok,
                defaults=defaults,
                log=None,
            ).start()

            def run(body: dict) -> ta.Any:
                req = Request.from_json(
                    {'messages': msgs, 'seed': 7, **body},
                    defaults,
                    True,
                    engine.protocol.reasoning_effort,  # noqa: B023
                )
                engine.check(req)  # noqa: B023
                return engine.run_sync(req)  # noqa: B023

            for choice, stream in (('required', False), (NAMED, True), (NAMED_NS, False)):
                res = run({
                    'tools': TOOLS,
                    'tool_choice': choice,
                    'stream': stream,
                    'chat_template_kwargs': {'enable_thinking': False},
                })
                assert res.finish_reason == 'tool_calls' and res.tool_calls, (spec, lookup_ngram, choice, res.text)
                calls = res.tool_calls
                if res.completion_tokens == defaults.max_tokens and len(calls) > 1:
                    calls = calls[:-1]
                for call in calls:
                    _check_args(call['function']['name'], json.loads(call['function']['arguments']))
                if choice is NAMED:
                    assert calls[0]['function']['name'] == 'get'
                elif choice is NAMED_NS:
                    assert calls[0]['function']['name'] == 'fs.stat'
                spec_rounds_total += res.spec_rounds

            res = run({'tools': TOOLS, 'tool_choice': 'none', 'max_tokens': 50})
            assert not res.tool_calls and res.finish_reason != 'tool_calls'

            res = run({'chat_template_kwargs': {'enable_thinking': False}, 'max_tokens': 60})
            assert not res.reasoning and not res.tool_calls, res.text

            res = run({
                'response_format': {'type': 'json_schema', 'json_schema': {'name': 'v', 'schema': SCHEMA}},
                'chat_template_kwargs': {'enable_thinking': False},
                'max_tokens': 400,
            })
            assert res.finish_reason == 'stop', (spec, lookup_ngram, res.text)
            _check_value(json.loads(res.content))

        assert spec_rounds_total > 0
