"""
Constrained decoding for Mistral Tekken v15's special-token protocol (`models/mistral/serve/protocols.py`), built on
`Acceptor` and `TokenMasks` in `constrain/grammar.py`.

A Mistral Tekken v15 assistant turn has the grammar:

    ([THINK] <reasoning text> [/THINK])?
    (
      <plain text>*
      ([TOOL_CALLS] <declared_name> [ARGS] <schema_json>)*
    )
    </s>

Because `[THINK]`, `[/THINK]`, `[TOOL_CALLS]`, `[ARGS]`, and `</s>` are dedicated special tokens in Tekken v15's
reserved slots (`0..999`), all framing transitions are tracked strictly by token ID (never matched in plain text),
while each tool's `<declared_name>` is held byte-by-byte to declared function names and each tool's `[ARGS]` body is
held directly to that function's parameter JSON schema via `compiled_json`.

What is held:
- **Tool calls (`MistralToolConstraint`):**
  - `'auto'`: allows optional reasoning, free content, and zero or more `[TOOL_CALLS]<name>[ARGS]<json>` calls whose
    names and JSON arguments strictly match the declared tools and parameter schemas.
  - `'none'`: forbids `[TOOL_CALLS]` (and `[ARGS]` / `[CALL_ID]`) anywhere in the turn.
  - `'required'` / named function `{'type': 'function', 'function': {'name': ...}}`: allows at most one
    `[THINK]...[/THINK]` block (when `thinking=True`), then forces `[TOOL_CALLS]`, holds the tool name and JSON
    arguments to the declared tool(s) (or the single named tool), and forbids ending the turn before a complete valid
    call has been emitted. For a named function, the turn closes immediately with `</s>` once that call completes; for
    `'required'`, parallel `[TOOL_CALLS]` remain allowed after the first call completes.
- **JSON mode (`MistralJsonConstraint`):** allows at most one `[THINK]...[/THINK]` block (when `thinking=True`),
  then holds the answer strictly to one JSON value matching `schema` (`{}` for `json_object`), then `</s>`.
- **Plain chat (`MistralPlainConstraint`):** forbids undeclared `[TOOL_CALLS]` / stray control tokens, and when
  `thinking=False` forbids `[THINK]` / `[/THINK]` so thinking is genuinely suppressed even though Mistral 5 Nano's
  unconstrained distribution opens `[THINK]` with ~99.99% probability.

Layout whitespace outside JSON strings is rationed (`max_blank=2`) so a model whose markdown fence or commentary was
masked out cannot loop on whitespace tokens.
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
from ....constrain.grammar import compiled_json
from ....constrain.grammar import tool_choice_function
from ....tokenizer import Tokenizer


##


@dc.dataclass(frozen=True)
class MistralFrameTokens:
    """Special token IDs that frame a Mistral Tekken v15 assistant turn."""

    think: int
    think_end: int
    tool_calls: int
    args: int
    ends: ta.AbstractSet[int]


class _MistralFrameSets:
    """Reusable per-(vocab, frame tokens) allowed-token sets and memo table."""

    _shared: ta.ClassVar[dict[tuple[int, MistralFrameTokens], _MistralFrameSets]] = {}

    @classmethod
    def of(cls, vocab: Vocab, frames: MistralFrameTokens) -> _MistralFrameSets:
        key = (id(vocab), frames)
        got = cls._shared.get(key)
        if got is None or got.vocab is not vocab:
            if len(cls._shared) >= 8:
                cls._shared.pop(next(iter(cls._shared)))
            got = cls._shared[key] = cls(vocab, frames)
        return got

    def __init__(self, vocab: Vocab, frames: MistralFrameTokens) -> None:
        super().__init__()

        self.vocab = vocab
        self.frames = frames
        special_ids = frozenset(vocab.tok.special_ids)
        text_only = frozenset(i for i in range(vocab.n) if i not in special_ids)

        self.only_think = frozenset([frames.think])
        self.only_tool_calls = frozenset([frames.tool_calls])
        self.only_args = frozenset([frames.args])
        self.only_ends = frozenset(frames.ends)
        self.tool_calls_or_ends = self.only_tool_calls | self.only_ends
        self.think_or_tool_calls = self.only_think | self.only_tool_calls

        self.think_body = text_only | frozenset([frames.think_end])
        self.free_no_calls = text_only | self.only_ends
        self.free_with_calls = self.free_no_calls | self.only_tool_calls
        self.start_none_think = self.free_no_calls | self.only_think
        self.start_auto_think = self.free_with_calls | self.only_think

        self.memo: dict[ta.Any, frozenset[int]] = {}

    def continuing(self, names: ta.Iterable[bytes], prefix: bytes) -> frozenset[int]:
        """All non-special tokens that advance `prefix` toward one of `names` without overshooting."""

        out: set[int] = set()
        for nb in names:
            if not nb.startswith(prefix):
                continue
            node: dict | None = self.vocab.root
            for c in nb[len(prefix):]:
                node = check.not_none(node).get(c)
                if node is None:
                    break
                tid = node.get(-1)
                if tid is not None:
                    out.add(tid)
        return frozenset(out)

    def union_cached(self, tag: str, base: frozenset[int], extra: frozenset[int]) -> frozenset[int]:
        """Cached set union so `MaskCache` reuses the same GPU mask tensor across steps."""

        key = (tag, base, extra)
        got = self.memo.get(key)
        if got is None:
            got = self.memo[key] = base | extra
        return got

    def unblank(self, base: frozenset[int]) -> frozenset[int]:
        key = ('unblank', base)
        got = self.memo.get(key)
        if got is None:
            got = self.memo[key] = base - self.vocab.ws_tokens
        return got


class _MistralBaseConstraint(Constraint, lang.Abstract):
    """Shared state and JSON-body helpers for Mistral Tekken v15 constraints."""

    tok: Tokenizer
    frames: MistralFrameTokens
    max_blank: int

    def _start(self) -> None:
        self.vocab = Vocab.for_tokenizer(self.tok)
        self.sets = _MistralFrameSets.of(self.vocab, self.frames)
        self.done = False
        self.blank = 0
        self.violations = 0

    def clone(self) -> ta.Any:
        c = object.__new__(type(self))
        c.__dict__.update(self.__dict__)
        return c

    def _advance_json(self, acc: Acceptor, state: State, token_id: int) -> State:
        blank = token_id in self.vocab.ws_tokens and not acc.in_text(state)
        self.blank = self.blank + 1 if blank else 0
        st = state
        for c in self.vocab.bytes[token_id]:
            st = acc.advance(st, c)
            if not st:
                break
        return st

    def _held_json(self, acc: Acceptor, masks: TokenMasks, state: State) -> frozenset[int]:
        out = masks.allowed(state)
        if self.blank < self.max_blank or acc.in_text(state):
            return out
        return self.sets.unblank(out)


def _tool_arg_schemas(tools: ta.Sequence[dict], only: str | None) -> dict[str, ta.Any]:
    out: dict[str, ta.Any] = {}
    for t in tools:
        fn = t.get('function', t)
        name = str(fn.get('name') or '')
        if not name:
            continue
        if only is not None and name != only:
            continue
        params = fn.get('parameters')
        if not isinstance(params, dict):
            params = {'type': 'object', 'properties': {}}
        out[name] = params
    if not out:
        why = f' (tool_choice {only!r} not declared)' if only else ''
        raise ValueError('no tools to constrain to' + why)
    return out


@dc.dataclass()
class MistralToolConstraint(_MistralBaseConstraint):
    """
    Tool-call grammar constraint for Mistral Tekken v15 (`[TOOL_CALLS]<name>[ARGS]<json>`), supporting `'auto'`,
    `'none'`, `'required'`, and named function `tool_choice`, plus optional `[THINK]...[/THINK]` reasoning.
    """

    tok: Tokenizer
    frames: MistralFrameTokens
    tools: ta.Sequence[dict]
    tool_choice: ta.Any = 'auto'
    thinking: bool = True
    max_blank: int = 2

    def __post_init__(self) -> None:
        self._start()

        only = tool_choice_function(self.tool_choice)
        self.forced = self.tool_choice == 'required' or only is not None
        self.single = only is not None

        self.names: dict[bytes, str] = {}
        self._arg_grammars: dict[str, tuple[Acceptor, TokenMasks]] = {}
        if self.tool_choice != 'none':
            schemas = _tool_arg_schemas(self.tools, only)
            for name in sorted(schemas):
                self.names[name.encode('utf-8')] = name
                self._arg_grammars[name] = compiled_json(schemas[name], self.vocab)
        self.names_key = tuple(self.names)

        # 'start' | 'think' | 'after_think' | 'content' | 'call_name' | 'call_args'
        self.mode: str = 'start'
        self.name_buf: bytes = b''
        self.acc: Acceptor | None = None
        self.masks: TokenMasks | None = None
        self.state: State | None = None
        self.calls: int = 0

    def allowed(self) -> frozenset[int] | None:
        if self.done:
            return None

        sets = self.sets

        if self.mode == 'start':
            if self.tool_choice == 'none':
                return sets.start_none_think if self.thinking else sets.free_no_calls
            if self.forced:
                return sets.think_or_tool_calls if self.thinking else sets.only_tool_calls
            return sets.start_auto_think if self.thinking else sets.free_with_calls

        if self.mode == 'think':
            return sets.think_body

        if self.mode == 'after_think':
            if self.tool_choice == 'none':
                return sets.free_no_calls
            if self.forced and self.calls == 0:
                return sets.only_tool_calls
            return sets.free_with_calls

        if self.mode == 'content':
            return sets.free_no_calls if self.tool_choice == 'none' else sets.free_with_calls

        if self.mode == 'call_name':
            return self._call_name_set()

        if self.mode == 'call_args':
            acc = check.not_none(self.acc)
            masks = check.not_none(self.masks)
            st = check.not_none(self.state)
            out = self._held_json(acc, masks, st)
            if acc.can_end(st):
                extra = sets.only_ends if self.single else sets.tool_calls_or_ends
                return sets.union_cached('args_end', out, extra)
            return out

        return None

    def _call_name_set(self) -> frozenset[int]:
        sets = self.sets
        buf = self.name_buf
        key = ('call_name', self.names_key, buf)
        got = sets.memo.get(key)
        if got is not None:
            return got

        out = set(sets.continuing(self.names, buf))
        if buf in self.names:
            out.add(self.frames.args)
        if not out:
            # Unconstrained draft wandered off declared names; offer `[ARGS]` so recovery stays non-empty.
            out.add(self.frames.args)
        res = sets.memo[key] = frozenset(out)
        return res

    def feed(self, token_id: int) -> None:
        if self.done:
            return

        fr = self.frames
        if token_id in fr.ends:
            if self.mode == 'call_args' and self.acc is not None and self.state is not None:
                if self.acc.can_end(self.state):
                    self.calls += 1
                else:
                    self.violations += 1
            self.done = True
            return

        if self.mode == 'start':
            if token_id == fr.think and self.thinking:
                self.mode = 'think'
                return
            if token_id == fr.tool_calls and self.tool_choice != 'none':
                self.mode = 'call_name'
                self.name_buf = b''
                return
            if self.forced:
                self.violations += 1
            self.mode = 'content'
            return

        if self.mode == 'think':
            if token_id == fr.think_end:
                self.mode = 'after_think'
            return

        if self.mode in ('after_think', 'content'):
            if token_id == fr.tool_calls and self.tool_choice != 'none':
                self.mode = 'call_name'
                self.name_buf = b''
                return
            self.mode = 'content'
            return

        if self.mode == 'call_name':
            if token_id == fr.args:
                name = self.names.get(self.name_buf)
                if name is None:
                    self.violations += 1
                    self.mode = 'content'
                    self.name_buf = b''
                    return
                acc, masks = self._arg_grammars[name]
                self.acc = acc
                self.masks = masks
                self.state = acc.initial()
                self.blank = 0
                self.mode = 'call_args'
                return

            nb = self.name_buf + self.vocab.bytes[token_id]
            if any(k.startswith(nb) for k in self.names):
                self.name_buf = nb
            else:
                self.violations += 1
                self.mode = 'content'
                self.name_buf = b''
            return

        if self.mode == 'call_args':
            acc = check.not_none(self.acc)
            st = check.not_none(self.state)
            if token_id == fr.tool_calls and acc.can_end(st) and not self.single:
                self.calls += 1
                self.acc = None
                self.masks = None
                self.state = None
                self.name_buf = b''
                self.mode = 'call_name'
                return

            nst = self._advance_json(acc, st, token_id)
            if not nst:
                self.violations += 1
                self.acc = None
                self.masks = None
                self.state = None
                self.mode = 'content'
                return
            self.state = nst


@dc.dataclass()
class MistralJsonConstraint(_MistralBaseConstraint):
    """
    JSON mode (`response_format`) for Mistral Tekken v15: optional `[THINK]...[/THINK]` block (when `thinking=True`),
    followed by one JSON value matching `schema` (`{}` for `json_object`), then `</s>`.
    """

    tok: Tokenizer
    frames: MistralFrameTokens
    schema: ta.Any = None
    thinking: bool = True
    max_blank: int = 2

    def __post_init__(self) -> None:
        self._start()

        self.acc, self.masks = compiled_json(self.schema if self.schema is not None else {}, self.vocab)
        # 'start' | 'think' | 'json'
        self.mode: str = 'start'
        self.state: State | None = None

    def allowed(self) -> frozenset[int] | None:
        if self.done:
            return None

        sets = self.sets

        if self.mode == 'start':
            init = self.masks.allowed(self.acc.initial())
            if self.thinking:
                return sets.union_cached('json_start', init, sets.only_think)
            return init

        if self.mode == 'think':
            return sets.think_body

        st = self.state if self.state is not None else self.acc.initial()
        out = self._held_json(self.acc, self.masks, st)
        if self.acc.can_end(st):
            return sets.union_cached('json_end', out, sets.only_ends)
        return out

    def feed(self, token_id: int) -> None:
        if self.done:
            return

        fr = self.frames
        if token_id in fr.ends:
            self.done = True
            return

        if self.mode == 'start':
            if token_id == fr.think and self.thinking:
                self.mode = 'think'
                return
            self.mode = 'json'
            self.state = self.acc.initial()
            self.blank = 0

        elif self.mode == 'think':
            if token_id == fr.think_end:
                self.mode = 'json'
                self.state = self.acc.initial()
                self.blank = 0
            return

        st = self.state if self.state is not None else self.acc.initial()
        nst = self._advance_json(self.acc, st, token_id)
        if not nst:
            self.violations += 1
            nst = self.acc.initial()
        self.state = nst


@dc.dataclass()
class MistralPlainConstraint(_MistralBaseConstraint):
    """
    Plain chat constraint for Mistral Tekken v15 (no tools, no JSON response_format): forbids undeclared
    `[TOOL_CALLS]` / stray control tokens, and when `thinking=False` forbids `[THINK]` / `[/THINK]` so thinking is
    genuinely disabled.
    """

    tok: Tokenizer
    frames: MistralFrameTokens
    thinking: bool = True
    max_blank: int = 0

    def __post_init__(self) -> None:
        self._start()

        # 'start' | 'think' | 'content'
        self.mode: str = 'start'

    def allowed(self) -> frozenset[int] | None:
        if self.done:
            return None

        sets = self.sets
        if self.mode == 'start':
            return sets.start_none_think if self.thinking else sets.free_no_calls
        if self.mode == 'think':
            return sets.think_body
        return sets.free_no_calls

    def feed(self, token_id: int) -> None:
        if self.done:
            return

        fr = self.frames
        if token_id in fr.ends:
            self.done = True
            return

        if self.mode == 'start':
            self.mode = 'think' if (token_id == fr.think and self.thinking) else 'content'
            return

        if self.mode == 'think' and token_id == fr.think_end:
            self.mode = 'content'
