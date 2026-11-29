"""
A chat protocol: how a checkpoint's conversations are written and read -- the prompt a list of messages renders to,
where a turn ends, how the generated text divides into reasoning, content and tool calls, and what a grammar may hold
a tool call or a JSON answer to. The serving engine (serving.py) is written against this; a family of checkpoints
supplies one, in its models/*/serve/: Qwen's ChatML formats, Inkling 2's framed messages. Which one a checkpoint
speaks is seen from its tokenizer (registry.py).
"""
import abc
import typing as ta

from omcore import dataclasses as dc
from omcore import lang

from ..tokenizer import Tokenizer


ChatEvent: ta.TypeAlias = tuple[str, ta.Any]  # ('reasoning' | 'content', text) or ('tool_call', OpenAI delta)


##


@dc.dataclass()
class Parsed:
    """A whole answer read: what `ChatProtocol.parse` makes of generated text."""

    content: str
    reasoning: str | None
    tool_calls: list[dict]  # OpenAI shape: {id, type: 'function', function: {name, arguments (JSON string)}}


class ChatReader(lang.Abstract):
    """
    One answer read as it is generated: fed what is decoded -- text (`feed`), and the tokenizer's special tokens each
    as itself (`mark`) -- it hands back deltas: ('reasoning', str), ('content', str), or ('tool_call', dict): a call's
    id and name with empty arguments as soon as the name is known, then pieces of the arguments' JSON text (the
    OpenAI delta shape: clients concatenate them). A reader that finds its markers in text holds back text that may
    be the start of one until it is one or clearly is not.
    """

    @abc.abstractmethod
    def feed(self, text: str) -> list[ChatEvent]:
        raise NotImplementedError

    def mark(self, marker: str) -> list[ChatEvent]:
        """
        One special token, by its text. Where a protocol's framing is special tokens this is what tells a marker from
        text that spells one -- a model writing about its own protocol, a file that quotes it. Default: read as the
        text it decodes to (a reader whose markers are found in text).
        """

        return self.feed(marker)

    @abc.abstractmethod
    def finish(self) -> list[ChatEvent]:
        raise NotImplementedError

    @abc.abstractmethod
    def parsed(self, text: str) -> Parsed:
        """
        The finished answer, whole, after `finish`. `text` is all that was fed, special tokens as the text they decode
        to: what a reader that reads text reads it from, and one that was told its markers has no need of.
        """

        raise NotImplementedError


class ChatProtocol(lang.Abstract):
    @property
    @abc.abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @property
    @abc.abstractmethod
    def eos_ids(self) -> ta.AbstractSet[int]:
        """The tokens that end a turn: generation stops at one, and it is not part of the answer's text."""

        raise NotImplementedError

    @abc.abstractmethod
    def reasoning_effort(self, value: ta.Any) -> tuple[ta.Any, bool | None]:
        """
        A request's `reasoning_effort` as (the level `render` takes or None for the default, whether it settles
        thinking or None). Raises ValueError for a value the protocol has no reading of.
        """

        raise NotImplementedError

    # prompts

    @abc.abstractmethod
    def render(
            self,
            messages: ta.Sequence[dict],
            tools: ta.Sequence[dict] | None = None,
            *,
            enable_thinking: bool = True,
            reasoning_effort: ta.Any = None,
            continuation: bool = False,
    ) -> str:
        """
        The prompt for an OpenAI-style message list (roles system / user / assistant / tool), up to where the model
        answers. `continuation`: the messages go on a conversation already rendered -- no preamble of the
        conversation's own (the reasoning-effort instruction, the tools) is written again.

        The text is the protocol's own form of a prompt, for `encode` to turn into ids: a protocol may write what a
        message says escaped, so that nothing a message says reads as the protocol's framing.
        """

        raise NotImplementedError

    @abc.abstractmethod
    def encode(self, text: str) -> list[int]:
        """The ids of a rendered prompt, or of a stretch of one cut where its turns meet."""

        raise NotImplementedError

    @abc.abstractmethod
    def generation_prompt(self, rendered: str) -> str:
        """The tail of a rendered prompt that already belongs to the answer's turn (its opening), '' when none does."""

        raise NotImplementedError

    @abc.abstractmethod
    def answer_prefix(self, *, enable_thinking: bool = True) -> str:
        """What of the answer the prompt has written already, so the generation continues it ('' for nothing)."""

        raise NotImplementedError

    # answers

    @abc.abstractmethod
    def reader(self, tools: ta.Sequence[dict] | None = None, *, enable_thinking: bool = True) -> ChatReader:
        raise NotImplementedError

    @abc.abstractmethod
    def parse(self, text: str, tools: ta.Sequence[dict] | None = None, *, enable_thinking: bool = True) -> Parsed:
        """
        A finished answer's text (the end-of-turn token not in it) as reasoning, content and tool calls. A reading of
        text, in which whatever spells a marker is one; the engine reads an answer's tokens (`reader`).
        """

        raise NotImplementedError

    @abc.abstractmethod
    def constraint(
            self,
            tools: ta.Sequence[dict] | None,
            tool_choice: ta.Any,
            response_format: ta.Any,
            *,
            enable_thinking: bool = True,
    ) -> ta.Any:
        """
        The grammar a request's answer is decoded under (a constrain.grammar constraint), or None: tool calls held to
        the declared schemas and `tool_choice`, or the content to a JSON value (`response_format`).
        """

        raise NotImplementedError

    @abc.abstractmethod
    def check(self, tools: ta.Sequence[dict] | None, tool_choice: ta.Any, response_format: ta.Any) -> None:
        """
        Raises ValueError for what the protocol cannot hold a generation to (a forced call, JSON mode, where it has
        no grammar for them): asked before a request is queued, so the client is told rather than served without it.
        """

        raise NotImplementedError

    # the conversation continued: what keeps a later request's ids an extension of this one's

    @abc.abstractmethod
    def answer_segment(self, msg: dict) -> str:
        """How an assistant message renders when it comes back in a later request's history, whole."""

        raise NotImplementedError

    @abc.abstractmethod
    def close_answer(self, out_ids: ta.Sequence[int]) -> list[int]:
        """A generated answer's ids, ended as a turn is ended inside a rendered conversation."""

        raise NotImplementedError

    @abc.abstractmethod
    def describe(self) -> dict[str, ta.Any]:
        """How requests are rendered, for the log and /health."""

        raise NotImplementedError


