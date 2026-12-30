"""
Constrained decoding for Muse Glimmer 1.5's framed recipient-routed ATEM protocol
(`models/muse/serve/protocols.py`), built on `Acceptor(..., syntax='atem')` and `TokenMasks` in
`constrain/grammar.py`.

A Muse assistant turn opens immediately after `<|start|>assistant` (already in the prompt):

    ' to=' RECIPIENT <|message|> BODY (<|eom|> | <|eot|>)
    (<|start|> 'assistant to=' RECIPIENT <|message|> BODY (<|eom|> | <|eot|>))*

Every message's header is held byte-by-byte to the allowed recipient strings (preserving native multi-byte BPE
tokenization such as `' to'`, `'=self'`, `'=user'`, `'=get'`, `'_weather'`), and `<|message|>` is forbidden inside
free bodies so channel switches always pass through validated headers.

What is held:
- **ATEM tool calls (`MuseToolConstraint`):** when a header names a declared tool `NAME`, its body is held to an
  ATEM `<atem:function_calls>` / `<atem:invoke name="NAME">` / `<atem:parameter name="KEY">VALUE</atem:parameter>`
  block matching that tool's JSON schema (with `type='namespace'` groups expanded to `ns.fn`), followed by `<|eom|>`
  (for another parallel tool call) or `<|eot|>` (or only `<|eot|>` for a named `tool_choice`). `tool_choice='none'`
  forbids tool recipients; `'required'` / a named function allows at most one `'self'` reasoning message (when
  `thinking=True`) before forcing a declared tool call and forbids ending the turn before a call completes.
- **JSON mode (`MuseJsonConstraint`):** at most one `'self'` reasoning message (when `thinking=True`), then one
  `'user'` message whose body is one JSON value matching `schema` (`{}` for `json_object`), then `<|eot|>`.
- **Plain chat (`MusePlainConstraint`):** holds headers to non-tool recipients (`'self'`, `'commentary'`, `'user'`),
  and with `thinking=False` omits `'self'` so reasoning is genuinely suppressed even though Muse's prompt can only
  lower `Reasoning strength` to `8`.
"""
import typing as ta

from omcore import check
from omcore import dataclasses as dc
from omcore import lang

from ....constrain.grammar import Acceptor
from ....constrain.grammar import Constraint
from ....constrain.grammar import State
from ....constrain.grammar import TokenMasks
from ....constrain.grammar import Vocab
from ....constrain.grammar import compiled_calls
from ....constrain.grammar import compiled_json
from ....constrain.grammar import tool_choice_function
from ....tokenizer import Tokenizer


##


_FIRST_HEADER_PREFIX = b' to='
_NEXT_HEADER_PREFIX = b'assistant to='

_NON_TOOL_RECIPIENTS = frozenset({'', 'self', 'user', 'commentary', 'developer'})


def muse_flat_tools(tools: ta.Sequence[dict]) -> list[dict]:
    """Expand Muse `type='namespace'` tool groups into flat function tool dicts (`ns.fn`)."""

    out: list[dict] = []
    for tool in tools:
        if tool.get('type') == 'namespace':
            ns = str(tool.get('name', ''))
            for m in tool.get('tools') or ():
                mfn = m.get('function', m)
                fn = dict(mfn)
                fn['name'] = f'{ns}.{mfn["name"]}'
                out.append({'type': 'function', 'function': fn})
        else:
            out.append(tool)
    return out


@dc.dataclass(frozen=True)
class MuseFrameTokens:
    """Special token ids that frame a Muse Glimmer 1.5 assistant turn."""

    start: int
    message: int
    eom: int
    eot: int
    ends: ta.AbstractSet[int]


class _MuseFrameSets:
    """Reusable per-(vocab, frame tokens) allowed-token sets and memo table."""

    _shared: ta.ClassVar[dict[tuple[int, MuseFrameTokens], _MuseFrameSets]] = {}

    @classmethod
    def of(cls, vocab: Vocab, frames: MuseFrameTokens) -> _MuseFrameSets:
        key = (id(vocab), frames)
        got = cls._shared.get(key)
        if got is None or got.vocab is not vocab:
            if len(cls._shared) >= 8:
                cls._shared.pop(next(iter(cls._shared)))
            got = cls._shared[key] = cls(vocab, frames)
        return got

    def __init__(self, vocab: Vocab, frames: MuseFrameTokens) -> None:
        super().__init__()

        self.vocab = vocab
        everything = frozenset(range(vocab.n))
        self.body = everything - {frames.message}
        self.body_unended = self.body - frames.ends
        self.start = frozenset([frames.start])
        self.message = frozenset([frames.message])
        self.eom = frozenset([frames.eom])
        self.ends = frozenset(frames.ends)
        self.eom_or_ends = frozenset(frames.ends) | {frames.eom}
        self.memo: dict[ta.Any, frozenset[int]] = {}

    def continuing(self, targets: ta.Iterable[bytes], header: bytes) -> frozenset[int]:
        """Non-special tokens that advance `header` toward one of `targets` without overshooting."""

        out: set[int] = set()
        hlen = len(header)
        for tb in targets:
            if not tb.startswith(header):
                continue
            node: dict | None = self.vocab.root
            for c in tb[hlen:]:
                node = check.not_none(node).get(c)
                if node is None:
                    break
                tid = node.get(-1)
                if tid is not None:
                    out.add(tid)
        return frozenset(out)


