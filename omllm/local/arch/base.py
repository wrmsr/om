"""
An architecture: what a checkpoint's parameters are and how they become a model -- which blocks, from which parts.
What the rest of the engine asks of one is to load a model from a source; an implementation -- a family's, in its
models/*/arch/ -- says how, with its own parameter names and loader layout through the shared pipeline
(load/pipeline.py).
Which architecture a source's model is, is its config's type (registry.py).
"""
import abc
import typing as ta

from omcore import dataclasses as dc
from omcore import lang

from ..core.config import ModelConfig
from ..core.model import Qwen35
from ..load.pipeline import LoadReport
from ..load.recipe import LoadRecipe
from ..load.weights import TensorSource
from ..ops.base import Ops


##


class Architecture(lang.Abstract):
    @abc.abstractmethod
    def load(
            self,
            src: TensorSource,
            ops: Ops,
            *,
            recipe: LoadRecipe,
            dtype: str = 'bf16',
            mtp: bool = False,
            cache_dir: str | None = None,
            on_progress: ta.Callable[[int, int], None] | None = None,
    ) -> tuple[Qwen35, LoadReport]:
        """
        The model from a source, and what the load did. `dtype` is the compute dtype's name; `mtp` also loads the
        architecture's draft head, where it has one; `cache_dir` keeps the finished parameters (load/paramcache.py).
        """

        raise NotImplementedError


@dc.dataclass(frozen=True)
class ArchitectureEntry:
    """One model-config type and the factory that builds its `Architecture`."""

    config_cls: type[ModelConfig]
    factory: ta.Callable[[], Architecture]


class ArchitectureRegistry:
    """Which architecture builds a source's model, resolved from registered entries by config type."""

    def __init__(self, entries: ta.Iterable[ArchitectureEntry]) -> None:
        super().__init__()

        by_cfg: dict[type[ModelConfig], ta.Callable[[], Architecture]] = {}
        for entry in entries:
            prev = by_cfg.get(entry.config_cls)
            if prev is not None and prev is not entry.factory:
                raise ValueError(f'conflicting architectures for {entry.config_cls.__name__}')
            by_cfg[entry.config_cls] = entry.factory
        self._by_cfg = by_cfg

    @property
    def mapping(self) -> ta.Mapping[type[ModelConfig], ta.Callable[[], Architecture]]:
        return self._by_cfg

    def for_config(self, cfg: ModelConfig) -> Architecture:
        try:
            factory = self._by_cfg[type(cfg)]
        except KeyError:
            raise TypeError(f'no architecture for a {type(cfg).__name__}') from None
        return factory()
