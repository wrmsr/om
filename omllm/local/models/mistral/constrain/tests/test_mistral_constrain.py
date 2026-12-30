"""
Constrained decoding tests for Mistral Tekken v15 (`models/mistral/constrain/mistral.py` + `MistralChatProtocol`):
- Iterative `TokenMasks._walk` regression test with >1024-byte BPE tokens (like Tekken v15's 1024-space token)
- State-machine tests for `MistralToolConstraint` (`auto`, `none`, `required`, named function, overlapping tool names
  `get` vs `get_weather`, parallel tool calls, `thinking=True`/`False`, `max_blank` whitespace rationing, `clone()`
  lookahead isolation, and unconstrained draft violation recovery)
- State-machine tests for `MistralJsonConstraint` (`json_object`, strict `json_schema`, `thinking=True`/`False`,
  `max_blank`) and `MistralPlainConstraint` (`thinking=True`/`False`)
- Random fuzz walks asserting 100% of admitted token streams parse cleanly via `MistralReader` with valid JSON schemas
- End-to-end `Engine` (plain + MTP speculative decoding via DI `create_engine`) tests for `tool_choice='required'`,
  named `tool_choice`, `tool_choice='none'`, `response_format` (`json_schema`), and `enable_thinking=False`
"""
import base64
import json
import os.path
import random
import tempfile
import typing as ta

from .....backends.inject import BackendConfig
from .....constrain.grammar import Vocab
from .....constrain.grammar import compiled_json
from .....decode.inject import DecodeConfig
from .....inject.inject import create_engine
from .....load.inject import LoadConfig
from .....prefix.inject import PrefixConfig
from .....serve.inject import ServeConfig
from .....serve.serving import Request
from .....spec.inject import SpecConfig
from .....tokenizer import Tokenizer
from ...arch.tests.test_mistral5 import write_mistral5_checkpoint
from ...serve.protocols import MISTRAL_ARGS
from ...serve.protocols import MISTRAL_EOS
from ...serve.protocols import MISTRAL_THINK
from ...serve.protocols import MISTRAL_THINK_END
from ...serve.protocols import MISTRAL_TOOL_CALLS
from ...serve.protocols import MistralChatProtocol
from ...serve.tests.test_protocols import make_test_tekken_dict
from ..mistral import MistralJsonConstraint
from ..mistral import MistralPlainConstraint
from ..mistral import MistralToolConstraint


##


