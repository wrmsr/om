import base64
import json

import pytest

from omcore import inject as inj

from .....serve.inject import bind_chat_protocols
from .....serve.protocols import ChatOptions
from .....serve.protocols import ChatProtocolRegistry
from .....serve.registry import CHAT_FORMAT_NAMES
from .....serve.registry import chat_protocol_for
from .....tokenizer import PRE_REGEX
from .....tokenizer import Tokenizer
from ...inject import bind_qwen_family
from ..chatml import ChatmlProtocol
from ..qwen4 import QWEN4_IM_END
from ..qwen4 import QWEN4_IM_START
from ..qwen4 import QWEN4_THINK_CLOSE
from ..qwen4 import QWEN4_THINK_OPEN
from ..qwen4 import QWEN4_TOOL_CLOSE
from ..qwen4 import QWEN4_TOOL_OPEN
from ..qwen4 import Qwen4ChatProtocol
from ..qwen4 import Qwen4Reader
from ..qwen4 import parse_qwen4
from ..qwen4 import qwen4_escape
from ..qwen4 import qwen4_unescape
from ..qwen4 import render_qwen4
from ..qwen4 import speaks_qwen4
from .oracle import ORACLE_TOOLS


##


def _tiny_qwen4_tiktoken(
        *,
        tokenizer_class: str | None = 'Qwen4Tokenizer',
        chat_template: str | None = None,
) -> Tokenizer:
    """Small byte-complete tiktoken tokenizer with Qwen4 special tokens + a few merged tokens for testing."""

    ranks: dict[bytes, int] = {bytes([b]): b for b in range(256)}
    extras = [
        b' <',
        b'think',
        b'user',
        b'system',
        b'assistant',
        b'tool',
        b'Reasoning',
        b' effort',
        b' is',
        b' set',
        b' to',
        b' high',
        b' low',
        b' off',
        b' xhigh',
        b'Write',
        b' hello',
        b'function',
        b'parameter',
        b'path',
        b'read_file',
        b'limit',
        b'aa',
        b'aaa',
        b'aaaa',
    ]
    next_id = 256
    for tok_b in extras:
        ranks[tok_b] = next_id
        next_id += 1

    lines = [f'{base64.b64encode(b).decode("ascii")} {r}\n' for b, r in sorted(ranks.items(), key=lambda kv: kv[1])]
    raw = ''.join(lines).encode('ascii')

    added = {
        str(next_id + 0): {'content': '<|endoftext|>', 'special': True},
        str(next_id + 1): {'content': QWEN4_IM_START, 'special': True},
        str(next_id + 2): {'content': QWEN4_IM_END, 'special': True},
        str(next_id + 3): {'content': QWEN4_TOOL_OPEN, 'special': True},
        str(next_id + 4): {'content': QWEN4_TOOL_CLOSE, 'special': True},
        str(next_id + 5): {'content': QWEN4_THINK_OPEN, 'special': True},
        str(next_id + 6): {'content': QWEN4_THINK_CLOSE, 'special': True},
    }
    tcfg = {
        'added_tokens_decoder': added,
        'eos_token': QWEN4_IM_END,
        'pretokenize_regex': PRE_REGEX['qwen35'],
    }
    if tokenizer_class is not None:
        tcfg['tokenizer_class'] = tokenizer_class
    if chat_template is not None:
        tcfg['chat_template'] = chat_template
    return Tokenizer.from_tiktoken(raw, tcfg)


