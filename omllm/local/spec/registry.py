"""
Which draft source drafts with a model's draft head: default table for hand-assembled code (DI uses
`DraftSourceRegistry`).
"""
import typing as ta

from ..core.model import Qwen35
from ..decode.drafts import DraftSource
from ..decode.processors import LogitProcessor
from ..decode.sampling import Sampler
from ..models.inkling.core.dspark.drafter import DsparkDrafter
from ..models.inkling.spec.dspark import DsparkDraftSource
from ..models.mistral.core.mtp import Mistral5MtpHead
from ..models.mistral.spec.mtp import Mistral5MtpDraftSource
from ..models.qwen.core.mtp import MtpHead
from ..models.qwen.spec.mtp import MtpDraftSource
from .dflash.drafter import DFlashDrafter
from .dflash.source import DFlashDraftSource
from .heads import DraftRequest
from .heads import DraftSourceEntry
from .heads import DraftSourceRegistry


##


def make_mtp_draft_source(req: DraftRequest) -> DraftSource:
    return MtpDraftSource(
        model=req.model,
        sampler=req.sampler,
        processor=req.processor,
        k=req.k,
        draft_vocab=req.draft_vocab,
        confidence=req.confidence,
    )


def make_dspark_draft_source(req: DraftRequest) -> DraftSource:
    if req.draft_vocab or req.confidence is not None:
        raise ValueError('a DSpark drafter takes no draft vocabulary or confidence')
    return DsparkDraftSource(
        model=req.model,
        sampler=req.sampler,
        k=req.k,
    )


def make_dflash_draft_source(req: DraftRequest) -> DraftSource:
    if req.draft_vocab or req.confidence is not None:
        raise ValueError('a DFlash drafter takes no draft vocabulary or confidence')
    return DFlashDraftSource(
        model=req.model,
        sampler=req.sampler,
        k=req.k,
    )


def make_mistral5_mtp_draft_source(req: DraftRequest) -> DraftSource:
    return Mistral5MtpDraftSource(
        model=req.model,
        sampler=req.sampler,
        processor=req.processor,
        k=req.k,
        draft_vocab=req.draft_vocab,
        confidence=req.confidence,
    )


DEFAULT_DRAFT_SOURCE_REGISTRY = DraftSourceRegistry((
    DraftSourceEntry(MtpHead, make_mtp_draft_source),
    DraftSourceEntry(Mistral5MtpHead, make_mistral5_mtp_draft_source),
    DraftSourceEntry(DsparkDrafter, make_dspark_draft_source),
    DraftSourceEntry(DFlashDrafter, make_dflash_draft_source),
))


def head_draft_source(
        model: Qwen35,
        *,
        sampler: Sampler,
        processor: LogitProcessor,
        k: int | ta.Sequence[int],
        draft_vocab: int = 0,
        confidence: float | None = None,
) -> DraftSource:
    """
    The draft source over the model's own draft head, for `k` drafts a round (several: the counts a round may stop
    at; for a DSpark drafter one number is every count up to it). What else a head's source takes is its own:
    `draft_vocab` and `confidence` are the MTP head's, and a head that has no use for one refuses it rather than
    ignore it.
    """

    return DEFAULT_DRAFT_SOURCE_REGISTRY.make(DraftRequest(
        model=model,
        sampler=sampler,
        processor=processor,
        k=k,
        draft_vocab=draft_vocab,
        confidence=confidence,
    ))