class _MuseConstraint(Constraint, lang.Abstract):
    """Shared framing state machine for Muse Glimmer 1.5 assistant turns."""

    tok: Tokenizer
    frames: MuseFrameTokens
    max_blank: int

    def _start(self) -> None:
        self.vocab = Vocab.for_tokenizer(self.tok)
        self.sets = _MuseFrameSets.of(self.vocab, self.frames)
        # Generation begins right after `<|start|>assistant` in the prompt.
        self.kind: str = 'header'  # 'header' | 'between' | 'reasoning' | 'content' | 'call'
        self.first_header = True
        self.header = b''
        self.messages = 1
        self.state: State | None = None
        self.blank = 0
        self.done = False
        self.violations = 0

    def clone(self) -> ta.Any:
        c = object.__new__(type(self))
        c.__dict__.update(self.__dict__)
        return c

    def _header_prefix(self) -> bytes:
        return _FIRST_HEADER_PREFIX if self.first_header else _NEXT_HEADER_PREFIX

    def _extract_recipient(self) -> str:
        raw = self.header
        for pref in (_FIRST_HEADER_PREFIX, _NEXT_HEADER_PREFIX):
            if raw.startswith(pref):
                return raw[len(pref):].decode('utf-8', 'replace').strip()
        txt = raw.decode('utf-8', 'replace').strip()
        if 'to=' in txt:
            return txt.rsplit('to=', 1)[-1].strip()
        return ''

    def _header_allowed(self, recipients: tuple[str, ...]) -> frozenset[int]:
        sets = self.sets
        pref = self._header_prefix()
        targets = tuple(pref + r.encode() for r in recipients)
        header = self.header

        key = ('hdr', targets, header)
        got = sets.memo.get(key)
        if got is not None:
            return got

        if not any(t.startswith(header) for t in targets):
            # Only reachable if an unconstrained draft was fed directly; close header cleanly.
            return sets.message

        out = set(sets.continuing(targets, header))
        if header in targets:
            out.add(self.frames.message)
        res = sets.memo[key] = frozenset(out)
        return res

    def feed(self, token_id: int) -> None:
        fr = self.frames

        if self.done:
            return

        if token_id in fr.ends:
            self._leave(token_id)
            self.done = True
            return

        if token_id == fr.eom:
            self._leave(token_id)
            self.kind = 'between'
            self.header = b''
            self.state = None
            return

        if token_id == fr.start:
            self._leave(token_id)
            self.kind = 'header'
            self.first_header = False
            self.header = b''
            self.state = None
            self.messages += 1
            return

        if self.kind == 'header':
            if token_id == fr.message:
                self.blank = 0
                self.kind = self._enter()
            else:
                self.header += self.vocab.bytes[token_id]
            return

        if self.kind == 'between':
            b = self.vocab.bytes[token_id]
            if b.strip():
                self.violations += 1
                self.kind = 'header'
                self.first_header = True
                self.header = b
                self.messages += 1
            return

        if self.state is not None:
            self._body(token_id)

    def _advance(self, acc: Acceptor, token_id: int) -> State:
        st = check.not_none(self.state)
        blank = token_id in self.vocab.ws_tokens and not acc.in_text(st)
        self.blank = self.blank + 1 if blank else 0
        for c in self.vocab.bytes[token_id]:
            st = acc.advance(st, c)
            if not st:
                break
        return st

    def _held(self, acc: Acceptor, masks: TokenMasks) -> frozenset[int]:
        """Acceptor's allowed tokens, rationing consecutive layout whitespace outside text."""

        st = check.not_none(self.state)
        out = masks.allowed(st)
        if self.blank < self.max_blank or acc.in_text(st):
            return out

        key = ('unblank', out)
        got = self.sets.memo.get(key)
        if got is None:
            got = self.sets.memo[key] = out - self.vocab.ws_tokens
        return got

    def _enter(self) -> str:
        raise NotImplementedError

    def _body(self, token_id: int) -> None:
        raise NotImplementedError

    def _leave(self, boundary: int) -> None:
        pass