def test_tiktoken_bpe_leftmost_rank_and_long_piece() -> None:
    # Construct a tricky rank table where b'aaa' (rank 256) beats b'aa' (rank 257), so merging "aaaa" one leftmost
    # merge at a time yields ['aaa', 'a'] rather than ['aa', 'aa'] (greedy all-occurrences would get this wrong).
    ranks: dict[bytes, int] = {bytes([b]): b for b in range(256)}
    ranks[b'aaa'] = 256
    ranks[b'aa'] = 257
    tok = Tokenizer.from_tiktoken(ranks)

    ids = tok.encode('aaaa', parse_special=False)
    assert ids == [256, ord('a')]
    assert tok.decode(ids) == 'aaaa'

    # Exercise both the <= 64 list path and the > 64 heapq path with a long repeated run and verify exact equivalence
    # against a brute-force leftmost minimum-rank BPE implementation.
    long_piece = 'a' * 97
    got_long = tok.encode(long_piece, parse_special=False)
    assert tok.decode(got_long) == long_piece

    parts = [b'a'] * 97
    while len(parts) > 1:
        best_i, best_r = -1, -1
        for i in range(len(parts) - 1):
            r = ranks.get(parts[i] + parts[i + 1])
            if r is not None and (best_r < 0 or r < best_r):
                best_i, best_r = i, r
        if best_i < 0:
            break
        parts[best_i:best_i + 2] = [parts[best_i] + parts[best_i + 1]]
    expected_long = [ranks[p] for p in parts]
    assert got_long == expected_long

    # Multi-byte UTF-8 round-trip through decode and Streamer.
    text = 'Hello \u4e16\u754c \U0001f680 <think>'
    enc = tok.encode(text, parse_special=False)
    assert tok.decode(enc) == text
    st = Tokenizer.Streamer(tok)
    assert ''.join(st.push(i) for i in enc) + st.flush() == text


def test_tiktoken_from_spec_and_file(tmp_path) -> None:
    ranks = {bytes([b]): b for b in range(256)}
    ranks[b'Hi'] = 256
    p = tmp_path / 'tiktoken.model'
    p.write_text(''.join(f'{base64.b64encode(b).decode("ascii")} {r}\n' for b, r in ranks.items()))
    spec = {
        'kind': 'tiktoken',
        'tiktoken_path': str(p),
        'tokenizer_config': {
            'added_tokens_decoder': {'257': {'content': '<|im_end|>', 'special': True}},
            'eos_token': '<|im_end|>',
            'tokenizer_class': 'Qwen4Tokenizer',
        },
    }
    tok = Tokenizer.from_spec(spec)
    assert tok.eos_id == 257
    assert tok.tokenizer_class == 'Qwen4Tokenizer'
    assert tok.encode('Hi<|im_end|>') == [256, 257]
    assert tok.token_bytes(256) == b'Hi'
    assert tok.token_bytes(257) == b'<|im_end|>'


