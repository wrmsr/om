"""
Which architecture builds a source's model: default table for hand-assembled code (DI uses `ArchitectureRegistry`).
"""
import typing as ta

from ..core.config import ModelConfig
from ..models.inkling.arch.inkling2 import Inkling2Architecture
from ..models.inkling.core.config import Inkling2Config
from ..models.mistral.arch.mistral5 import Mistral5Architecture
from ..models.mistral.core.config import Mistral5Config
from ..models.muse.arch.muse import MuseArchitecture
from ..models.muse.core.config import MuseConfig
from ..models.qwen.arch.qwen4exp import Qwen4ExpArchitecture
from ..models.qwen.arch.qwen35 import Qwen35Architecture
from ..models.qwen.core.config import Qwen4ExpConfig
from ..models.qwen.core.config import Qwen35Config
from .base import Architecture
from .base import ArchitectureEntry
from .base import ArchitectureRegistry


##


DEFAULT_ARCHITECTURE_ENTRIES: tuple[ArchitectureEntry, ...] = (
    ArchitectureEntry(Qwen35Config, Qwen35Architecture),
    ArchitectureEntry(Qwen4ExpConfig, Qwen4ExpArchitecture),
    ArchitectureEntry(Inkling2Config, Inkling2Architecture),
    ArchitectureEntry(MuseConfig, MuseArchitecture),
    ArchitectureEntry(Mistral5Config, Mistral5Architecture),
)

DEFAULT_ARCHITECTURE_REGISTRY = ArchitectureRegistry(DEFAULT_ARCHITECTURE_ENTRIES)

ARCHITECTURES: ta.Mapping[type[ModelConfig], ta.Callable[[], Architecture]] = DEFAULT_ARCHITECTURE_REGISTRY.mapping


def architecture_for(cfg: ModelConfig) -> Architecture:
    return DEFAULT_ARCHITECTURE_REGISTRY.for_config(cfg)