@dc.dataclass()
class MuseToolConstraint(_MuseConstraint):
    """
    ATEM tool-call constraint for Muse Glimmer 1.5 (`tool_choice` = 'auto' | 'none' | 'required' | named function).
    """

    tok: Tokenizer
    frames: MuseFrameTokens
    tools: ta.Sequence[dict]
    tool_choice: ta.Any = 'auto'
    thinking: bool = True
    max_blank: int = 2

    def __post_init__(self) -> None:
        self._start()

        flat = muse_flat_tools(self.tools)
        only = tool_choice_function(self.tool_choice)
        self.forced = self.tool_choice == 'required' or only is not None
        self.single = only is not None
        self.acc: Acceptor | None = None
        self.masks: TokenMasks | None = None
        self.tool_names: tuple[str, ...] = ()
        if self.tool_choice != 'none':
            self.acc, self.masks = compiled_calls(flat, only, self.vocab, 'atem')
            self.tool_names = tuple(sorted(self.acc.functions))
        self.tool_name_set = frozenset(self.tool_names)
        self.calls = 0

    @property
    def _waiting(self) -> bool:
        return self.forced and self.calls == 0

    def allowed(self) -> frozenset[int] | None:
        sets = self.sets

        if self.done:
            return None

        if self.kind == 'call':
            st = check.not_none(self.state)
            if Acceptor.is_complete(st):
                return sets.ends if self.single else sets.eom_or_ends
            return self._held(check.not_none(self.acc), check.not_none(self.masks))

        if self.single and self.calls:
            return sets.ends

        if self.kind == 'between':
            return sets.start

        if self.kind == 'header':
            recips: tuple[str, ...]
            if self.tool_choice == 'none':
                recips = ('self', 'commentary', 'user') if self.thinking else ('commentary', 'user')
            elif self._waiting:
                recips = ('self', *self.tool_names) if (self.thinking and self.messages == 1) else self.tool_names
            else:
                base = ('self', 'commentary', 'user') if self.thinking else ('commentary', 'user')
                recips = (*base, *self.tool_names)
            return self._header_allowed(recips)

        return sets.body_unended if self._waiting else sets.body

    def _enter(self) -> str:
        recip = self._extract_recipient()
        if recip == 'self':
            return 'reasoning'
        if recip in _NON_TOOL_RECIPIENTS:
            return 'content'
        if self.acc is None or recip not in self.tool_name_set:
            self.violations += 1
            return 'content'
        self.state = self.acc.initial((recip,))
        return 'call'

    def _body(self, token_id: int) -> None:
        acc = check.not_none(self.acc)
        if Acceptor.is_complete(check.not_none(self.state)):
            st: State = frozenset()
        else:
            st = self._advance(acc, token_id)

        if not st:
            self.violations += 1
            self.kind = 'content'
            self.state = None
            return

        self.state = st
        if acc.is_complete(st):
            self.calls += 1


@dc.dataclass()
class MuseJsonConstraint(_MuseConstraint):
    """
    JSON mode (`response_format`: `json_object` / `json_schema`) for Muse Glimmer 1.5: at most one `'self'` reasoning
    message (when `thinking=True`), then one `'user'` message holding one JSON value matching `schema`, then `<|eot|>`.
    """

    tok: Tokenizer
    frames: MuseFrameTokens
    schema: ta.Any = None
    thinking: bool = True
    max_blank: int = 2

    def __post_init__(self) -> None:
        self._start()

        self.acc, self.masks = compiled_json(self.schema if self.schema is not None else {}, self.vocab)

    def allowed(self) -> frozenset[int] | None:
        sets = self.sets

        if self.done:
            return None

        if self.kind == 'between':
            return sets.start

        if self.kind == 'header':
            recips = ('self', 'user') if (self.thinking and self.messages == 1) else ('user',)
            return self._header_allowed(recips)

        if self.state is None:
            return sets.body_unended  # reasoning message must end with <|eom|> or <|start|>

        out = self._held(self.acc, self.masks)
        if self.acc.can_end(self.state):
            key = ('ending', out)
            got = sets.memo.get(key)
            if got is None:
                got = sets.memo[key] = out | sets.ends
            return got
        return out

    def _enter(self) -> str:
        recip = self._extract_recipient()
        if recip == 'self':
            return 'reasoning'
        self.state = self.acc.initial()
        return 'content'

    def _body(self, token_id: int) -> None:
        st = self._advance(self.acc, token_id)
        if not st:
            self.violations += 1
            st = self.acc.initial()
        self.state = st


@dc.dataclass()
class MusePlainConstraint(_MuseConstraint):
    """
    Plain Muse turn (no tools, no JSON `response_format`): constrains headers to valid non-tool recipients (`'self'`,
    `'commentary'`, `'user'`), omitting `'self'` when `thinking=False`.
    """

    tok: Tokenizer
    frames: MuseFrameTokens
    thinking: bool = True
    max_blank: int = 0

    def __post_init__(self) -> None:
        self._start()

    def allowed(self) -> frozenset[int] | None:
        if self.done:
            return None
        if self.kind == 'between':
            return self.sets.start
        if self.kind == 'header':
            recips = ('self', 'commentary', 'user') if self.thinking else ('commentary', 'user')
            return self._header_allowed(recips)
        return self.sets.body

    def _enter(self) -> str:
        return 'reasoning' if self._extract_recipient() == 'self' else 'content'