##


@dc.dataclass(frozen=True)
class ChatOptions:
    """
    What a server says about how conversations are rendered. `reasoning_effort` is every protocol's (the effort of a
    request that names none); the rest are ChatML's (models/qwen/serve/chatml.py).
    """

    reasoning_effort: ta.Any = None
    chat_format: ta.Any = None  # a family's chat format or its name (e.g. one of CHAT_FORMAT_NAMES)
    open_think: bool | None = None
    preserve_thinking: bool = True


@dc.dataclass(frozen=True)
class ChatProtocolFamily:
    """
    One chat-protocol family: `speaks(tok)` detects it from a tokenizer; `make(tok, options)` builds its
    `ChatProtocol`. `priority` orders detection (higher first; fallbacks use a negative value). `format_names` and
    `handles_format` claim explicit `ChatOptions.chat_format` overrides.
    """

    name: str
    speaks: ta.Callable[[Tokenizer], bool]
    make: ta.Callable[[Tokenizer, ChatOptions], ChatProtocol]
    format_names: tuple[str, ...] = ()
    priority: int = 0
    handles_format: ta.Callable[[ta.Any], bool] | None = None

    def claims_format(self, fmt: ta.Any) -> bool:
        if isinstance(fmt, str) and fmt in self.format_names:
            return True
        return self.handles_format is not None and self.handles_format(fmt)


class ChatProtocolRegistry:
    """Resolves a tokenizer and `ChatOptions` to a `ChatProtocol` from registered `ChatProtocolFamily` entries."""

    def __init__(self, families: ta.Iterable[ChatProtocolFamily]) -> None:
        super().__init__()

        by_name: dict[str, ChatProtocolFamily] = {}
        for fam in families:
            prev = by_name.get(fam.name)
            if prev is not None and prev != fam:
                raise ValueError(f'conflicting chat protocol families named {fam.name!r}')
            by_name[fam.name] = fam
        self._families: tuple[ChatProtocolFamily, ...] = tuple(
            sorted(by_name.values(), key=lambda f: (-f.priority, f.name)),
        )

    @property
    def families(self) -> tuple[ChatProtocolFamily, ...]:
        return self._families

    def format_names(self) -> tuple[str, ...]:
        return tuple(sorted({n for f in self._families for n in f.format_names}))

    def for_tokenizer(self, tok: Tokenizer, options: ChatOptions | None = None) -> ChatProtocol:
        options = options if options is not None else ChatOptions()

        if options.chat_format is not None:
            for family in self._families:
                if family.claims_format(options.chat_format):
                    return family.make(tok, options)
            raise ValueError(f'no chat protocol family handles chat_format {options.chat_format!r}')

        for family in self._families:
            if family.speaks(tok):
                return family.make(tok, options)

        raise ValueError('no chat protocol for this tokenizer')
