import typing as ta

from omcore import inject as inj
from omcore import lang
from omcore.logs import all as logs

from ..backends.backends import default_dtype
from ..core.model import Qwen35
from ..load.inject import LoadConfig
from ..load.recipe import LoadRecipe
from ..load.weights import TensorSource
from ..ops.base import Ops
from .base import Architecture
from .base import ArchitectureEntry
from .base import ArchitectureRegistry


##


log = logs.get_module_logger(globals())


ArchitectureEntries = ta.NewType('ArchitectureEntries', ta.Sequence[ArchitectureEntry])


@lang.cached_function
def architecture_entries_binder() -> inj.ItemsBinderHelper[ArchitectureEntry]:
    return inj.items_binder_helper[ArchitectureEntry](ArchitectureEntries)


def _registry(entries: ArchitectureEntries) -> ArchitectureRegistry:
    return ArchitectureRegistry(entries)


def _architecture(registry: ArchitectureRegistry, src: TensorSource) -> Architecture:
    return registry.for_config(src.config)


def _model(
        arch: Architecture,
        src: TensorSource,
        ops: Ops,
        recipe: LoadRecipe,
        config: LoadConfig,
) -> Qwen35:
    model, report = arch.load(
        src,
        ops,
        recipe=recipe,
        dtype=config.dtype or default_dtype(ops),
        mtp=config.mtp,
        cache_dir=config.cache_dir,
    )
    log.info('%s', report.summary())
    return model


def bind_arch() -> inj.Elements:
    return inj.as_elements(
        architecture_entries_binder().bind_items_provider(singleton=True),
        inj.bind(ArchitectureRegistry, to_fn=_registry, singleton=True),
        inj.bind(Architecture, to_fn=_architecture, singleton=True),
        inj.bind(Qwen35, to_fn=_model, singleton=True),
    )
