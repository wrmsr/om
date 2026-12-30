"""
Injectable registry of weight sources: which reader opens a Hugging Face checkpoint directory, a GGUF file, or an
Ollama tensor-blob manifest. Families contribute their entries through `load/inject.py`; the default hand-assembled
tables live in `load/families.py`.
"""
import json
import os.path
import typing as ta

from omcore import dataclasses as dc
from omcore.logs import all as logs

from .gguffiles import GgufFile
from .weights import MT_GGUF
from .weights import MT_TENSOR
from .weights import OllamaModel
from .weights import TensorSource
from .weights import find_hf_checkpoint
from .weights import resolve_ollama


##


log = logs.get_module_logger(globals())


class UnreadGgufArchitectureError(ValueError):
    pass


@dc.dataclass(frozen=True)
class HfSourceEntry:
    """
    A Hugging Face checkpoint reader for one or more `config.json` `model_type` values, or `default=True` for the
    fallback reader when a checkpoint's `model_type` is not claimed by any explicit entry.
    """

    factory: ta.Callable[[str], TensorSource]
    model_types: tuple[str, ...] = ()
    default: bool = False


@dc.dataclass(frozen=True)
class GgufSourceEntry:
    """A GGUF reader for one `general.architecture` name."""

    architecture: str
    factory: ta.Callable[[GgufFile], TensorSource]


@dc.dataclass(frozen=True)
class UnreadGgufEntry:
    """A known `general.architecture` name that no reader handles, and the explanation shown when one is opened."""

    architecture: str
    reason: str


@dc.dataclass(frozen=True)
class OllamaSourceEntry:
    """A reader for Ollama tensor-blob manifests."""

    factory: ta.Callable[[OllamaModel], TensorSource]


class SourceRegistry:
    """Opens checkpoints, GGUFs and Ollama manifests from registered family source entries."""

    def __init__(
            self,
            *,
            hf_sources: ta.Iterable[HfSourceEntry] = (),
            gguf_sources: ta.Iterable[GgufSourceEntry] = (),
            unread_ggufs: ta.Iterable[UnreadGgufEntry] = (),
            ollama_sources: ta.Iterable[OllamaSourceEntry] = (),
    ) -> None:
        super().__init__()

        hf_map: dict[str, ta.Callable[[str], TensorSource]] = {}
        hf_default: ta.Callable[[str], TensorSource] | None = None
        for hf_entry in hf_sources:
            for mt in hf_entry.model_types:
                prev_hf = hf_map.get(mt)
                if prev_hf is not None and prev_hf is not hf_entry.factory:
                    raise ValueError(f'conflicting HF sources for model_type {mt!r}')
                hf_map[mt] = hf_entry.factory
            if hf_entry.default:
                if hf_default is not None and hf_default is not hf_entry.factory:
                    raise ValueError('conflicting default HF sources')
                hf_default = hf_entry.factory

        gguf_map: dict[str, ta.Callable[[GgufFile], TensorSource]] = {}
        for gguf_entry in gguf_sources:
            prev_gguf = gguf_map.get(gguf_entry.architecture)
            if prev_gguf is not None and prev_gguf is not gguf_entry.factory:
                raise ValueError(f'conflicting GGUF sources for architecture {gguf_entry.architecture!r}')
            gguf_map[gguf_entry.architecture] = gguf_entry.factory

        unread_map: dict[str, str] = {}
        for unread_entry in unread_ggufs:
            unread_map[unread_entry.architecture] = unread_entry.reason

        ollama_default: ta.Callable[[OllamaModel], TensorSource] | None = None
        for ollama_entry in ollama_sources:
            if ollama_default is not None and ollama_default is not ollama_entry.factory:
                raise ValueError('conflicting Ollama tensor-blob sources')
            ollama_default = ollama_entry.factory

        self._hf_sources = hf_map
        self._hf_default = hf_default
        self._gguf_sources = gguf_map
        self._unread_ggufs = unread_map
        self._ollama_default = ollama_default

    @property
    def hf_sources(self) -> ta.Mapping[str, ta.Callable[[str], TensorSource]]:
        return self._hf_sources

    @property
    def gguf_sources(self) -> ta.Mapping[str, ta.Callable[[GgufFile], TensorSource]]:
        return self._gguf_sources

    @property
    def unread_ggufs(self) -> ta.Mapping[str, str]:
        return self._unread_ggufs

    def open_hf(self, path: str) -> TensorSource:
        """The source for the checkpoint directory `path` (holding config.json or Mistral's params.json)."""

        cfg_path = os.path.join(path, 'config.json')
        params_path = os.path.join(path, 'params.json')
        if os.path.exists(cfg_path):
            with open(cfg_path) as f:
                model_type = str(json.load(f).get('model_type', ''))
        elif os.path.exists(params_path):
            with open(params_path) as f:
                params = json.load(f)
            model_type = str(params.get('model_type', ''))
            if not model_type and params.get('hybrid_layer_pattern') and params.get('gdp'):
                model_type = 'mistral5'
        else:
            raise FileNotFoundError(f'{path}: neither config.json nor params.json found')

        factory = self._hf_sources.get(model_type, self._hf_default)
        if factory is None:
            raise ValueError(f'{path}: no Hugging Face source registered for model_type {model_type!r}')
        return factory(path)

    def open_gguf(self, path: str) -> TensorSource:
        """The source for the GGUF at `path`. The file is opened once and handed to its source."""

        file = GgufFile(path)
        arch = file.architecture or ''

        source = self._gguf_sources.get(arch)
        if source is None:
            why = self._unread_ggufs.get(arch, f'not one of {", ".join(self._gguf_sources)}')
            raise UnreadGgufArchitectureError(f'{file.path}: unsupported GGUF architecture {arch!r}: {why}')

        return source(file)

    def open_ollama(self, model: OllamaModel) -> TensorSource:
        """The source for a model Ollama holds as tensor blobs."""

        if self._ollama_default is None:
            raise ValueError(f'no Ollama tensor-blob source registered for {model.manifest_path}')
        return self._ollama_default(model)

    def open(self, model: str) -> TensorSource:
        """
        `model` is an Ollama model name (qwen3.5:0.8b), a path to a .gguf or a GGUF blob, or a Hugging Face
        checkpoint directory.
        """

        p = os.path.expanduser(model)
        if os.path.isdir(p):
            return self.open_hf(find_hf_checkpoint(p))
        if os.path.isfile(p) and p.endswith('.gguf'):
            return self.open_gguf(p)
        if os.path.isfile(p):  # maybe a raw blob: sniff magic
            with open(p, 'rb') as f:
                magic = f.read(4)
            if magic == b'GGUF':
                return self.open_gguf(p)
            raise ValueError(f'{p}: not a GGUF')
        om = resolve_ollama(model)
        ggufs = om.layers(MT_GGUF)
        if ggufs:
            ggufs.sort(key=lambda l: -l.get('size', 0))
            if len(ggufs) > 1:
                log.info('%d model layers in manifest; using largest (%s)', len(ggufs), ggufs[0]['digest'][:19])
            return self.open_gguf(str(om.blob(ggufs[0]['digest'])))
        if om.layers(MT_TENSOR):
            return self.open_ollama(om)
        raise ValueError(f'no model weights found in manifest {om.manifest_path}')