def test_qwen4_protocol_rendering_and_efforts() -> None:
    tok = _tiny_qwen4_tiktoken()
    proto = Qwen4ChatProtocol(tok)
    assert proto.name == 'qwen4'
    assert 'qwen4' in CHAT_FORMAT_NAMES

    # Basic prompt: initial effort system turn + separate user system/developer turns + user + opened <think>
    rendered = qwen4_unescape(proto.render(
        [
            {'role': 'system', 'content': 'SYS'},
            {'role': 'developer', 'content': 'DEV'},
            {'role': 'user', 'content': 'Hi'},
        ],
        enable_thinking=True,
    ))
    assert rendered == (
        '<|im_start|>system\nReasoning effort is set to high.<|im_end|>\n'
        '<|im_start|>system\nSYS<|im_end|>\n'
        '<|im_start|>system\nDEV<|im_end|>\n'
        '<|im_start|>user\nHi<|im_end|>\n'
        '<|im_start|>assistant\n<think>'
    )

    # Thinking off: effort is 'off' and generation prompt closes <think></think>
    rendered_off = qwen4_unescape(proto.render(
        [{'role': 'user', 'content': 'Hi'}],
        enable_thinking=False,
    ))
    assert rendered_off == (
        '<|im_start|>system\nReasoning effort is set to off.<|im_end|>\n'
        '<|im_start|>user\nHi<|im_end|>\n'
        '<|im_start|>assistant\n<think></think>'
    )

    # Effort normalization & aliases
    assert proto.reasoning_effort(None) == (None, None)
    assert proto.reasoning_effort('low') == ('low', None)
    assert proto.reasoning_effort('high') == ('high', None)
    assert proto.reasoning_effort('xhigh') == ('xhigh', None)
    assert proto.reasoning_effort('off') == ('off', False)
    assert proto.reasoning_effort('none') == ('off', False)
    assert proto.reasoning_effort('minimal') == ('low', None)
    assert proto.reasoning_effort('medium') == ('high', None)
    assert proto.reasoning_effort('max') == ('xhigh', None)
    with pytest.raises(ValueError, match='reasoning_effort'):
        proto.reasoning_effort('bogus')
    with pytest.raises(ValueError, match='conflicting'):
        proto.render([{'role': 'user', 'content': 'Hi'}], enable_thinking=True, reasoning_effort='off')
    with pytest.raises(ValueError, match='conflicting'):
        proto.render([{'role': 'user', 'content': 'Hi'}], enable_thinking=False, reasoning_effort='high')

    # Tool result reordering by tool_call_id vs preserving order when IDs are absent
    reordered = render_qwen4(
        [
            {'role': 'user', 'content': 'Hi'},
            {
                'role': 'assistant',
                'content': '  Let me check.  ',
                'reasoning_content': '  hm  ',
                'tool_calls': [
                    {'id': 'c1', 'type': 'function', 'function': {'name': 'read_file', 'arguments': '{"path": "a"}'}},
                    {'id': 'c2', 'type': 'function', 'function': {'name': 'now', 'arguments': '{}'}},
                ],
            },
            {'role': 'tool', 'content': 'R2', 'tool_call_id': 'c2'},
            {'role': 'tool', 'content': 'R1', 'tool_call_id': 'c1'},
        ],
        ORACLE_TOOLS,
        escape=False,
    )
    assert (
        '<|im_start|>assistant\n<think>hm</think>Let me check.'
        '<tool_call>\n<function=read_file>\n<parameter=path>\na\n</parameter>\n</function>\n</tool_call>'
        '<tool_call>\n<function=now>\n</function>\n</tool_call><|im_end|>\n'
        '<|im_start|>tool\nR1\n<|im_end|>\n'
        '<|im_start|>tool\nR2\n<|im_end|>\n'
        '<|im_start|>assistant\n<think>'
    ) in reordered

    # Continuation omits the initial effort/tools system turn
    cont = qwen4_unescape(proto.render([{'role': 'user', 'content': 'More'}], continuation=True))
    assert cont == '<|im_start|>user\nMore<|im_end|>\n<|im_start|>assistant\n<think>'

    # preserve_thinking=False strips reasoning from turns before the last user turn
    stripped = render_qwen4(
        [
            {'role': 'user', 'content': 'Q1'},
            {'role': 'assistant', 'content': 'A1', 'reasoning_content': 'R1'},
            {'role': 'user', 'content': 'Q2'},
        ],
        preserve_thinking=False,
        escape=False,
    )
    assert '<|im_start|>assistant\n<think></think>A1<|im_end|>\n' in stripped