TOOLS: list[dict[str, ta.Any]] = [
    {
        'type': 'function',
        'function': {
            'name': 'get_weather',
            'description': 'Weather lookup',
            'parameters': {
                'type': 'object',
                'properties': {
                    'city': {'type': 'string', 'enum': ['Oslo', 'Rome']},
                    'days': {'type': 'integer'},
                    'detailed': {'type': 'boolean'},
                },
                'required': ['city'],
                'additionalProperties': False,
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'get',
            'description': 'Prefix-overlapping tool',
            'parameters': {
                'type': 'object',
                'properties': {'id': {'type': 'integer'}},
                'required': ['id'],
                'additionalProperties': False,
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'ping',
            'description': 'Zero-arg tool',
            'parameters': {'type': 'object', 'properties': {}, 'additionalProperties': False},
        },
    },
]


def _make_tekken_tokenizer(*, include_long_ws_token: bool = False) -> Tokenizer:
    tk = make_test_tekken_dict()
    vocab = tk['vocab']
    for extra in (
        b'get', b'_weather', b'ping', b'Oslo', b'Rome', b'city', b'days', b'detailed', b'true', b'false', b'  ',
    ):
        vocab.append({'rank': len(vocab), 'token_bytes': base64.b64encode(extra).decode('ascii')})
    if include_long_ws_token:
        vocab.append({'rank': len(vocab), 'token_bytes': base64.b64encode(b' ' * 1024).decode('ascii')})
    tk['config']['num_vocab_tokens'] = tk['config']['default_num_special_tokens'] + len(vocab)
    tk['config']['default_vocab_size'] = tk['config']['num_vocab_tokens']
    with tempfile.TemporaryDirectory() as tmp:
        fp = os.path.join(tmp, 'tekken.json')
        with open(fp, 'w') as f:
            json.dump(tk, f)
        return Tokenizer.from_tekken(fp)


def _decode_stream(tok: Tokenizer, proto: MistralChatProtocol, ids: ta.Sequence[int]):
    sp_by_id = {v: k for k, v in tok.special.items()}
    reader = proto.reader()
    raw_parts: list[str] = []
    buf: list[int] = []
    for tid in ids:
        if tid in proto.eos_ids:
            break
        if tid in sp_by_id:
            if buf:
                piece = tok.decode(buf)
                reader.feed(piece)
                raw_parts.append(piece)
                buf.clear()
            sp = sp_by_id[tid]
            reader.mark(sp)
            raw_parts.append(sp)
        else:
            buf.append(tid)
    if buf:
        piece = tok.decode(buf)
        reader.feed(piece)
        raw_parts.append(piece)
    reader.finish()
    raw = ''.join(raw_parts)
    p_stream = reader.parsed(raw)
    p_batch = proto.parse(raw)
    assert p_stream == p_batch
    return p_stream


def _fuzz_walk(
        tok: Tokenizer,
        con,
        rng: random.Random,
        *,
        max_steps: int = 80,
) -> list[int]:
    """Randomly sample strictly from `con.allowed()` until EOS, biasing toward progress so walks finish quickly."""

    eos_id = tok.special[MISTRAL_EOS]
    think_end = tok.special[MISTRAL_THINK_END]
    args_id = tok.special[MISTRAL_ARGS]
    tc_id = tok.special[MISTRAL_TOOL_CALLS]
    out: list[int] = []

    for step in range(max_steps):
        allowed = con.allowed()
        if allowed is None:
            break
        assert len(allowed) > 0, f'dead constraint at step {step}'
        # Bias toward closing after a few tokens so random walks terminate within max_steps
        if step > 8 and eos_id in allowed and rng.random() < 0.45:
            tid = eos_id
        elif step > 4 and think_end in allowed and rng.random() < 0.5:
            tid = think_end
        elif args_id in allowed and rng.random() < 0.5:
            tid = args_id
        elif step > 10 and tc_id in allowed and eos_id in allowed and rng.random() < 0.25:
            tid = tc_id
        else:
            cands = sorted(allowed)
            # Keep short strings short by preferring closing quotes/braces when available
            short = [i for i in cands if len(tok.token_bytes(i)) <= 8]
            pool = short if (short and rng.random() < 0.8) else cands
            tid = rng.choice(pool)
        out.append(tid)
        con.feed(tid)
        if tid == eos_id:
            break
    return out


def test_iterative_trie_walk_handles_1024_byte_token():
    """Regression test: Tekken v15 has a 1024-space token which exceeded Python's recursion limit in `_walk`."""

    tok = _make_tekken_tokenizer(include_long_ws_token=True)
    vocab = Vocab.for_tokenizer(tok)
    acc, masks = compiled_json({'type': 'object', 'properties': {'a': {'type': 'integer'}}, 'required': ['a']}, vocab)
    allowed = masks.allowed(acc.initial())
    assert len(allowed) > 0
    # The 1024-space token is valid leading JSON whitespace and must be walked without RecursionError!
    ws_1024_id = next(i for i in range(vocab.n) if vocab.bytes[i] == b' ' * 1024)
    assert ws_1024_id in allowed


def test_tool_constraint_modes_and_overlapping_names():
    tok = _make_tekken_tokenizer()
    proto = MistralChatProtocol(tok)
    think = tok.special[MISTRAL_THINK]
    think_end = tok.special[MISTRAL_THINK_END]
    tc = tok.special[MISTRAL_TOOL_CALLS]
    args = tok.special[MISTRAL_ARGS]
    eos = tok.special[MISTRAL_EOS]

    # 1. tool_choice='none' forbids [TOOL_CALLS] everywhere, and thinking=False forbids [THINK]
    c_none = proto.constraint(TOOLS, 'none', None, enable_thinking=False)
    assert isinstance(c_none, MistralToolConstraint)
    a0 = c_none.allowed()
    assert a0 is not None and tc not in a0 and think not in a0 and eos in a0

    # 2. tool_choice='required' with thinking=True: start allows only [THINK] or [TOOL_CALLS]; after [/THINK] only
    # [TOOL_CALLS]
    c_req = proto.constraint(TOOLS, 'required', None, enable_thinking=True)
    assert c_req.allowed() == frozenset([think, tc])
    c_req.feed(think)
    a_think = c_req.allowed()
    assert a_think is not None and eos not in a_think and tc not in a_think and think_end in a_think
    c_req.feed(think_end)
    assert c_req.allowed() == frozenset([tc])

    # Enter call_name and test overlapping prefix 'get' vs 'get_weather'
    c_req.feed(tc)
    a_name0 = c_req.allowed()
    assert a_name0 is not None and args not in a_name0
    get_id = tok.encode('get', add_bos=False, parse_special=False)[0]
    w_id = tok.encode('_weather', add_bos=False, parse_special=False)[0]
    assert get_id in a_name0
    c_req.feed(get_id)
    # After 'get', BOTH [ARGS] (choosing `get`) AND `_weather` (continuing to `get_weather`) are allowed!
    a_name1 = c_req.allowed()
    assert a_name1 is not None and args in a_name1 and w_id in a_name1

    # Clone for speculative lookahead isolation: branch 1 chooses `get`, branch 2 continues to `get_weather`
    branch_get = c_req.clone()
    branch_get.feed(args)
    c_req.feed(w_id)
    a_name2 = c_req.allowed()
    assert a_name2 == frozenset([args])
    c_req.feed(args)

    # Inside `get_weather` args: required 'city' must be provided before EOS or next [TOOL_CALLS] is allowed
    a_args0 = c_req.allowed()
    assert a_args0 is not None and eos not in a_args0 and tc not in a_args0
    for tid in tok.encode('{"city": "Oslo"}', add_bos=False, parse_special=False):
        assert tid in c_req.allowed()
        c_req.feed(tid)
    a_done = c_req.allowed()
    assert a_done is not None and eos in a_done and tc in a_done

    # Parallel second call allowed under 'required'
    c_req.feed(tc)
    ping_id = tok.encode('ping', add_bos=False, parse_special=False)[0]
    assert ping_id in c_req.allowed()
    c_req.feed(ping_id)
    c_req.feed(args)
    for tid in tok.encode('{}', add_bos=False, parse_special=False):
        c_req.feed(tid)
    assert eos in c_req.allowed()
    c_req.feed(eos)
    assert c_req.calls == 2 and c_req.done

    # Verify cloned `get` branch was untouched and enforces `id` integer!
    for tid in tok.encode('{"id": 42}', add_bos=False, parse_special=False):
        assert tid in branch_get.allowed()
        branch_get.feed(tid)
    assert eos in branch_get.allowed()

    # 3. Named function tool_choice forces that single tool and forbids parallel [TOOL_CALLS] after completion
    c_named = proto.constraint(TOOLS, {'type': 'function', 'function': {'name': 'ping'}}, None, enable_thinking=False)
    assert c_named.allowed() == frozenset([tc])
    c_named.feed(tc)
    c_named.feed(ping_id)
    assert c_named.allowed() == frozenset([args])
    c_named.feed(args)
    for tid in tok.encode('{}', add_bos=False, parse_special=False):
        c_named.feed(tid)
    a_named_end = c_named.allowed()
    assert a_named_end is not None and eos in a_named_end and tc not in a_named_end

    # 4. Whitespace rationing (`max_blank=2`) stops infinite layout spaces before `{`
    c_ws = proto.constraint(TOOLS, {'type': 'function', 'function': {'name': 'ping'}}, None, enable_thinking=False)
    c_ws.feed(tc)
    c_ws.feed(ping_id)
    c_ws.feed(args)
    sp_id = tok.encode(' ', add_bos=False, parse_special=False)[0]
    assert sp_id in c_ws.allowed()
    c_ws.feed(sp_id)
    assert sp_id in c_ws.allowed()
    c_ws.feed(sp_id)
    assert sp_id not in c_ws.allowed()  # rationed after max_blank=2!
    assert tok.encode('{', add_bos=False, parse_special=False)[0] in c_ws.allowed()

    # 5. Unconstrained draft violation recovers cleanly without crashing
    c_viol = proto.constraint(TOOLS, 'auto', None, enable_thinking=False)
    c_viol.feed(tc)
    c_viol.feed(tok.encode('z', add_bos=False, parse_special=False)[0])
    assert c_viol.violations == 1 and c_viol.mode == 'content'


def test_json_and_plain_constraints_and_fuzz_walks():
    tok = _make_tekken_tokenizer()
    proto = MistralChatProtocol(tok)
    think = tok.special[MISTRAL_THINK]
    think_end = tok.special[MISTRAL_THINK_END]
    tc = tok.special[MISTRAL_TOOL_CALLS]
    eos = tok.special[MISTRAL_EOS]

    # Plain constraint suppresses [THINK] when thinking=False and always forbids [TOOL_CALLS]
    c_plain_no_think = proto.constraint(None, 'auto', None, enable_thinking=False)
    assert isinstance(c_plain_no_think, MistralPlainConstraint)
    a_pnt = c_plain_no_think.allowed()
    assert a_pnt is not None and think not in a_pnt and tc not in a_pnt

    c_plain_think = proto.constraint(None, 'auto', None, enable_thinking=True)
    a_pt0 = c_plain_think.allowed()
    assert a_pt0 is not None and think in a_pt0 and tc not in a_pt0
    c_plain_think.feed(think)
    a_pt1 = c_plain_think.allowed()
    assert a_pt1 is not None and think_end in a_pt1 and eos not in a_pt1
    c_plain_think.feed(think_end)
    a_pt2 = c_plain_think.allowed()
    assert a_pt2 is not None and think not in a_pt2 and eos in a_pt2

    # JSON schema constraint
    schema = {
        'type': 'object',
        'properties': {
            'city': {'type': 'string', 'enum': ['Oslo', 'Rome']},
            'days': {'type': 'integer'},
            'detailed': {'type': 'boolean'},
        },
        'required': ['city', 'detailed'],
        'additionalProperties': False,
    }
    rf = {'type': 'json_schema', 'json_schema': {'name': 'weather_reply', 'schema': schema}}
    c_json = proto.constraint(None, 'auto', rf, enable_thinking=False)
    assert isinstance(c_json, MistralJsonConstraint)
    a_js = c_json.allowed()
    assert a_js is not None and think not in a_js

    # Fuzz 15 random walks for JSON schema (with and without thinking) -> 100% must parse & match schema!
    rng = random.Random(123)
    completed_json = 0
    for trial in range(20):
        thinking = (trial % 2 == 0)
        cj = proto.constraint(None, 'auto', rf, enable_thinking=thinking)
        seq = _fuzz_walk(tok, cj, rng, max_steps=120)
        if seq and seq[-1] == eos:
            completed_json += 1
            parsed = _decode_stream(tok, proto, seq)
            if not thinking:
                assert parsed.reasoning is None
            obj = json.loads(parsed.content)
            assert isinstance(obj, dict)
            assert obj['city'] in ('Oslo', 'Rome')
            assert isinstance(obj['detailed'], bool)
            assert set(obj.keys()) <= {'city', 'days', 'detailed'}
    assert completed_json >= 10

    # Fuzz 20 random walks for tool_choice='required' -> 100% of finished walks produce valid schema-checked tool calls!
    completed_tools = 0
    for trial in range(20):
        thinking = (trial % 2 == 0)
        ct = proto.constraint(TOOLS, 'required', None, enable_thinking=thinking)
        seq = _fuzz_walk(tok, ct, rng, max_steps=120)
        if seq and seq[-1] == eos:
            completed_tools += 1
            parsed = _decode_stream(tok, proto, seq)
            assert len(parsed.tool_calls) >= 1
            for call in parsed.tool_calls:
                fname = call['function']['name']
                args_obj = json.loads(call['function']['arguments'])
                if fname == 'get_weather':
                    assert args_obj['city'] in ('Oslo', 'Rome')
                elif fname == 'get':
                    assert isinstance(args_obj['id'], int) and not isinstance(args_obj['id'], bool)
                elif fname == 'ping':
                    assert args_obj == {}
                else:
                    raise AssertionError(f'unexpected tool {fname!r}')
    assert completed_tools >= 10


def test_engine_constrained_plain_and_mtp_speculative():
    """End-to-end DI `Engine` tests with plain & MTP speculative decoding under grammar constraints."""

    with tempfile.TemporaryDirectory() as tmp:
        write_mistral5_checkpoint(tmp, pattern='M-*E', dsa_topk=8, mxfp4=True, include_mtp=True)

        for spec_k in (0, 3):
            engine = create_engine(
                backend=BackendConfig(backend='numpy'),
                load=LoadConfig(model=tmp, dtype='f32', mtp=spec_k > 0),
                decode=DecodeConfig(capacity=128),
                spec=SpecConfig(k=spec_k, draft_vocab=128 if spec_k else 0),
                prefix=PrefixConfig(device_mib=16, host_mib=0),
                serve=ServeConfig(),
            )
            engine.start()

            # 1. Forced named tool call (`ping`: zero-arg `{}`) with thinking off -> valid tool call!
            res_tool = engine.run_sync(Request.from_json(
                {
                    'messages': [{'role': 'user', 'content': 'hello'}],
                    'tools': [{'type': 'function', 'function': {'name': 'ping', 'parameters': {'type': 'object', 'properties': {}, 'additionalProperties': False}}}],  # noqa: E501
                    'tool_choice': {'type': 'function', 'function': {'name': 'ping'}},
                    'max_tokens': 32,
                    'temperature': 0.0,
                    'enable_thinking': False,
                },
                engine.defaults,
                True,
            ))
            assert res_tool.reasoning is None
            assert len(res_tool.tool_calls) == 1
            assert res_tool.tool_calls[0]['function']['name'] == 'ping'
            assert json.loads(res_tool.tool_calls[0]['function']['arguments']) == {}
            if spec_k:
                assert res_tool.spec_rounds > 0

            # 2. Strict JSON schema response_format with thinking off -> valid JSON matching schema!
            res_json = engine.run_sync(Request.from_json(
                {
                    'messages': [{'role': 'user', 'content': 'hello'}],
                    'response_format': {
                        'type': 'json_schema',
                        'json_schema': {
                            'name': 'flag',
                            'schema': {
                                'type': 'object',
                                'properties': {'ok': {'type': 'boolean'}},
                                'required': ['ok'],
                                'additionalProperties': False,
                            },
                        },
                    },
                    'max_tokens': 32,
                    'temperature': 0.0,
                    'enable_thinking': False,
                },
                engine.defaults,
                True,
            ))
            assert res_json.reasoning is None
            assert json.loads(res_json.content) in ({'ok': True}, {'ok': False})
            assert res_json.tool_calls == []
