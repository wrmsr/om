# ruff: noqa: N803 N806 N812
"""Backend selection and construction."""
import os.path
import platform
import typing as ta

from omcore import lang
from omcore.logs import all as logs

from ..ops.base import Ops
from ..ops.reference import NumpyOps


##


log = logs.get_module_logger(globals())


BACKENDS = (
    'torch',
    'mlx',
    'tinygrad',
    'numpy',
)


def available_backends() -> list[str]:
    """The backends whose library is installed (found, not imported: every backend module imports lazily)."""

    out = []
    for name, lib in (('torch', 'torch'), ('mlx', 'mlx'), ('tinygrad', 'tinygrad')):
        if lang.can_import(lib):
            out.append(name)
    out.append('numpy')
    return out


def default_backend() -> str:
    if platform.system() == 'Darwin' and lang.can_import('mlx'):
        return 'mlx'
    return 'torch'


def compile_cache_path(
        cache_dir: str | None,
        device: str,
        peer_devices: ta.Sequence[str],
        kv_dtype: str,
        expert_cache_gib: float | None,
) -> str | None:
    """
    Path for `torch.compile` cache artifacts under `cache_dir`: keeps `torch-compile.bin` for single-device resident
    runs (backward-compatible with existing caches), and suffixes multi-GPU / offloaded runs by device topology and KV
    dtype so e.g. Flash-Next 2-GPU caches never clobber a dense 27B cache in the same directory.
    """

    if not cache_dir:
        return None
    if not peer_devices and expert_cache_gib is None:
        return os.path.join(cache_dir, 'torch-compile.bin')
    devs = '-'.join(d.replace(':', '') for d in (device, *peer_devices))
    off = '-offload' if expert_cache_gib is not None else ''
    return os.path.join(cache_dir, f'torch-compile-{devs}{off}-{kv_dtype}.bin')


def make_ops(
        backend: str | None = None,
        device: str | None = None,
        *,
        kv_dtype: str = 'bf16',
        compile: bool = False,  # noqa: A002
        compile_cache_dir: str | None = None,
        triton_tuned: str | None = None,
        capture_mode: str = 'auto',
        triton: bool | None = None,
        fused: bool | None = None,
        beam: int = 0,
        expert_cache_gib: float | None = None,
        quant_native: bool = False,
) -> Ops:
    backend = backend or default_backend()

    if backend == 'torch':
        import torch

        from .torch import TorchOps

        if device is None:
            if torch.cuda.is_available():
                device = 'cuda'
            elif getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available():
                device = 'mps'
            else:
                device = 'cpu'

        gemv_tuned: ta.Any = None
        if triton_tuned:
            from .torch_triton import load_tuned

            gemv_tuned = load_tuned(triton_tuned)
            log.info('%d tuned GEMV configs from %s', len(gemv_tuned), triton_tuned)

        peer_devices: tuple[str, ...] = ()
        if ',' in device:
            parts = [d.strip() for d in device.split(',') if d.strip()]
            if not parts:
                raise ValueError(f'invalid device specification {device!r}')
            device = parts[0]
            peer_devices = tuple(parts[1:])

        compile_cache = (
            compile_cache_path(compile_cache_dir, device, peer_devices, kv_dtype, expert_cache_gib)
            if compile else
            None
        )
        return TorchOps(
            device,
            capture_mode=capture_mode,
            triton=triton,
            gemv_tuned=gemv_tuned,
            compile=compile,
            compile_cache=compile_cache,
            kv_dtype=kv_dtype,
            fused=fused,
            expert_cache_gib=expert_cache_gib,
            peer_devices=peer_devices,
            quant_native=quant_native,
        )

    if kv_dtype != 'bf16':
        log.warning(
            'kv_dtype %s is a torch backend option; the KV cache stays in the compute dtype',
            kv_dtype,
        )

    if backend == 'tinygrad':
        from .tinygrad import TinygradOps

        return TinygradOps(device, beam=beam, compile=compile)

    if compile:
        raise ValueError(f'compile is not supported on backend {backend!r}')

    if backend == 'mlx':
        from .mlx import MlxOps

        return MlxOps()

    if backend == 'numpy':
        return NumpyOps()

    raise ValueError(f'unknown backend {backend!r} (want one of {BACKENDS})')


def default_dtype(ops: Ops) -> str:
    """bf16 on accelerators, f32 on cpu (bf16 matmuls on CPU are slow in every backend)."""

    name = ops.name

    if (
        name.startswith((
            'torch:cpu',
            'numpy',
            'mlx:Device(cpu',
        )) or
        name in (
            'tinygrad:CPU',
            'tinygrad:LLVM',
            'tinygrad:PYTHON',
        )
    ):
        return 'f32'

    return 'bf16'