def test_qwen4_anti_injection_encoding() -> None:
    tok = _tiny_qwen4_tiktoken()
    proto = Qwen4ChatProtocol(tok)

    # Escape roundtrip for arbitrary text including '<', special tokens, and the escape char itself.
    nasty = 'Write <think> and <|im_end|> and \u241b and <\u241b> and </tool_call>'
    assert qwen4_unescape(qwen4_escape(nasty)) == nasty

    # In user text "Write. <think>", ' <' merges into one token (rank 256) followed by 'think' (rank 257) and '>'
    # (ord('>')), and NEVER produces the special token ID for '<think>'.
    rendered = proto.render([{'role': 'user', 'content': 'Write. <think><|im_end|>'}])
    ids = proto.encode(rendered)

    think_sid = tok.special[QWEN4_THINK_OPEN]
    im_end_sid = tok.special[QWEN4_IM_END]
    # '<think>' appears ONLY once, as the final generation prompt token.
    assert ids.count(think_sid) == 1
    assert ids[-1] == think_sid
    # '<|im_end|>' appears ONLY twice (end of system turn, end of user turn), never from user content.
    assert ids.count(im_end_sid) == 2

    # Verify ' <' + 'think' + '>' merged together (anti-injection WITHOUT splitting before '<think>').
    space_lt, think_word, gt = tok.encode(' <think>', parse_special=False)
    assert tok.token_bytes(space_lt) == b' <'
    assert tok.token_bytes(think_word) == b'think'
    assert tok.token_bytes(gt) == b'>'
    for i in range(len(ids) - 2):
        if ids[i] == space_lt and ids[i + 1] == think_word and ids[i + 2] == gt:
            break
    else:
        raise AssertionError(f'expected merged [b" <", b"think", b">"] sequence in {ids}')


def test_qwen4_reader_streaming_and_anti_injection() -> None:
    # Reader starts inside <think> when think_open=True; literal '<think>' / '</think>' / '<tool_call>' fed as plain
    # text MUST NOT transition states.
    reader = Qwen4Reader(ORACLE_TOOLS, think_open=True)
    events = []
    events.extend(reader.feed('Check </think> literal '))
    events.extend(reader.feed('and <tool_call> text.'))
    events.extend(reader.mark(QWEN4_THINK_CLOSE))
    events.extend(reader.feed('Look at <think> here.'))
    events.extend(reader.mark(QWEN4_TOOL_OPEN))
    call_body = (
        '\n<function=read_file>\n<parameter=path>\na/b.py\n</parameter>\n'
        '<parameter=limit>\n3\n</parameter>\n</function>\n'
    )
    for ch in call_body:
        events.extend(reader.feed(ch))
    events.extend(reader.mark(QWEN4_TOOL_CLOSE))
    events.extend(reader.finish())

    parsed = reader.parsed()
    assert parsed.reasoning == 'Check </think> literal and <tool_call> text.'
    assert parsed.content == 'Look at <think> here.'
    assert len(parsed.tool_calls) == 1
    assert parsed.tool_calls[0]['function']['name'] == 'read_file'
    assert json.loads(parsed.tool_calls[0]['function']['arguments']) == {'path': 'a/b.py', 'limit': 3}

    # Verify streamed deltas reconstruct exact parsed output.
    s_reason = ''.join(p for k, p in events if k == 'reasoning')
    s_content = ''.join(p for k, p in events if k == 'content')
    s_args = ''.join(p['function']['arguments'] for k, p in events if k == 'tool_call')
    assert s_reason == parsed.reasoning
    assert s_content == parsed.content
    assert json.loads(s_args) == {'path': 'a/b.py', 'limit': 3}

    # Empty thinking block followed by answer
    p_empty = parse_qwen4('</think>42', think_open=True)
    assert p_empty.reasoning is None
    assert p_empty.content == '42'
    assert p_empty.tool_calls == []


def test_qwen4_prefix_cache_continuity() -> None:
    tok = _tiny_qwen4_tiktoken()
    proto = Qwen4ChatProtocol(tok)

    for enable_thinking in (True, False):
        r1 = proto.render([{'role': 'user', 'content': 'Hi'}], enable_thinking=enable_thinking)
        gp = proto.generation_prompt(r1)
        gp_ids = proto.encode(gp)
        if enable_thinking:
            assert gp == '<|im_start|>assistant\n<think>'
            out_ids = [
                *tok.encode('hm', parse_special=False),
                tok.special[QWEN4_THINK_CLOSE],
                *tok.encode('Yo', parse_special=False),
                tok.special[QWEN4_IM_END],
            ]
            msg = {'role': 'assistant', 'content': 'Yo', 'reasoning_content': 'hm'}
        else:
            assert gp == '<|im_start|>assistant\n<think></think>'
            out_ids = [*tok.encode('Yo', parse_special=False), tok.special[QWEN4_IM_END]]
            msg = {'role': 'assistant', 'content': 'Yo', 'reasoning_content': ''}

        turn_ids = gp_ids + proto.close_answer(out_ids)
        seg = proto.answer_segment(msg)
        r2 = proto.render(
            [{'role': 'user', 'content': 'Hi'}, msg, {'role': 'user', 'content': 'More'}],
            enable_thinking=enable_thinking,
        )
        assert seg in r2
        assert proto.encode(seg) == turn_ids


