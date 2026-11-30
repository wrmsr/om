import typing as ta

from omcore import dataclasses as dc
from omcore import inject as inj
from omcore import lang

from ..ops.base import Ops
from ..ops.base import OpsExtension
from .backends import make_ops


##


@dc.dataclass(frozen=True)
class OpsExtensionEntry:
    """One `OpsExtension` interface and a backend-specific implementation contributed to `Ops`."""

    base: type[OpsExtension]
    impl: type[OpsExtension]


OpsExtensions = ta.NewType('OpsExtensions', ta.Sequence[OpsExtensionEntry])


@lang.cached_function
def ops_extensions_binder() -> inj.ItemsBinderHelper[OpsExtensionEntry]:
    return inj.items_binder_helper[OpsExtensionEntry](OpsExtensions)


@dc.dataclass(frozen=True)
class BackendConfig:
    """
    The backend and its options. kv_dtype, triton_tuned, capture_mode, triton and fused are torch options (ignored
    elsewhere, with a note for kv_dtype); beam is tinygrad's kernel search depth; compile enables torch.compile on
    torch and default-depth BEAM search on tinygrad; compile_cache_dir keeps torch.compile's artifacts between
    processes.
    """

    backend: str | None = None
    device: str | None = None
    kv_dtype: str = 'bf16'
    compile: bool = False
    compile_cache_dir: str | None = None
    triton_tuned: str | None = None
    capture_mode: str = 'auto'
    triton: bool | None = None
    fused: bool | None = None
    beam: int = 0
    expert_cache_gib: float | None = None
    quant_native: bool = False


def _ops(config: BackendConfig, extensions: OpsExtensions) -> Ops:
    ops = make_ops(
        config.backend,
        config.device,
        kv_dtype=config.kv_dtype,
        compile=config.compile,
        compile_cache_dir=config.compile_cache_dir,
        triton_tuned=config.triton_tuned,
        capture_mode=config.capture_mode,
        triton=config.triton,
        fused=config.fused,
        beam=config.beam,
        expert_cache_gib=config.expert_cache_gib,
        quant_native=config.quant_native,
    )
    for ext in extensions:
        ops.register_extension(ext.base, ext.impl)
    return ops


def bind_backend(config: BackendConfig) -> inj.Elements:
    return inj.as_elements(
        inj.bind(BackendConfig, to_const=config),
        ops_extensions_binder().bind_items_provider(singleton=True),
        inj.bind(Ops, to_fn=_ops, singleton=True),
    )
