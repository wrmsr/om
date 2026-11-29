import typing as ta

from omcore import dataclasses as dc
from omcore import inject as inj
from omcore import lang

from ..decode.runners import GenerationRunner
from ..prefix.cache import PrefixCache
from ..tokenizer import Tokenizer
from .protocols import ChatOptions
from .protocols import ChatProtocol
from .protocols import ChatProtocolFamily
from .protocols import ChatProtocolRegistry
from .serving import Engine
from .serving import SamplingDefaults


##


ChatProtocolFamilies = ta.NewType('ChatProtocolFamilies', ta.Sequence[ChatProtocolFamily])


@lang.cached_function
def chat_protocol_families_binder() -> inj.ItemsBinderHelper[ChatProtocolFamily]:
    return inj.items_binder_helper[ChatProtocolFamily](ChatProtocolFamilies)


def _protocol_registry(families: ChatProtocolFamilies) -> ChatProtocolRegistry:
    return ChatProtocolRegistry(families)


def bind_chat_protocols() -> inj.Elements:
    """Binds `ChatProtocolRegistry` over the contributed `ChatProtocolFamily` entries (used by generate and serve)."""

    return inj.as_elements(
        chat_protocol_families_binder().bind_items_provider(singleton=True),
        inj.bind(ChatProtocolRegistry, to_fn=_protocol_registry, singleton=True),
    )


@dc.dataclass(frozen=True)
class ServeConfig:
    defaults: SamplingDefaults = dc.field(default_factory=SamplingDefaults)
    enable_thinking: bool = True
    preserve_thinking: bool = True
    reasoning_effort: ta.Any = None  # a level of the chat protocol's; None: its default, where it takes one
    open_think: bool | None = None  # the generation prompt opens the reasoning block; None: as the chat format has it
    chat_format: str | None = None  # one of registry.CHAT_FORMAT_NAMES; None: the checkpoint's own, by its template
    max_queue: int = 4
    model_name: str = 'local'


def _chat_options(config: ServeConfig) -> ChatOptions:
    return ChatOptions(
        reasoning_effort=config.reasoning_effort,
        chat_format=config.chat_format,
        open_think=config.open_think,
        preserve_thinking=config.preserve_thinking,
    )


def _protocol(
        registry: ChatProtocolRegistry,
        tok: Tokenizer,
        options: ChatOptions,
) -> ChatProtocol:
    return registry.for_tokenizer(tok, options)


def _engine(
        runner: GenerationRunner,
        tok: Tokenizer,
        protocol: ChatProtocol,
        config: ServeConfig,
        prefix_cache: PrefixCache | None = None,  # bound when prefix caching is on (prefix/inject.py): for its stats
) -> Engine:
    return Engine(
        runner,
        tok,
        prefix_cache=prefix_cache,
        defaults=config.defaults,
        enable_thinking=config.enable_thinking,
        protocol=protocol,
        max_queue=config.max_queue,
        model_name=config.model_name,
    )


def bind_serve(config: ServeConfig) -> inj.Elements:
    return inj.as_elements(
        inj.bind(ServeConfig, to_const=config),
        inj.bind(ChatOptions, to_fn=_chat_options, singleton=True),
        inj.bind(ChatProtocol, to_fn=_protocol, singleton=True),
        inj.bind(Engine, to_fn=_engine, singleton=True),
    )
