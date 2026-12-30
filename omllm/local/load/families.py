"""
Which reader a source of weights gets, by the family it names: the default tables for hand-assembled code (DI uses
`SourceRegistry` in registry.py with family bindings).

A Hugging Face checkpoint directory: by the model type of its config.json. The Qwen reader (`HFSource`, which tells
its own families apart) takes whatever is not listed, as it did when it was the only one.

A GGUF: by its `general.architecture`. Nothing takes one that is not listed; the ones known and not read say why.
"""
import typing as ta

from ..models.inkling.load.checkpoints import INKLING2_HF_MODEL_TYPES
from ..models.inkling.load.checkpoints import Inkling2HFSource
from ..models.inkling.load.ggufs import INKLING2_GGUF_ARCHITECTURE
from ..models.inkling.load.ggufs import Inkling2GgufSource
from ..models.mistral.load.sources import MISTRAL5_HF_MODEL_TYPES
from ..models.mistral.load.sources import Mistral5Source
from ..models.muse.load.sources import MUSE_HF_MODEL_TYPES
from ..models.muse.load.sources import MuseHFSource
from ..models.qwen.load.sources import GGUFSource
from ..models.qwen.load.sources import HFSource
from ..models.qwen.load.sources import OllamaTensorSource
from .gguffiles import GgufFile
from .registry import GgufSourceEntry
from .registry import HfSourceEntry
from .registry import OllamaSourceEntry
from .registry import SourceRegistry
from .registry import UnreadGgufArchitectureError
from .registry import UnreadGgufEntry
from .weights import OllamaModel
from .weights import TensorSource


##


DEFAULT_SOURCE_REGISTRY = SourceRegistry(
    hf_sources=(
        HfSourceEntry(factory=Inkling2HFSource, model_types=INKLING2_HF_MODEL_TYPES),
        HfSourceEntry(factory=MuseHFSource, model_types=MUSE_HF_MODEL_TYPES),
        HfSourceEntry(factory=Mistral5Source, model_types=MISTRAL5_HF_MODEL_TYPES),
        HfSourceEntry(factory=HFSource, default=True),
    ),
    gguf_sources=(
        GgufSourceEntry('qwen35', GGUFSource),
        GgufSourceEntry(INKLING2_GGUF_ARCHITECTURE, Inkling2GgufSource),
    ),
    unread_ggufs=(
        UnreadGgufEntry(
            'inkling2',
            "Inkling 2 in Unsloth's earlier layout, which is not read: take the file in llama.cpp's layout "
            f'(general.architecture {INKLING2_GGUF_ARCHITECTURE}), which holds the same tensors',
        ),
        UnreadGgufEntry(
            'dflash',
            "a draft model's GGUF, which is not read: Inkling 2's draft model is read from the Hugging Face checkpoint "
            '(its mtp.safetensors)',
        ),
    ),
    ollama_sources=(
        OllamaSourceEntry(OllamaTensorSource),
    ),
)

HF_SOURCES: ta.Mapping[str, ta.Callable[[str], TensorSource]] = DEFAULT_SOURCE_REGISTRY.hf_sources
GGUF_SOURCES: ta.Mapping[str, ta.Callable[[GgufFile], TensorSource]] = DEFAULT_SOURCE_REGISTRY.gguf_sources
UNREAD_GGUF_ARCHITECTURES: ta.Mapping[str, str] = DEFAULT_SOURCE_REGISTRY.unread_ggufs


def open_hf_source(path: str) -> TensorSource:
    """The source for the checkpoint directory `path` (the one holding config.json)."""

    return DEFAULT_SOURCE_REGISTRY.open_hf(path)


def open_gguf_source(path: str) -> TensorSource:
    """The source for the GGUF at `path`. The file is opened once and handed to its source."""

    return DEFAULT_SOURCE_REGISTRY.open_gguf(path)


def open_ollama_source(model: OllamaModel) -> TensorSource:
    """The source for a model Ollama holds as tensor blobs (a manifest of them): the Qwen families' layout."""

    return DEFAULT_SOURCE_REGISTRY.open_ollama(model)


__all__ = (
    'DEFAULT_SOURCE_REGISTRY',
    'GGUF_SOURCES',
    'HF_SOURCES',
    'UNREAD_GGUF_ARCHITECTURES',
    'UnreadGgufArchitectureError',
    'open_gguf_source',
    'open_hf_source',
    'open_ollama_source',
)
