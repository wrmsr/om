import typing as ta

from omcore import dataclasses as dc
from omcore import inject as inj
from omcore import lang

from ..tokenizer import Tokenizer
from .policies import PolicyEntry
from .policies import PolicyRegistry
from .policies import policy_uniform
from .recipe import LoadRecipe
from .registry import GgufSourceEntry
from .registry import HfSourceEntry
from .registry import OllamaSourceEntry
from .registry import SourceRegistry
from .registry import UnreadGgufEntry
from .weights import TensorSource


##


@dc.dataclass(frozen=True)
class LoadConfig:
    """
    What to load and how: `model` is an Ollama name, a .gguf / blob path or a Hugging Face checkpoint directory; quant,
    group, policy and quant_search make the recipe (load/recipe.py); cache_dir keeps the finished parameters.
    """

    model: str
    dtype: str | None = None  # default: the backend's (bf16 on accelerators, f32 on cpu)
    quant: str | None = None
    group: int = 64
    policy: str = 'uniform'
    quant_search: bool = True
    cache_dir: str | None = None
    mtp: bool = False


HfSourceEntries = ta.NewType('HfSourceEntries', ta.Sequence[HfSourceEntry])
GgufSourceEntries = ta.NewType('GgufSourceEntries', ta.Sequence[GgufSourceEntry])
UnreadGgufEntries = ta.NewType('UnreadGgufEntries', ta.Sequence[UnreadGgufEntry])
OllamaSourceEntries = ta.NewType('OllamaSourceEntries', ta.Sequence[OllamaSourceEntry])
PolicyEntries = ta.NewType('PolicyEntries', ta.Sequence[PolicyEntry])


@lang.cached_function
def hf_sources_binder() -> inj.ItemsBinderHelper[HfSourceEntry]:
    return inj.items_binder_helper[HfSourceEntry](HfSourceEntries)


@lang.cached_function
def gguf_sources_binder() -> inj.ItemsBinderHelper[GgufSourceEntry]:
    return inj.items_binder_helper[GgufSourceEntry](GgufSourceEntries)


@lang.cached_function
def unread_ggufs_binder() -> inj.ItemsBinderHelper[UnreadGgufEntry]:
    return inj.items_binder_helper[UnreadGgufEntry](UnreadGgufEntries)


@lang.cached_function
def ollama_sources_binder() -> inj.ItemsBinderHelper[OllamaSourceEntry]:
    return inj.items_binder_helper[OllamaSourceEntry](OllamaSourceEntries)


@lang.cached_function
def policies_binder() -> inj.ItemsBinderHelper[PolicyEntry]:
    return inj.items_binder_helper[PolicyEntry](PolicyEntries)


def _source_registry(
        hf_sources: HfSourceEntries,
        gguf_sources: GgufSourceEntries,
        unread_ggufs: UnreadGgufEntries,
        ollama_sources: OllamaSourceEntries,
) -> SourceRegistry:
    return SourceRegistry(
        hf_sources=hf_sources,
        gguf_sources=gguf_sources,
        unread_ggufs=unread_ggufs,
        ollama_sources=ollama_sources,
    )


def _policy_registry(entries: PolicyEntries) -> PolicyRegistry:
    return PolicyRegistry(entries)


def _source(config: LoadConfig, sources: SourceRegistry) -> TensorSource:
    return sources.open(config.model)


def _recipe(config: LoadConfig, policies: PolicyRegistry) -> LoadRecipe:
    return LoadRecipe(
        quant=config.quant,
        group=config.group,
        search=config.quant_search,
        policy=policies.get(config.policy),
    )


def _tokenizer(src: TensorSource) -> Tokenizer:
    return Tokenizer.from_spec(src.tokenizer_spec)


def bind_load(config: LoadConfig) -> inj.Elements:
    return inj.as_elements(
        inj.bind(LoadConfig, to_const=config),
        hf_sources_binder().bind_items_provider(singleton=True),
        gguf_sources_binder().bind_items_provider(singleton=True),
        unread_ggufs_binder().bind_items_provider(singleton=True),
        ollama_sources_binder().bind_items_provider(singleton=True),
        inj.bind(SourceRegistry, to_fn=_source_registry, singleton=True),
        policies_binder().bind_items_provider(singleton=True),
        policies_binder().bind_item_consts(PolicyEntry('uniform', policy_uniform)),
        inj.bind(PolicyRegistry, to_fn=_policy_registry, singleton=True),
        inj.bind(TensorSource, to_fn=_source, singleton=True),
        inj.bind(LoadRecipe, to_fn=_recipe, singleton=True),
        inj.bind(Tokenizer, to_fn=_tokenizer, singleton=True),
    )
