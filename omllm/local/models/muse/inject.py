"""
Injector bindings for the Muse Glimmer model family (`muse_glimmer` / `muse_glimmer_text`): architecture, HF weight
source, and framed ATEM chat protocol.
"""
from omcore import inject as inj

from ...arch.base import ArchitectureEntry
from ...arch.inject import architecture_entries_binder
from ...load.inject import hf_sources_binder
from ...load.registry import HfSourceEntry
from ...serve.inject import chat_protocol_families_binder
from ...spec.dflash.drafter import DFlashDrafter
from ...spec.heads import DraftSourceEntry
from ...spec.inject import draft_source_entries_binder
from ...spec.registry import make_dflash_draft_source
from .arch.muse import MuseArchitecture
from .core.config import MuseConfig
from .load.sources import MUSE_HF_MODEL_TYPES
from .load.sources import MuseHFSource
from .serve.protocols import MUSE_CHAT_FAMILY


##


def bind_muse_family() -> inj.Elements:
    """Contributes all Muse Glimmer family implementations to the engine's multibinding registries."""

    return inj.as_elements(
        architecture_entries_binder().bind_item_consts(
            ArchitectureEntry(MuseConfig, MuseArchitecture),
        ),
        hf_sources_binder().bind_item_consts(
            HfSourceEntry(factory=MuseHFSource, model_types=MUSE_HF_MODEL_TYPES),
        ),
        chat_protocol_families_binder().bind_item_consts(
            MUSE_CHAT_FAMILY,
        ),
        draft_source_entries_binder().bind_item_consts(
            DraftSourceEntry(DFlashDrafter, make_dflash_draft_source),
        ),
    )
