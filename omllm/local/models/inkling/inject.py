"""
Injector bindings for the Inkling 2 model family (`inkling2_loop`): architecture, HF and GGUF weight sources, unread
GGUF diagnostics, framed chat protocol, DSpark draft source, and Inkling 2 ops extensions.
"""
from omcore import inject as inj

from ...arch.base import ArchitectureEntry
from ...arch.inject import architecture_entries_binder
from ...backends.inject import OpsExtensionEntry
from ...backends.inject import ops_extensions_binder
from ...decode.drafts import DraftSource
from ...load.inject import gguf_sources_binder
from ...load.inject import hf_sources_binder
from ...load.inject import unread_ggufs_binder
from ...load.registry import GgufSourceEntry
from ...load.registry import HfSourceEntry
from ...load.registry import UnreadGgufEntry
from ...serve.inject import chat_protocol_families_binder
from ...spec.heads import DraftRequest
from ...spec.heads import DraftSourceEntry
from ...spec.inject import draft_source_entries_binder
from .arch.inkling2 import Inkling2Architecture
from .core.config import Inkling2Config
from .core.dspark.drafter import DsparkDrafter
from .load.checkpoints import INKLING2_HF_MODEL_TYPES
from .load.checkpoints import Inkling2HFSource
from .load.ggufs import INKLING2_GGUF_ARCHITECTURE
from .load.ggufs import Inkling2GgufSource
from .ops.base import Inkling2Ops
from .ops.torch import TorchInkling2Ops
from .serve.protocols import INKLING2_CHAT_FAMILY
from .spec.dspark import DsparkDraftSource


##


def _make_dspark_draft_source(req: DraftRequest) -> DraftSource:
    if req.draft_vocab or req.confidence is not None:
        raise ValueError('a DSpark drafter takes no draft vocabulary or confidence')
    return DsparkDraftSource(
        model=req.model,
        sampler=req.sampler,
        k=req.k,
    )


def bind_inkling_family() -> inj.Elements:
    """Contributes all Inkling 2 family implementations to the engine's multibinding registries."""

    return inj.as_elements(
        architecture_entries_binder().bind_item_consts(
            ArchitectureEntry(Inkling2Config, Inkling2Architecture),
        ),
        hf_sources_binder().bind_item_consts(
            HfSourceEntry(factory=Inkling2HFSource, model_types=INKLING2_HF_MODEL_TYPES),
        ),
        gguf_sources_binder().bind_item_consts(
            GgufSourceEntry(INKLING2_GGUF_ARCHITECTURE, Inkling2GgufSource),
        ),
        unread_ggufs_binder().bind_item_consts(
            UnreadGgufEntry(
                'inkling2',
                "Inkling 2 in Unsloth's earlier layout, which is not read: take the file in llama.cpp's layout "
                f'(general.architecture {INKLING2_GGUF_ARCHITECTURE}), which holds the same tensors',
            ),
            UnreadGgufEntry(
                'dflash',
                "a draft model's GGUF, which is not read: Inkling 2's draft model is read from the Hugging Face "
                'checkpoint (its mtp.safetensors)',
            ),
        ),
        chat_protocol_families_binder().bind_item_consts(
            INKLING2_CHAT_FAMILY,
        ),
        draft_source_entries_binder().bind_item_consts(
            DraftSourceEntry(DsparkDrafter, _make_dspark_draft_source),
        ),
        ops_extensions_binder().bind_item_consts(
            OpsExtensionEntry(Inkling2Ops, TorchInkling2Ops),
        ),
    )
