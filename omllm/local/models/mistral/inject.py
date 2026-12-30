"""
Injector bindings for the Mistral 5 / NemoChonk model family (`mistral5` / `nemochonk`): architecture, native
`params.json` weight source, Tekken v15 chat protocol, and Mistral ops extensions.
"""
from omcore import inject as inj

from ...arch.base import ArchitectureEntry
from ...arch.inject import architecture_entries_binder
from ...backends.inject import OpsExtensionEntry
from ...backends.inject import ops_extensions_binder
from ...load.inject import hf_sources_binder
from ...load.registry import HfSourceEntry
from ...serve.inject import chat_protocol_families_binder
from .arch.mistral5 import Mistral5Architecture
from .core.config import Mistral5Config
from .load.sources import MISTRAL5_HF_MODEL_TYPES
from .load.sources import Mistral5Source
from .ops.base import MistralOps
from .ops.torch import TorchMistralOps
from .serve.protocols import MISTRAL_CHAT_FAMILY


##


def bind_mistral_family() -> inj.Elements:
    """Contributes all Mistral 5 family implementations to the engine's multibinding registries."""

    return inj.as_elements(
        architecture_entries_binder().bind_item_consts(
            ArchitectureEntry(Mistral5Config, Mistral5Architecture),
        ),
        hf_sources_binder().bind_item_consts(
            HfSourceEntry(factory=Mistral5Source, model_types=MISTRAL5_HF_MODEL_TYPES),
        ),
        chat_protocol_families_binder().bind_item_consts(
            MISTRAL_CHAT_FAMILY,
        ),
        ops_extensions_binder().bind_item_consts(
            OpsExtensionEntry(MistralOps, TorchMistralOps),
        ),
    )
