import typing as ta

from omcore import dataclasses as dc
from omcore import inject as inj
from omcore import lang

from ..core.model import Qwen35
from ..decode.drafts import DraftSource
from ..decode.drafts import NullDraftSource
from ..decode.inject import GENERATION_SCOPE
from ..decode.processors import LogitProcessor
from ..decode.sampling import Sampler
from ..ops.base import Ops
from .heads import DraftRequest
from .heads import DraftSourceEntry
from .heads import DraftSourceRegistry
from .lookup import LookupDraftSource


##


DraftSourceEntries = ta.NewType('DraftSourceEntries', ta.Sequence[DraftSourceEntry])


@lang.cached_function
def draft_source_entries_binder() -> inj.ItemsBinderHelper[DraftSourceEntry]:
    return inj.items_binder_helper[DraftSourceEntry](DraftSourceEntries)


def _draft_source_registry(entries: DraftSourceEntries) -> DraftSourceRegistry:
    return DraftSourceRegistry(entries)


@dc.dataclass(frozen=True)
class SpecConfig:
    """
    Speculative decoding with the model's draft head (spec/heads.py): k drafts a round (0 = off). With `lengths` a
    round drafts one of those counts, and `k` is the largest of them. For the MTP head, drafts are over the first
    draft_vocab ids, and a round drafts to the shortest count and on to the next ones while the head's confidence in
    its drafts holds at `confidence` (None: MtpDraftSource's default); a DSpark drafter takes neither.
    """

    k: int = 0
    draft_vocab: int = 0
    lengths: tuple[int, ...] = ()
    confidence: float | None = None


def _mtp(
        registry: DraftSourceRegistry,
        model: Qwen35,
        sampler: Sampler,
        processor: LogitProcessor,
        config: SpecConfig,
) -> DraftSource:
    return registry.make(DraftRequest(
        model=model,
        sampler=sampler,
        processor=processor,
        k=config.lengths or config.k,
        draft_vocab=config.draft_vocab,
        confidence=config.confidence,
    ))


def bind_spec(config: SpecConfig, drafts: inj.WrapperBinderHelper) -> inj.Elements:
    """
    The base of the draft-source chain `drafts` (built by the composition root, which binds DraftSource to its top):
    the model's draft head when speculating, else no drafts. Draft sources that fall back to it -- prompt lookup -- are
    pushed on after this.
    """

    return inj.as_elements(
        draft_source_entries_binder().bind_items_provider(singleton=True),
        inj.bind(DraftSourceRegistry, to_fn=_draft_source_registry, singleton=True),
        inj.bind(SpecConfig, to_const=config),
        drafts.push_bind(to_fn=_mtp, in_=GENERATION_SCOPE) if config.k else
        drafts.push_bind(to_ctor=NullDraftSource, in_=GENERATION_SCOPE),
    )


@dc.dataclass(frozen=True)
class LookupConfig:
    """Prompt-lookup drafting: match the last `ngram` tokens against the context; `k` drafts (at least the head's)."""

    ngram: int = 3
    k: int = 3


def _lookup(wrapped: DraftSource, ops: Ops, model: Qwen35, config: LookupConfig) -> DraftSource:
    return LookupDraftSource(
        ops,
        vocab_size=model.cfg.vocab_size,
        wrapped=wrapped,
        ngram=config.ngram,
        k=config.k,
    )


def bind_lookup(config: LookupConfig, drafts: inj.WrapperBinderHelper) -> inj.Elements:
    """Prompt lookup on top of the draft-source chain `drafts`: it drafts when the context repeats, else asks below."""

    return inj.as_elements(
        inj.bind(LookupConfig, to_const=config),
        drafts.push_bind(to_fn=_lookup, in_=GENERATION_SCOPE),
    )
