"""
Injector bindings for the Qwen model family (Qwen3.5/3.6/3.8 dense and Qwen3.8-Flash-Next `qwen4_exp`):
architectures, weight sources, precision policy, ChatML chat protocol, MTP draft source, and Qwen ops extensions.
"""
from omcore import inject as inj

from ...arch.base import ArchitectureEntry
from ...arch.inject import architecture_entries_binder
from ...backends.inject import OpsExtensionEntry
from ...backends.inject import ops_extensions_binder
from ...decode.drafts import DraftSource
from ...load.inject import gguf_sources_binder
from ...load.inject import hf_sources_binder
from ...load.inject import ollama_sources_binder
from ...load.inject import policies_binder
from ...load.policies import PolicyEntry
from ...load.policies import policy_km
from ...load.registry import GgufSourceEntry
from ...load.registry import HfSourceEntry
from ...load.registry import OllamaSourceEntry
from ...serve.inject import chat_protocol_families_binder
from ...spec.heads import DraftRequest
from ...spec.heads import DraftSourceEntry
from ...spec.inject import draft_source_entries_binder
from .arch.qwen4exp import Qwen4ExpArchitecture
from .arch.qwen35 import Qwen35Architecture
from .core.config import Qwen4ExpConfig
from .core.config import Qwen35Config
from .core.mtp import MtpHead
from .load.sources import GGUFSource
from .load.sources import HFSource
from .load.sources import OllamaTensorSource
from .ops.base import QwenOps
from .ops.mlx import MlxQwenOps
from .ops.torch import TorchQwenOps
from .serve.chatml import CHATML_FAMILY
from .serve.qwen4 import QWEN4_CHAT_FAMILY
from .spec.mtp import MtpDraftSource


##


def _make_mtp_draft_source(req: DraftRequest) -> DraftSource:
    return MtpDraftSource(
        model=req.model,
        sampler=req.sampler,
        processor=req.processor,
        k=req.k,
        draft_vocab=req.draft_vocab,
        confidence=req.confidence,
    )


def bind_qwen_family() -> inj.Elements:
    """Contributes all Qwen family implementations to the engine's multibinding registries."""

    return inj.as_elements(
        architecture_entries_binder().bind_item_consts(
            ArchitectureEntry(Qwen35Config, Qwen35Architecture),
            ArchitectureEntry(Qwen4ExpConfig, Qwen4ExpArchitecture),
        ),
        hf_sources_binder().bind_item_consts(
            HfSourceEntry(factory=HFSource, default=True),
        ),
        gguf_sources_binder().bind_item_consts(
            GgufSourceEntry('qwen35', GGUFSource),
        ),
        ollama_sources_binder().bind_item_consts(
            OllamaSourceEntry(OllamaTensorSource),
        ),
        policies_binder().bind_item_consts(
            PolicyEntry('km', policy_km),
        ),
        chat_protocol_families_binder().bind_item_consts(
            QWEN4_CHAT_FAMILY,
            CHATML_FAMILY,
        ),
        draft_source_entries_binder().bind_item_consts(
            DraftSourceEntry(MtpHead, _make_mtp_draft_source),
        ),
        ops_extensions_binder().bind_item_consts(
            OpsExtensionEntry(QwenOps, TorchQwenOps),
            OpsExtensionEntry(QwenOps, MlxQwenOps),
        ),
    )