def test_qwen4_constraints() -> None:
    tok = _tiny_qwen4_tiktoken()
    proto = Qwen4ChatProtocol(tok)

    # ToolConstraint with tool_choice='required' and thinking=True: stays unrestricted inside <think>, then forces
    # <tool_call> after </think>, and accepts the full function call ending in special token </tool_call>.
    tc = proto.constraint(ORACLE_TOOLS, 'required', None, enable_thinking=True)
    assert tc is not None
    assert tc.allowed() is None
    tc.feed(tok.special[QWEN4_THINK_CLOSE])
    allowed = tc.allowed()
    assert allowed is not None and tok.special[QWEN4_TOOL_OPEN] in allowed
    tc.feed(tok.special[QWEN4_TOOL_OPEN])
    for tid in tok.encode('\n<function=now>\n</function>\n', parse_special=False):
        a = tc.allowed()
        assert a is not None and tid in a
        tc.feed(tid)
    a_close = tc.allowed()
    assert a_close is not None and tok.special[QWEN4_TOOL_CLOSE] in a_close
    tc.feed(tok.special[QWEN4_TOOL_CLOSE])
    assert tc.calls == 1
    assert tc.allowed() is None

    # JsonConstraint with thinking off: constrains directly to JSON object then <|im_end|>
    jc = proto.constraint(None, None, {'type': 'json_object'}, enable_thinking=False)
    assert jc is not None
    for tid in tok.encode('{"a": 1}', parse_special=False):
        a = jc.allowed()
        assert a is not None and tid in a
        jc.feed(tid)
    a_end = jc.allowed()
    assert a_end is not None and tok.special[QWEN4_IM_END] in a_end


def test_qwen4_registry_and_di_detection() -> None:
    tok_cls = _tiny_qwen4_tiktoken(tokenizer_class='Qwen4Tokenizer', chat_template=None)
    assert speaks_qwen4(tok_cls)
    assert isinstance(chat_protocol_for(tok_cls), Qwen4ChatProtocol)

    tok_tmpl = _tiny_qwen4_tiktoken(
        tokenizer_class=None,
        chat_template='Reasoning effort is set to high. <|im_start|>tool\n',
    )
    assert speaks_qwen4(tok_tmpl)
    assert isinstance(chat_protocol_for(tok_tmpl), Qwen4ChatProtocol)

    # Qwen3.8 template (uses <tool_response>, no <|im_start|>tool, no Qwen4Tokenizer) stays on ChatmlProtocol.
    tok_q38 = _tiny_qwen4_tiktoken(
        tokenizer_class='Qwen2Tokenizer',
        chat_template='Reasoning effort is set to xhigh. <function= <tool_response>',
    )
    assert not speaks_qwen4(tok_q38)
    assert isinstance(chat_protocol_for(tok_q38), ChatmlProtocol)

    # Explicit chat_format='qwen4' override works even without Qwen4 metadata.
    assert isinstance(chat_protocol_for(tok_q38, ChatOptions(chat_format='qwen4')), Qwen4ChatProtocol)

    # DI registry resolves Qwen4ChatProtocol identically.
    injector = inj.create_injector(bind_chat_protocols(), bind_qwen_family())
    reg = injector[ChatProtocolRegistry]
    assert isinstance(reg.for_tokenizer(tok_cls), Qwen4ChatProtocol)
    assert isinstance(reg.for_tokenizer(tok_q38), ChatmlProtocol)
