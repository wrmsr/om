# ruff: noqa: N802 N803 N806 N812
"""
torch backend for `Ops`.

Overrides: rms_norm (F.rms_norm), sdpa (flash/SDPA), conv1d_causal (F.conv1d), on-device quantize; the quantized and
packed GEMVs, the dequantizers and the attention kernels of torch_triton.py; the small regular pieces of torch_fused.py;
steps as CUDA graphs. What only one family of models computes is not here: its operations and their kernels are with
the family (models/*/ops/), as extensions of the seam.
"""
import contextlib
import gc
import os
import typing as ta

from omcore import check
from omcore import dataclasses as dc
from omcore import lang
from omcore.logs import all as logs

from ..ops.base import Ops
from ..ops.hosttable import HostEmbeddingTable
from ..ops.microscaled import BlockFp8Weight
from ..ops.microscaled import MicroscaledMatrix
from ..ops.microscaled import MicroscaledWeight
from ..ops.microscaled import e2m1_pair_values
from ..ops.microscaled import e2m1_values
from ..ops.microscaled import e4m3_values
from ..ops.microscaled import pow2_scale_values
from ..ops.quant import SEARCH_SHRINKS
from ..ops.quant import QExperts
from ..ops.quant import QWeight
from ..ops.quant import quantize as quantize_np
from ..ops.quant import quantize_experts as quantize_experts_np
from .torch_fused import DENSE_ROWS_MAX_K
from .torch_fused import dense_gemv
from .torch_fused import dense_rows
from .torch_fused import dense_rows_pays
from .torch_fused import ensure_fused_kernels
from .torch_fused import is_pow2
from .torch_fused import kv_append
from .torch_fused import sdpa_gathered
from .torch_fused import sdpa_window_rel
from .torch_fused import select_at_row
from .torch_fused import short_conv
from .torch_fused import softmax_topk
from .torch_offload import ExpertLruGroup
from .torch_offload import OffloadedMicroscaledExperts
from .torch_offload import PinnedStagingRing
from .torch_offload import SegmentedCudaGraphStep
from .torch_offload import probe_pcie_h2d_gbps
from .torch_triton import HAVE_TRITON
from .torch_triton import GemvTable
from .torch_triton import attn_decode
from .torch_triton import attn_decode_partials
from .torch_triton import attn_prefill
from .torch_triton import attn_window_decode
from .torch_triton import dequantize
from .torch_triton import ensure_kernels
from .torch_triton import fp8_block_dequantize
from .torch_triton import fp8_block_gemv_experts
from .torch_triton import mdequantize
from .torch_triton import mgemv_experts
from .torch_triton import mgemv_experts_tiered
from .torch_triton import mlinear
from .torch_triton import qgemv_experts
from .torch_triton import qlinear
from .torch_triton import resolve_launch


if ta.TYPE_CHECKING:
    import numpy as np  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import torch  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import torch.nn.functional as F  # type: ignore[import-not-found,import-untyped,unused-ignore]
else:
    np = lang.proxy_import('numpy')
    torch = lang.proxy_import('torch')
    F = lang.proxy_import('torch.nn.functional')


##


log = logs.get_module_logger(globals())


def dtypes() -> dict[str, ta.Any]:
    """Compute dtype names -> torch dtypes (a function: torch is imported lazily)."""

    return {
        'f32': torch.float32,
        'f16': torch.float16,
        'bf16': torch.bfloat16,
        'i32': torch.int32,
        'i64': torch.int64,
    }


@dc.dataclass()
class TorchQWeight:
    q: torch.Tensor  # uint8, packed as in quant.QWeight
    scale: torch.Tensor  # compute dtype
    bias: torch.Tensor
    bits: int
    group: int
    shape: tuple[int, int]

    # the GEMV launch resolved for this weight on its first (eager) call: see torch_triton.resolve_launch
    launch: ta.Any = None

    def nbytes(self) -> int:
        return self.q.numel() + self.scale.numel() * self.scale.element_size() * 2

    def dequant(self, dtype: torch.dtype, rows: slice | torch.Tensor | None = None) -> torch.Tensor:
        q = self.q if rows is None else self.q[rows]
        s = self.scale if rows is None else self.scale[rows]
        b = self.bias if rows is None else self.bias[rows]
        if self.bits == 4:
            q = torch.stack([q & 0xF, q >> 4], dim=-1).reshape(q.shape[0], -1)
        n = q.shape[0]
        x = q.reshape(n, -1, self.group).to(dtype)
        x = x * s[..., None].to(dtype) + b[..., None].to(dtype)
        return x.reshape(n, self.shape[1])

    def linear(self, x: torch.Tensor, chunk_rows: int = 16384) -> torch.Tensor:
        out = self.shape[0]
        if out <= chunk_rows:
            return F.linear(x, self.dequant(x.dtype))
        return torch.cat(
            [F.linear(x, self.dequant(x.dtype, slice(i, i + chunk_rows))) for i in range(0, out, chunk_rows)],
            dim=-1,
        )


@dc.dataclass()
class TorchQExperts:
    """
    Quantized weights of E experts stacked (Ops.expert_weights): codes [E, N, K / per byte], scale / bias [E, N, K /
    group], each expert an N x K TorchQWeight's layout. `expert_linear` runs it through the expert GEMV kernel.
    """

    q: torch.Tensor
    scale: torch.Tensor
    bias: torch.Tensor
    bits: int
    group: int
    shape: tuple[int, int]  # one expert's (N, K)

    def nbytes(self) -> int:
        return self.q.numel() + self.scale.numel() * self.scale.element_size() * 2

    def dequant(self, dtype: torch.dtype, experts: torch.Tensor) -> torch.Tensor:
        """The given experts' weights, [R, N, K] in `dtype`."""

        q = self.q[experts]
        if self.bits == 4:
            q = torch.stack([q & 0xF, q >> 4], dim=-1).reshape(*q.shape[:-1], -1)
        r, n, _ = q.shape
        x = q.reshape(r, n, -1, self.group).to(dtype)
        x = x * self.scale[experts][..., None].to(dtype) + self.bias[experts][..., None].to(dtype)
        return x.reshape(r, n, -1)


@dc.dataclass()
class TorchBlockFp8Experts:
    """
    2-D block-scaled FP8 E4M3 experts kept natively on device (`codes` float8_e4m3fn [E, N, K], `scale_inv` float32
    [E, ceil(N / block_n), ceil(K / block_k)]). Cuts expert VRAM in half relative to BF16 dense with zero
    requantization loss and hardware FP8 conversion in Triton.
    """

    codes: torch.Tensor
    scale_inv: torch.Tensor
    block_n: int
    block_k: int
    shape: tuple[int, int]  # one expert's (N, K)

    def nbytes(self) -> int:
        return self.codes.numel() * self.codes.element_size() + self.scale_inv.numel() * self.scale_inv.element_size()

    def dequant(self, dtype: torch.dtype, experts: torch.Tensor) -> torch.Tensor:
        """Selected experts' weights [R, N, K] in `dtype`."""

        n, k = self.shape
        c = self.codes[experts].to(torch.float32)
        s = self.scale_inv[experts]
        s = s.repeat_interleave(self.block_n, dim=1)[:, :n]
        s = s.repeat_interleave(self.block_k, dim=2)[:, :, :k]
        return (c * s).to(dtype)


@dc.dataclass()
class TorchMicroscaledWeight:
    """
    A single 2-D matrix [N, K] stored in a microscaled float format (ops/microscaled.py): `codes` uint8 [N, K / 2]
    (nvfp4) or [N, K] (mxfp8), `scales` uint8 [N, K / block], `outer` float32 [1] (nvfp4) or None, plus lookup tables
    and optional native fp8 view of `scales` for CUDA Triton kernels. Supports both `linear` and `embedding`.
    """

    fmt: str
    codes: torch.Tensor
    scales: torch.Tensor
    scales_fp8: torch.Tensor | None
    outer: torch.Tensor | None
    code_values: torch.Tensor
    scale_values: torch.Tensor
    code_table: torch.Tensor
    scale_table: torch.Tensor
    block: int
    shape: tuple[int, int]  # (N, K)

    def nbytes(self) -> int:
        return self.codes.numel() + self.scales.numel() + (self.outer.numel() * 4 if self.outer is not None else 0)

    def dequant_rows(self, dtype: torch.dtype, rows: torch.Tensor | slice | None = None) -> torch.Tensor:
        """Selected rows (or all rows) decoded in float32 and cast to `dtype`: [R, K]."""

        _, k = self.shape
        if rows is None:
            codes, scales = self.codes, self.scales
        elif isinstance(rows, slice):
            codes, scales = self.codes[rows], self.scales[rows]
        else:
            idx = rows.to(torch.int64)
            codes, scales = self.codes[idx], self.scales[idx]
        r = int(codes.shape[0])

        x = F.embedding(codes.to(torch.int32), self.code_values)
        s = F.embedding(scales.to(torch.int32), self.scale_values)
        if self.outer is not None:
            s = s * self.outer[0]
        return (x.reshape(r, k // self.block, self.block) * s).reshape(r, k).to(dtype)

    def linear(self, x: torch.Tensor, chunk_rows: int = 16384) -> torch.Tensor:
        """x [..., K] @ w.T -> [..., N] via chunked row dequantization."""

        n, _ = self.shape
        if n <= chunk_rows:
            return F.linear(x, self.dequant_rows(x.dtype))
        outs = [
            F.linear(x, self.dequant_rows(x.dtype, slice(i, min(i + chunk_rows, n))))
            for i in range(0, n, chunk_rows)
        ]
        return torch.cat(outs, dim=-1)


@dc.dataclass()
class TorchMicroscaledExperts:
    """
    E experts stored in a microscaled float format (ops/microscaled.py), as the checkpoint has them: `codes` uint8
    [E, N, K / 2] (nvfp4: two 4-bit codes a byte) or [E, N, K] (mxfp8), `scales` uint8 [E, N, K / block], `outer`
    float32 [E] (nvfp4). The tables turn a byte into its value(s), float32: `code_values` [256, 2] or [256, 1] and
    `scale_values` [256, 1] for the composed decode (an embedding lookup per byte); `code_table` [16] per 4-bit code
    (nvfp4) or [256], and `scale_table` [256], flat, for the kernels. `expert_linear` decodes the experts a step
    reads.
    """

    fmt: str
    codes: torch.Tensor
    scales: torch.Tensor
    outer: torch.Tensor | None
    code_values: torch.Tensor
    scale_values: torch.Tensor
    code_table: torch.Tensor
    scale_table: torch.Tensor
    block: int
    shape: tuple[int, int]  # one expert's (N, K)

    def nbytes(self) -> int:
        return self.codes.numel() + self.scales.numel() + (self.outer.numel() * 4 if self.outer is not None else 0)

    def dequant(self, dtype: torch.dtype, experts: torch.Tensor) -> torch.Tensor:
        """The given experts' weights, [R, N, K] in `dtype`: decoded in float32 (the products exact), then rounded."""

        n, k = self.shape
        experts = experts.to(torch.int64)
        r = experts.shape[0]

        x = F.embedding(self.codes[experts].to(torch.int32), self.code_values)  # [R, N, K / per byte, per byte]
        s = F.embedding(self.scales[experts].to(torch.int32), self.scale_values)  # [R, N, K / block, 1]
        if self.outer is not None:
            s = s * self.outer[experts][:, None, None, None]

        return (x.reshape(r, n, k // self.block, self.block) * s).reshape(r, n, k).to(dtype)


class CudaGraphStep:
    """
    CUDA-graph capture of a flat-tuple step function.

    The first call runs the function twice on a side stream (cuBLAS/cuDNN lazy init must not happen inside a capture),
    then captures it against the argument tensors it was given. Those tensors become the graph's static inputs: later
    calls `copy_` new arguments into them (skipping arguments that already *are* the static tensors, which is what
    `kv_write`'s in-place return gives us for the KV buffers), replay, and hand back the graph's output tensors. Outputs
    are overwritten by the next replay, so a caller that keeps state must feed the outputs straight back in -- the copy
    into the static inputs is what carries it forward.

    With `carry = (outputs_from, inputs_from)` -- the outputs from the one index on are the next call's arguments from
    the other on -- that copy is part of the graph: it ends by writing those outputs into the static inputs they
    belong to, and hands *those* back, which the next call then finds are already its inputs. A plain decode step on
    the 27B has 96 such arrays (the DeltaNet layers' states, 150 MiB): copied in by the host at the next launch they
    were 0.6 ms of launches a token, with nothing for the GPU to do meanwhile.
    """

    def __init__(
            self,
            fn,
            use_graph: bool = True,
            carry: tuple[int, int] | None = None,
            *,
            pre_replay: ta.Callable[[], None] | None = None,
            on_warmup_begin: ta.Callable[[], None] | None = None,
            on_warmup_done: ta.Callable[[], None] | None = None,
            check_offload: ta.Callable[[], bool] | None = None,
            state_token: ta.Callable[[], ta.Any] | None = None,
    ) -> None:
        super().__init__()

        self.fn = fn
        self.use_graph = use_graph  # False: same static-input protocol, no graph (testable on CPU)
        self.carry = carry
        self.pre_replay = pre_replay
        self.on_warmup_begin = on_warmup_begin
        self.on_warmup_done = on_warmup_done
        self.check_offload = check_offload
        self.state_token = state_token
        self._used_offload = False
        self._token: ta.Any = None
        self.graph: torch.cuda.CUDAGraph | None = None
        self.static_in: list[torch.Tensor] = []
        self.static_out: tuple[torch.Tensor, ...] = ()

    def __call__(self, *args):
        if not self.static_in or (
                self._used_offload and self.state_token is not None and self.state_token() != self._token
        ):
            self.static_in = list(args)
            if not self.use_graph:
                return tuple(self.fn(*self.static_in))
            if self.on_warmup_begin is not None:
                self.on_warmup_begin()
            s = torch.cuda.Stream()
            s.wait_stream(torch.cuda.current_stream())
            with torch.cuda.stream(s):
                for _ in range(2):
                    self.fn(*self.static_in)
            torch.cuda.current_stream().wait_stream(s)
            self._used_offload = self.check_offload() if self.check_offload is not None else False
            if self._used_offload and self.on_warmup_done is not None:
                torch.cuda.synchronize()
                self.on_warmup_done()
            self.graph = torch.cuda.CUDAGraph()
            # The collector does not run inside a capture. A graph that is garbage -- an earlier model's steps, kept
            # by a reference cycle until the collector gets to them -- is reset when it is collected, and resetting a
            # graph on a stream that is capturing invalidates the capture ("operation failed due to a previous error
            # during capture": seen in a test run, a dropped model's steps collected inside the next one's capture).
            collecting = gc.isenabled()
            gc.disable()
            try:
                with torch.cuda.graph(self.graph):
                    out = tuple(self.fn(*self.static_in))
                    if self.carry is not None:
                        outputs_from, inputs_from = self.carry
                        state = self.static_in[inputs_from:]
                        if len(out) - outputs_from != len(state):
                            raise ValueError('carried outputs and inputs differ in number')
                        for dst, src in zip(state, out[outputs_from:]):
                            if src is not dst:
                                dst.copy_(src)
                        out = (*out[:outputs_from], *state)
                    self.static_out = out
            finally:
                if collecting:
                    gc.enable()
            if self._used_offload and self.state_token is not None:
                self._token = self.state_token()
            self.graph.replay()  # capture only records; run it once so this call's outputs are real
            return self.static_out
        if self._used_offload and self.pre_replay is not None:
            self.pre_replay()
        for dst, src in zip(self.static_in, args):
            if src is not dst:
                dst.copy_(src)
        if not self.use_graph:
            return tuple(self.fn(*self.static_in))
        self.graph.replay()  # type: ignore[union-attr]
        return self.static_out


def load_compile_cache(path: str) -> bool:
    """Load torch.compiler cache artifacts saved by `save_compile_cache` (torch >= 2.6). Best effort."""

    p = os.path.expanduser(path)
    if not os.path.exists(p) or not hasattr(torch.compiler, 'load_cache_artifacts'):
        return False
    try:
        with open(p, 'rb') as f:
            torch.compiler.load_cache_artifacts(f.read())
        return True
    except Exception as e:  # noqa
        log.warning('could not load compile cache %s: %s', p, e)
        return False


def save_compile_cache(path: str) -> bool:
    """Persist the current process's torch.compiler artifacts (call after the steps have compiled)."""

    if not hasattr(torch.compiler, 'save_cache_artifacts'):
        return False
    try:
        got = torch.compiler.save_cache_artifacts()
    except Exception as e:  # noqa
        log.warning('could not save compile cache: %s', e)
        return False
    if not got:
        return False
    blob, _info = got
    p = os.path.expanduser(path)
    parent = os.path.dirname(p)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(p, 'wb') as f:
        f.write(blob)
    return True


def _refit_torch(g, q, s0, b0):
    """Least-squares (scale, bias) per group for fixed codes q (torch twin of quant._refit)."""

    n = q.shape[-1]
    sq = q.sum(-1)
    sqq = (q * q).sum(-1)
    sx = g.sum(-1)
    sqx = (q * g).sum(-1)
    den = n * sqq - sq * sq
    ok = den > 1e-6
    s = torch.where(ok, (n * sqx - sq * sx) / torch.where(ok, den, torch.ones_like(den)), s0)
    b = torch.where(ok, (sx - s * sq) / n, b0)
    err = ((g - (q * s[..., None] + b[..., None])) ** 2).sum(-1)
    return s, b, err


class _DeferredCompile:
    """
    `torch.compile(fn)` that runs `fn` once eagerly first. The eager run is where the Triton wrappers resolve their
    launch configurations (the shared-memory ladders in torch_triton, try/except and all) and populate their caches; by
    the time dynamo traces, every wrapper takes its straight-line path and each `kernel[grid]` launch is a plain
    user-defined Triton kernel to it -- no graph breaks, no per-shape retracing of Triton's launcher. CudaGraphStep's
    warm-up runs make the first (eager) and second (compiling) calls before capture.
    """

    def __init__(self, fn):
        super().__init__()

        self.fn = fn
        self.compiled = None

    def __call__(self, *args):
        if self.compiled is None:
            out = self.fn(*args)
            self.compiled = torch.compile(self.fn, dynamic=False)
            return out
        return self.compiled(*args)


class TorchOps(Ops):
    name = 'torch'

    def __init__(
            self,
            device: str | torch.device = 'cpu',
            capture_mode: str = 'auto',
            triton: bool | None = None,
            triton_max_m: int = 32,
            triton_block_n: int | None = None,
            gemv_tuned: GemvTable | None = None,
            compile: bool = False,  # noqa
            compile_cache: str | None = None,
            kv_dtype: str = 'bf16',
            fused: bool | None = None,
            expert_cache_gib: float | None = None,
            peer_devices: ta.Sequence[str | torch.device] = (),
            quant_native: bool = False,
    ) -> None:
        super().__init__()

        def _norm_dev(d: str | torch.device) -> torch.device:
            td = torch.device(d)
            if td.type == 'cuda' and ta.cast('int | None', td.index) is None:
                return torch.device('cuda', torch.cuda.current_device())
            return td

        self.device = _norm_dev(device)
        self.peer_devices: tuple[torch.device, ...] = tuple(_norm_dev(d) for d in peer_devices)
        self.name = f'torch:{self.device}'
        self.capture_mode = capture_mode  # 'auto' (graph on cuda, plain elsewhere) | 'graph' | 'static' | 'plain'
        # run the step through torch.compile (inductor fuses the elementwise / norm / cast glue between the big kernels
        # into a few generated ones) before it is graph-captured; slow first call, cached on disk after
        self.compile = compile
        # torch.compiler cache artifacts (dynamo + inductor) persisted between processes, so a warm start is seconds
        # rather than the full re-trace; see save_compile_cache
        self.compile_cache = compile_cache
        self._cache_loaded = False
        # fused int4/int8 GEMV for quantized weights when the token count is small (decode / verify); prefill stays on
        # dequant + cuBLAS. None: on when cuda and triton import. True on CPU needs TRITON_INTERPRET=1.
        self.triton = (self.device.type == 'cuda' and HAVE_TRITON) if triton is None else (triton and HAVE_TRITON)
        # with the Triton kernels the decode attention reads `pos` itself (one graph for the whole capacity, cost
        # proportional to the sequence); without them the Decoder buckets the buffer by powers of two
        self.attn_bucketed = not self.triton
        self.attn_splits = 32
        # KV cache format: 'bf16' (the compute dtype, two arrays per attention layer) or 'fp8' (e4m3 codes with a
        # float32 scale per position and kv head, four arrays: half the bytes, the same for prefix snapshots)
        if kv_dtype not in ('bf16', 'fp8'):
            raise ValueError(kv_dtype)
        self.kv_dtype = kv_dtype
        # the fused small pieces (torch_fused.py) in place of their composed forms. None: on with the Triton kernels.
        # Off, a step is the composed operations: what the fused ones are measured against, in time as in value.
        self.fused = self.triton if fused is None else (fused and self.triton)
        if self.triton:
            ensure_kernels()  # jit now (imports triton): the wrappers must find real JITFunctions when traced
            ensure_fused_kernels()
        self.triton_max_m = triton_max_m
        # a plain weight's product with one row through the Triton GEMV (torch_fused.py) up to this many output rows:
        # past them (an output head) cuBLAS is at the memory's bandwidth already
        self.dense_gemv_max_rows = 8192
        self.triton_block_n = triton_block_n
        self.gemv_tuned: GemvTable = dict(gemv_tuned or {})  # per-shape GEMV configs (entrypoints/tune, load_tuned)
        # on-device quantizer search (faster, not byte-identical across machines)
        self._quant_native = bool(quant_native)
        # When set (None = keep experts resident on device), microscaled experts live in pinned host RAM with a GPU LRU
        # slot cache sized to `expert_cache_gib` GiB across all offloaded matrices (< 0 = auto-size from free VRAM).
        self.expert_cache_gib = expert_cache_gib
        self._offloaded_experts: list[OffloadedMicroscaledExperts] = []
        self._offload_staging: PinnedStagingRing | None = (
            PinnedStagingRing(self.device)
            if expert_cache_gib is not None and self.device.type == 'cuda' else
            None
        )
        self._expert_caches_ready = False
        self._expert_groups: list[ExpertLruGroup] = []
        self._gpu_hits_slab: torch.Tensor | None = None
        self._gpu_e2s_slab: torch.Tensor | None = None
        self._pin_hits_slab: torch.Tensor | None = None
        self._pin_e2s_slab: torch.Tensor | None = None
        self._copy_stream: torch.cuda.Stream | None = None
        self._pcie_gbps: float = 0.0
        self._adapt_step: int = 0
        self._adapt_period: int = 2
        self._adapt_cursor: int = 0
        self._offload_touched: bool = False
        self._graph_recorder: ta.Any = None
        self._peers: tuple[TorchOps, ...] = tuple(
            TorchOps(
                d,
                capture_mode=capture_mode,
                triton=triton,
                triton_max_m=triton_max_m,
                triton_block_n=triton_block_n,
                gemv_tuned=gemv_tuned,
                compile=compile,
                compile_cache=compile_cache,
                kv_dtype=kv_dtype,
                fused=fused,
                expert_cache_gib=expert_cache_gib,
                quant_native=quant_native,
            )
            for d in self.peer_devices
        )
        if self._peers:
            self.name = 'torch:' + ','.join([str(self.device), *(str(p.device) for p in self._peers)])

    @property
    def quant_native(self) -> bool:
        return self._quant_native

    @quant_native.setter
    def quant_native(self, value: bool) -> None:
        v = bool(value)
        self._quant_native = v
        for peer in self._peers:
            peer.quant_native = v

    def register_extension(self, base, impl) -> None:
        super().register_extension(base, impl)
        for peer in self._peers:
            peer.register_extension(base, impl)

    def dtype(self, name):
        return dtypes()[name]

    # Host arrays up to this size go to a CUDA device through pinned memory, without waiting. A plain `.to(device)`
    # is a blocking copy: it waits for everything queued on the GPU first, and the small arrays made mid-generation
    # -- a prompt-lookup round's drafts, a grammar's mask rows, a token id -- are made while the draft head's refresh
    # is queued and the next launch is waiting on the host. (Weights are larger, loaded once, and not worth pinning.)
    ASYNC_ARRAY_BYTES: ta.ClassVar[int] = 1 << 20

    def array(self, a, dtype=None):
        a = np.ascontiguousarray(a)
        if not a.flags.writeable:  # memmap-backed (gguf / safetensors) arrays: torch wants ownership
            a = a.copy()
        t = torch.from_numpy(a)
        if dtype is not None:
            t = t.to(dtype)
        if self.device.type == 'cuda' and 0 < t.numel() * t.element_size() <= self.ASYNC_ARRAY_BYTES:
            return t.pin_memory().to(self.device, non_blocking=True)
        return t.to(self.device)

    def numpy(self, x):
        return x.detach().float().cpu().numpy() if x.is_floating_point() else x.detach().cpu().numpy()

    def numpy_later(self, x):
        if x.device.type != 'cuda':
            return super().numpy_later(x)
        # a copy into pinned memory is queued like a kernel, and the event after it marks where to wait up to
        x = x.detach().float() if x.is_floating_point() else x.detach()
        host = torch.empty(x.shape, dtype=x.dtype, pin_memory=True)
        host.copy_(x, non_blocking=True)
        event = torch.cuda.Event()
        event.record()

        def get():
            event.synchronize()
            return host.numpy().copy()

        return get

    def cast(self, x, dtype):
        return x.to(dtype)

    def copy(self, x):
        # canonical strides, not clone()'s preserved ones: a [1, 1, H] slice of a [1, T, H] tensor counts as contiguous
        # (size-1 dims) and keeps its stride T * H, and a compiled step is guarded on its inputs' strides
        return x.clone(memory_format=torch.contiguous_format)

    def to_host(self, x):
        h = torch.empty(x.shape, dtype=x.dtype, device='cpu', pin_memory=(self.device.type == 'cuda'))
        h.copy_(x)
        return h

    def from_host(self, h):
        return h.to(self.device, non_blocking=True)

    def transfer(self, x):
        if self._graph_recorder is not None:
            return self._graph_recorder.transfer_many(self.device, (x,))[0]
        if isinstance(x, TorchQWeight):
            if x.q.device == self.device:
                return x
            return TorchQWeight(
                x.q.to(self.device),
                x.scale.to(self.device),
                x.bias.to(self.device),
                x.bits,
                x.group,
                x.shape,
            )
        if x.device == self.device:
            return x
        if self.device.type == 'cuda':
            with torch.cuda.device(self.device):
                return x.to(self.device, non_blocking=(x.device.type == 'cpu' and x.is_pinned()))
        return x.to(self.device)

    def transfer_many(self, xs):
        if self._graph_recorder is not None:
            return self._graph_recorder.transfer_many(self.device, xs)
        if self.device.type == 'cuda':
            with torch.cuda.device(self.device):
                return tuple(x if x.device == self.device else x.to(self.device) for x in xs)
        return tuple(x if x.device == self.device else x.to(self.device) for x in xs)

    def device_scope(self):
        if self.device.type == 'cuda':
            if self._graph_recorder is not None:
                self._graph_recorder.ensure_device(self.device)
            return torch.cuda.device(self.device)
        return contextlib.nullcontext()

    def stage_ops(self, num_layers: int, *, head_reserve_gib: float = 0.0) -> list[Ops] | None:
        if not self._peers or num_layers <= 0:
            return None
        all_ops: list[TorchOps] = [self, *self._peers]
        if num_layers < len(all_ops):
            all_ops = all_ops[:num_layers]
        bws: list[float] = []
        if self.expert_cache_gib is not None and len(all_ops) > 1:
            for o in all_ops:
                if o._pcie_gbps <= 0.0:  # noqa: SLF001
                    o._pcie_gbps = probe_pcie_h2d_gbps(o.device)  # noqa: SLF001
                bws.append(o._pcie_gbps)  # noqa: SLF001
            max_bw = max(bws) or 1.0
        else:
            bws = [1.0] * len(all_ops)
            max_bw = 1.0
        weights: list[float] = []
        for idx, (o, bw) in enumerate(zip(all_ops, bws)):
            if o.device.type == 'cuda':
                free_b, _ = torch.cuda.mem_get_info(o.device)
                # Reserve extra headroom on stage 0 (when hosting a resident MTP head) and on the tail GPU (lm_head +
                # logits), weighted by PCIe link bandwidth when offloading experts so slower links hold more slots.
                head_reserve = head_reserve_gib if idx == 0 and len(all_ops) > 1 else 0.0
                tail_reserve = 1.5 if idx == len(all_ops) - 1 and len(all_ops) > 1 else 0.0
                eff_gib = max(1.0, free_b / 2**30 - 2.0 - head_reserve - tail_reserve)
                weights.append(eff_gib * ((bw / max_bw) ** 0.35))
            else:
                weights.append(1.0)
        total_w = sum(weights)
        counts = [max(1, round(num_layers * w / total_w)) for w in weights]
        while sum(counts) > num_layers:
            idx = max(range(len(counts)), key=lambda i: counts[i])
            counts[idx] -= 1
        while sum(counts) < num_layers:
            idx = max(range(len(weights)), key=lambda i: weights[i] / max(counts[i], 1))
            counts[idx] += 1
        out: list[Ops] = []
        for o, c in zip(all_ops, counts):
            out.extend([o] * c)
        log.info(
            'layer pipeline split (%d layers): %s',
            num_layers,
            ', '.join(
                f'{o.device}={c} ({bw:.1f} GB/s)' if self.expert_cache_gib is not None else f'{o.device}={c}'
                for o, c, bw in zip(all_ops, counts, bws)
            ),
        )
        return out

    def zeros(self, shape, dtype):
        return torch.zeros(shape, dtype=dtype, device=self.device)

    def eval(self, *xs):
        if self.device.type == 'cuda':
            torch.cuda.synchronize(self.device)
            for p in self._peers:
                if p.device.type == 'cuda':
                    torch.cuda.synchronize(p.device)
        elif self.device.type == 'mps':
            torch.mps.synchronize()

    def nbytes(self, w):
        if isinstance(w, HostEmbeddingTable):
            return 0
        if isinstance(w, (
                TorchQWeight,
                TorchQExperts,
                TorchBlockFp8Experts,
                TorchMicroscaledWeight,
                TorchMicroscaledExperts,
                OffloadedMicroscaledExperts,
        )):
            return w.nbytes()
        return w.numel() * w.element_size()

    def reshape(self, x, shape):
        return x.reshape(shape)

    def transpose(self, x, axes):
        return x.permute(axes)

    def concat(self, xs, axis):
        return torch.cat(list(xs), dim=axis)

    # Spill multi-chunk prefill hidden buffers (`rows_buffer`, e.g. 1.25 GiB at 64K / 2.5 GiB at 128K on Flash-Next
    # with `--spec`) to pinned host RAM once they exceed this threshold so GPU 0 never OOMs at long contexts.
    rows_buffer_host_bytes: int = 512 << 20

    def rows_buffer(self, like, total):
        shape = (like.shape[0], total, *like.shape[2:])
        nbytes = like.element_size()
        for d in shape:
            nbytes *= d
        if like.is_cuda and nbytes > self.rows_buffer_host_bytes:
            return torch.empty(shape, dtype=like.dtype, device='cpu', pin_memory=True)
        return torch.empty(shape, dtype=like.dtype, device=like.device)

    def rows_write(self, buf, start, x):
        buf[:, start:start + x.shape[1]].copy_(x)
        return buf

    def rows_concat(self, a, b):
        if a.device == b.device:
            return torch.cat([a, b], dim=1)
        if b.device.type == 'cpu':
            return torch.cat([a.to('cpu'), b], dim=1)
        return torch.cat([a, b.to(a.device)], dim=1)

    def stack(self, xs, axis):
        return torch.stack(list(xs), dim=axis)

    def split(self, x, sizes, axis):
        return list(torch.split(x, list(sizes), dim=axis))

    def repeat(self, x, n, axis):
        return x.repeat_interleave(n, dim=axis)

    def arange(self, n):
        return torch.arange(n, dtype=torch.int32, device=self.device)

    def scalar(self, v):
        # filled on the device. Not `torch.tensor(v, device=...)`: that is a host tensor and a blocking copy of it,
        # which waits for everything queued on the GPU -- and a step's position is made between launches (the draft
        # head's k steps a round, each then waiting out the one before it, with the GPU idle while the host caught up)
        return torch.full((), v, dtype=torch.int32, device=self.device)

    def kv_write(self, buf, pos, x):
        # in place, so a captured graph keeps writing into the same storage
        buf.index_copy_(2, pos.reshape(1).to(torch.int64), x.to(buf.dtype))
        return buf

    def cumsum(self, x, axis):
        return torch.cumsum(x, dim=axis)

    def exp(self, x):
        return torch.exp(x)

    def rsqrt(self, x):
        return torch.rsqrt(x)

    def sum(self, x, axis, keepdims=False):
        return x.sum(dim=axis, keepdim=keepdims)

    def mean(self, x, axis, keepdims=False):
        return x.mean(dim=axis, keepdim=keepdims)

    def sigmoid(self, x):
        return torch.sigmoid(x)

    def softplus(self, x):
        return F.softplus(x)

    def silu(self, x):
        return F.silu(x)

    def softmax(self, x, axis):
        return torch.softmax(x, dim=axis)

    def softmax_topk(self, x, k, norm=True):
        if self.fused and x.is_cuda and 1 <= k <= 16 and x.shape[-1] <= 1024:
            return softmax_topk(x, k, norm)
        return super().softmax_topk(x, k, norm)

    def log(self, x):
        return torch.log(x)

    def tanh(self, x):
        return torch.tanh(x)

    # the fused small pieces (torch_fused.py): one launch each where the composed forms are a dozen or more

    def short_conv(self, x, hist, weight, *, scale, all_states=False):
        if not (self.fused and x.is_cuda and x.shape[0] == 1):
            return super().short_conv(x, hist, weight, scale=scale, all_states=all_states)
        return short_conv(x, hist, weight, scale, all_states)

    def short_conv_dynamic(self, x, hist, weight, dyn, *, scale, all_states=False):
        if not (self.fused and x.is_cuda and x.shape[0] == 1 and dyn.is_contiguous()):
            return super().short_conv_dynamic(x, hist, weight, dyn, scale=scale, all_states=all_states)
        return short_conv(x, hist, weight, scale, all_states, dyn=dyn)

    def sdpa_window_causal(self, q, k, v, scale, past, window):
        if self.triton and q.is_cuda and q.shape[2] > 1 and is_pow2(q.shape[-1]):
            return attn_prefill(q, k, v, scale, past, window=window)
        return super().sdpa_window_causal(q, k, v, scale, past, window)

    def sdpa_window(self, q, k, v, pos, *, scale, window):
        if self.triton and q.is_cuda and is_pow2(q.shape[-1]):
            base = pos * 0
            return attn_window_decode(
                q,
                k.contiguous(),
                v.contiguous(),
                base,
                int(k.shape[2]),
                pos,
                scale,
                window,
                splits=min(self.attn_splits, 8),
            )
        return super().sdpa_window(q, k, v, pos, scale=scale, window=window)

    def sdpa_window_at(self, q, state, base, slots, pos, *, scale, window):
        if self.triton and q.is_cuda and is_pow2(q.shape[-1]):
            if len(state) == 2:
                return attn_window_decode(
                    q,
                    state[0],
                    state[1],
                    base,
                    slots,
                    pos,
                    scale,
                    window,
                    splits=min(self.attn_splits, 8),
                )
            kq, ks, vq, vs = state
            return attn_window_decode(
                q,
                kq,
                vq,
                base,
                slots,
                pos,
                scale,
                window,
                splits=min(self.attn_splits, 8),
                ks=ks,
                vs=vs,
            )
        return super().sdpa_window_at(q, state, base, slots, pos, scale=scale, window=window)

    def sdpa_window_rel_at(self, q, state, base, slots, pos, *, scale, rel, rel_proj, sink, window):
        if not (
                self.fused and
                q.is_cuda and
                q.shape[0] == 1 and
                len(state) == 2 and
                isinstance(rel_proj, torch.Tensor) and
                is_pow2(q.shape[-1]) and
                is_pow2(rel_proj.shape[-1])
        ):
            return super().sdpa_window_rel_at(
                q,
                state,
                base,
                slots,
                pos,
                scale=scale,
                rel=rel,
                rel_proj=rel_proj,
                sink=sink,
                window=window,
            )
        return sdpa_window_rel(
            q,
            state[0],
            state[1],
            pos,
            scale,
            rel.contiguous(),
            rel_proj,
            sink,
            window,
            base=base.to(torch.int32),
            slots=slots,
        )

    # The queries the window kernel takes at a time. A step's few go whole. A prefill's go this many at a time, each
    # run against the keys it can see: the kernel scores every tile of the keys it is handed for every query, so a
    # long run of queries, whose windows cover different keys, would have most of its tiles see nothing.
    window_rel_rows: int = 256

    def sdpa_window_rel(self, q, k, v, pos, *, scale, rel, rel_proj, sink, window, more=()):
        if not (
                self.fused and
                q.is_cuda and
                q.shape[0] == 1 and
                isinstance(rel_proj, torch.Tensor) and
                is_pow2(q.shape[-1]) and
                is_pow2(rel_proj.shape[-1])
        ):
            return super().sdpa_window_rel(
                q,
                k,
                v,
                pos,
                scale=scale,
                rel=rel,
                rel_proj=rel_proj,
                sink=sink,
                window=window,
                more=more,
            )

        T = q.shape[2]
        N = k.shape[2]
        rel = rel.contiguous()
        if T <= self.window_rel_rows:
            return sdpa_window_rel(q, k.contiguous(), v.contiguous(), pos, scale, rel, rel_proj, sink, window, more)

        outs = []
        for a in range(0, T, self.window_rel_rows):
            b = min(a + self.window_rel_rows, T)
            lo = max(0, N - T + a - (window - 1))  # the first slot the run's first query sees
            hi = N - T + b
            outs.append(sdpa_window_rel(
                q[:, :, a:b],
                k[:, :, lo:hi].contiguous(),
                v[:, :, lo:hi].contiguous(),
                pos + a,
                scale,
                rel[a:b],
                rel_proj,
                sink[:, :, a:b],
                window,
                [(m[:, :, a:b], ls[:, :, a:b], o[:, :, a:b]) for m, ls, o in more],
            ))
        return torch.cat(outs, 2)

    def sqrt(self, x):
        return torch.sqrt(x)

    def maximum(self, x, v):
        return torch.clamp(x, min=v)

    def minimum(self, x, v):
        return torch.clamp(x, max=v)

    def argmax(self, x, axis):
        return torch.argmax(x, dim=axis).to(torch.int32)

    def amax(self, x, axis, keepdims=False):
        return torch.amax(x, dim=axis, keepdim=keepdims)

    def topk(self, x, k):
        v, i = torch.topk(x, k, dim=-1, sorted=True)
        return v, i.to(torch.int32)

    def seed(self, seed):
        self._gen = torch.Generator(device=self.device).manual_seed(seed)

    def random_uniform(self, shape):
        if not hasattr(self, '_gen'):
            self.seed(0)
        return torch.rand(shape, dtype=torch.float32, device=self.device, generator=self._gen)

    def index_add(self, x, idx, vals):
        return x.index_add(0, idx.to(torch.int64), vals.to(x.dtype))

    def select_at(self, x, i):
        if self.fused and x.is_cuda and i.is_cuda and i.ndim == 0:
            return select_at_row(x, i)
        return super().select_at(x, i)

    def select_at_into(self, dst, x, i):
        if (
                self.fused and
                x.is_cuda and
                dst.is_cuda and
                i.is_cuda and
                i.ndim == 0 and
                dst.is_contiguous() and
                dst.dtype == x.dtype and
                dst.shape == x.shape[1:]
        ):
            return select_at_row(x, i, out=dst)
        return super().select_at_into(dst, x, i)

    # weights

    def weight(self, w, dtype, name=None):
        a = np.ascontiguousarray(w)
        if not a.flags.writeable:
            a = a.copy()
        t = torch.from_numpy(a)
        if dtype is not None:
            t = t.to(dtype)
        return t.to(self.device)

    def qweight(self, qw: QWeight, dtype, name=None):
        return TorchQWeight(
            self.array(qw.q),
            self.array(qw.scale, dtype),
            self.array(qw.bias, dtype),
            qw.bits,
            qw.group,
            qw.shape,
        )

    def quantize(
            self,
            w,
            bits,
            group,
            dtype,
            search=True,
            name=None,
    ):
        """
        Quantize + adopt. The error-minimising search runs in the canonical numpy implementation (bit-identical on every
        machine and backend, so a parameter cache built here matches one built on a Mac) unless `quant_native` is set,
        which uses this on-device version instead: the same algorithm, a few seconds per 27B tensor faster, but
        reductions in GPU order, so not byte-for-byte the same codes. Plain min/max always runs on the device. Rows are
        processed in blocks of ~256 MB of float32 so a 5 GB output head does not need itself plus the search's
        temporaries resident at once.
        """

        if search and not self.quant_native:
            return self.qweight(quantize_np(w, bits, group, True), dtype)
        out, inn = w.shape
        if inn % group:
            raise ValueError(f'in_features {inn} not a multiple of group {group}')
        rows = max(64, (256 << 20) // (inn * 4))
        if out > rows:
            parts = [
                self.quantize(
                    w[r:r + rows],
                    bits,
                    group,
                    dtype,
                    search,
                )
                for r in range(0, out, rows)
            ]
            return TorchQWeight(
                torch.cat([p.q for p in parts], 0),
                torch.cat([p.scale for p in parts], 0),
                torch.cat([p.bias for p in parts], 0),
                bits,
                group,
                (out, inn),
            )
        qmax = (1 << bits) - 1
        g = self.array(np.ascontiguousarray(w), torch.float32).reshape(out, inn // group, group)
        lo = g.amin(-1)
        hi = g.amax(-1)
        scale = (hi - lo) / qmax
        scale = torch.where(scale == 0, torch.ones_like(scale), scale)
        bias = lo
        if search:
            mid = (hi + lo) * 0.5
            half = (hi - lo) * 0.5
            best_err = None
            best_q = None
            best_s = scale
            best_b = bias
            for shrink in SEARCH_SHRINKS:
                s = torch.clamp(2 * half * shrink / qmax, min=1e-12)
                b = mid - half * shrink
                q = torch.round((g - b[..., None]) / s[..., None]).clamp_(0, qmax)
                s2, b2, err = _refit_torch(g, q, s, b)
                if best_err is None:
                    best_err = err
                    best_q = q
                    best_s = s2
                    best_b = b2
                else:
                    better = err < best_err
                    best_err = torch.where(better, err, best_err)
                    best_q = torch.where(better[..., None], q, check.not_none(best_q))
                    best_s = torch.where(better, s2, best_s)
                    best_b = torch.where(better, b2, best_b)
            q = torch.round((g - best_b[..., None]) / best_s[..., None]).clamp_(0, qmax)
            s2, b2, err = _refit_torch(g, q, best_s, best_b)
            better = err < best_err
            qf = torch.where(better[..., None], q, check.not_none(best_q))
            scale = torch.where(better, s2, best_s)
            bias = torch.where(better, b2, best_b)
        else:
            qf = torch.round((g - bias[..., None]) / scale[..., None]).clamp_(0, qmax)
        q = qf.to(torch.uint8).reshape(out, inn)
        if bits == 4:
            q = q[:, 0::2] | (q[:, 1::2] << 4)
        return TorchQWeight(
            q.contiguous(),
            scale.to(dtype),
            bias.to(dtype),
            bits,
            group,
            (out, inn),
        )

    def head_rows(self, w, n):
        if isinstance(w, TorchMicroscaledWeight):
            return TorchMicroscaledWeight(
                fmt=w.fmt,
                codes=w.codes[:n],
                scales=w.scales[:n],
                scales_fp8=w.scales_fp8[:n] if w.scales_fp8 is not None else None,
                outer=w.outer,
                code_values=w.code_values,
                scale_values=w.scale_values,
                code_table=w.code_table,
                scale_table=w.scale_table,
                block=w.block,
                shape=(n, w.shape[1]),
            )
        if isinstance(w, TorchQWeight):
            return TorchQWeight(
                w.q[:n],
                w.scale[:n],
                w.bias[:n],
                w.bits,
                w.group,
                (n, w.shape[1]),
            )

        return w[:n]

    def export_qweight(self, w):
        if not isinstance(w, TorchQWeight):
            raise NotImplementedError
        return QWeight(
            w.q.cpu().numpy(),
            w.scale.float().cpu().numpy(),
            w.bias.float().cpu().numpy(),
            w.bits,
            w.group,
            w.shape,
        )

    def _quantize_groups_torch(self, g: torch.Tensor, bits: int, dtype, search: bool):
        """Quantize `[..., n_groups, group]` float32 tensor on device -> `(q_packed, scale, bias)`."""

        qmax = (1 << bits) - 1
        lo = g.amin(-1)
        hi = g.amax(-1)
        scale = (hi - lo) / qmax
        scale = torch.where(scale == 0, torch.ones_like(scale), scale)
        bias = lo
        if search:
            mid = (hi + lo) * 0.5
            half = (hi - lo) * 0.5
            best_err = None
            best_q = None
            best_s = scale
            best_b = bias
            for shrink in SEARCH_SHRINKS:
                s = torch.clamp(2 * half * shrink / qmax, min=1e-12)
                b = mid - half * shrink
                q = torch.round((g - b[..., None]) / s[..., None]).clamp_(0, qmax)
                s2, b2, err = _refit_torch(g, q, s, b)
                if best_err is None:
                    best_err = err
                    best_q = q
                    best_s = s2
                    best_b = b2
                else:
                    better = err < best_err
                    best_err = torch.where(better, err, best_err)
                    best_q = torch.where(better[..., None], q, check.not_none(best_q))
                    best_s = torch.where(better, s2, best_s)
                    best_b = torch.where(better, b2, best_b)
            q = torch.round((g - best_b[..., None]) / best_s[..., None]).clamp_(0, qmax)
            s2, b2, err = _refit_torch(g, q, best_s, best_b)
            better = err < best_err
            qf = torch.where(better[..., None], q, check.not_none(best_q))
            scale = torch.where(better, s2, best_s)
            bias = torch.where(better, b2, best_b)
        else:
            qf = torch.round((g - bias[..., None]) / scale[..., None]).clamp_(0, qmax)
        q = qf.to(torch.uint8).reshape(*g.shape[:-2], g.shape[-2] * g.shape[-1])
        if bits == 4:
            q = q[..., 0::2] | (q[..., 1::2] << 4)
        return q.contiguous(), scale.to(dtype).contiguous(), bias.to(dtype).contiguous()

    def qexperts(self, qe: QExperts, dtype, name=None):
        return TorchQExperts(
            q=self.weight(qe.q, torch.uint8),
            scale=self.weight(qe.scale, dtype),
            bias=self.weight(qe.bias, dtype),
            bits=qe.bits,
            group=qe.group,
            shape=(qe.shape[1], qe.shape[2]),
        )

    def quantize_experts(self, w, bits, group, dtype, search=True, name=None):
        if w.ndim != 3:
            raise ValueError(f'expected 3-D expert stack, got {w.shape}')
        E, N, K = w.shape
        if K % group:
            raise ValueError(f'in_features {K} not a multiple of group {group}')
        if search and not self.quant_native:
            return self.qexperts(quantize_experts_np(w, bits, group, True), dtype, name)

        chunk = max(1, min(E, (256 << 20) // max(1, N * K * 4)))
        qs: list[torch.Tensor] = []
        scs: list[torch.Tensor] = []
        bis: list[torch.Tensor] = []
        with self.device_scope():
            for e0 in range(0, E, chunk):
                e1 = min(e0 + chunk, E)
                g = self.weight(w[e0:e1], torch.float32).reshape(e1 - e0, N, K // group, group)
                q_p, s_p, b_p = self._quantize_groups_torch(g, bits, dtype, search)
                qs.append(q_p)
                scs.append(s_p)
                bis.append(b_p)
        return TorchQExperts(
            q=torch.cat(qs, dim=0),
            scale=torch.cat(scs, dim=0),
            bias=torch.cat(bis, dim=0),
            bits=bits,
            group=group,
            shape=(N, K),
        )

    def export_qexperts(self, w):
        if not isinstance(w, TorchQExperts):
            raise NotImplementedError
        return QExperts(
            q=w.q.cpu().numpy(),
            scale=w.scale.float().cpu().numpy(),
            bias=w.bias.float().cpu().numpy(),
            bits=w.bits,
            group=w.group,
            shape=(int(w.q.shape[0]), w.shape[0], w.shape[1]),
        )

    def linear(self, x, w):
        if isinstance(w, TorchMicroscaledWeight):
            if self.triton and x.is_cuda and x.numel() // x.shape[-1] <= self.triton_max_m:
                return mlinear(
                    x,
                    w.codes,
                    w.scales,
                    w.outer,
                    w.code_table,
                    w.scale_table,
                    w.block,
                    w.shape,
                    scales_fp8=w.scales_fp8,
                )
            return self._linear_microscaled_dense(x, w)
        if isinstance(w, TorchQWeight):
            if self.triton and x.numel() // x.shape[-1] <= self.triton_max_m:
                launch = w.launch
                if launch is None:  # the first, eager call (compiled steps run once eagerly first: _DeferredCompile)
                    launch = w.launch = resolve_launch(
                        x,
                        w.q,
                        w.scale,
                        w.bias,
                        w.bits,
                        w.group,
                        w.shape,
                        block_n=self.triton_block_n,
                        tuned=self.gemv_tuned,
                    )
                return qlinear(
                    x,
                    w.q,
                    w.scale,
                    w.bias,
                    w.bits,
                    w.group,
                    w.shape,
                    launch=launch,
                )
            return self._linear_dense(x, w)
        if (
                self.fused and
                x.is_cuda and
                x.numel() == x.shape[-1] and
                w.dim() == 2 and
                w.shape[0] <= self.dense_gemv_max_rows and
                w.dtype == x.dtype and
                w.is_contiguous()
        ):
            return dense_gemv(x, w)  # (a step's one token)
        if (
                self.fused and
                x.is_cuda and
                w.dim() == 2 and
                w.dtype == x.dtype and
                w.is_contiguous() and
                w.shape[1] <= DENSE_ROWS_MAX_K
        ):
            rows = x.numel() // x.shape[-1]
            if dense_rows_pays(rows, w.shape[0]):
                # (a speculative round's rows)
                return dense_rows(x.reshape(rows, x.shape[-1]), w).reshape(*x.shape[:-1], w.shape[0])
        return F.linear(x, w)

    def _linear_dense(self, x, w, chunk_rows=16384):
        """
        A quantized weight against many rows (a prefill chunk): dequantized, 16384 output rows at a time (the 27B's
        output head whole would be 2.5 GB), and matmul'd by cuBLAS. With Triton the dequantization is one fused pass
        (torch_triton.dequantize: a fifth of the composed tensor ops' time, and computed in float32 like the GEMV
        kernels' use of the same weight, where the composition rounds to the compute dtype three times); without,
        TorchQWeight.dequant's composition.
        """

        if not (self.triton and x.is_cuda):
            return w.linear(x, chunk_rows)

        n, k = w.shape
        outs = []
        for i in range(0, n, chunk_rows):
            j = min(i + chunk_rows, n)
            dense = dequantize(w.q[i:j], w.scale[i:j], w.bias[i:j], w.bits, w.group, (j - i, k), x.dtype)
            outs.append(F.linear(x, dense))
        return outs[0] if len(outs) == 1 else torch.cat(outs, dim=-1)

    def _linear_microscaled_dense(self, x, w: TorchMicroscaledWeight, chunk_rows=16384):
        if not (self.triton and x.is_cuda):
            return w.linear(x, chunk_rows)
        n, k = w.shape
        outs = []
        for i in range(0, n, chunk_rows):
            j = min(i + chunk_rows, n)
            dense = mdequantize(
                w.codes[i:j],
                w.scales[i:j],
                w.outer,
                w.code_table,
                w.scale_table,
                w.block,
                (j - i, k),
                x.dtype,
            )
            outs.append(F.linear(x, dense))
        return outs[0] if len(outs) == 1 else torch.cat(outs, dim=-1)

    def embedding(self, ids, w, dtype):
        if isinstance(w, TorchMicroscaledWeight):
            return w.dequant_rows(dtype, ids.reshape(-1)).reshape(*ids.shape, w.shape[1])
        if isinstance(w, TorchQWeight):
            return w.dequant(dtype, ids.reshape(-1)).reshape(*ids.shape, w.shape[1])
        return F.embedding(ids, w).to(dtype)

    # fused overrides

    def rms_norm(
            self,
            x,
            w,
            eps,
    ):
        if w.dim() > 1:  # a weight per group (see Ops.rms_norm): F.rms_norm takes one for the normalized dim only
            return super().rms_norm(x, w, eps)
        xf = x.float()
        return F.rms_norm(xf, (xf.shape[-1],), weight=w.float(), eps=eps).to(x.dtype)

    def sdpa_static(self, q, kbuf, vbuf, pos, ar, scale):
        if self.triton:
            return attn_decode(
                q,
                kbuf,
                vbuf,
                pos,
                scale,
                self.attn_splits,
            )
        return super().sdpa_static(
            q,
            kbuf,
            vbuf,
            pos,
            ar,
            scale,
        )

    # KV state format (see Ops.kv_arity): fp8 e4m3 codes + per-position scales when kv_dtype == 'fp8'

    FP8_MAX = 448.0  # e4m3's largest finite value

    @property
    def FP8(self):  # (a property: torch is imported lazily, so no class attribute may touch it)
        return torch.float8_e4m3fn

    @property
    def kv_arity(self):  # type: ignore[override]
        return 4 if self.kv_dtype == 'fp8' else 2

    def _fp8_quant(self, x):
        """[B, KV, T, D] -> (e4m3 codes, float32 scales [B, KV, T]) with one scale per position and kv head."""

        xf = x.float()
        amax = xf.abs().amax(-1)
        scale = (amax / self.FP8_MAX).clamp_min(1e-12)
        q = (xf / scale[..., None]).to(self.FP8)
        return q, scale

    def _fp8_dequant(self, q, scale, dtype):
        return (q.to(torch.float32) * scale[..., None]).to(dtype)

    def kv_new(self, k, v):
        if self.kv_dtype != 'fp8':
            return (k, v)
        kq, ks = self._fp8_quant(k)
        vq, vs = self._fp8_quant(v)
        return (kq, ks, vq, vs)

    def kv_adapt(self, state, dtype=None):
        """A state in this backend's format: (k, v) -> fp8 codes + scales, or fp8 -> (k, v) in `dtype`."""

        if len(state) == self.kv_arity:
            return state
        if self.kv_dtype == 'fp8' and len(state) == 2:
            return self.kv_new(state[0], state[1])
        if self.kv_dtype == 'bf16' and len(state) == 4:
            dt = dtype if dtype is not None else (torch.bfloat16 if self.device.type != 'cpu' else torch.float32)
            return (self._fp8_dequant(state[0], state[1], dt), self._fp8_dequant(state[2], state[3], dt))
        raise ValueError(f'cannot adapt a {len(state)}-array KV state to kv_dtype={self.kv_dtype}')

    def expert_weights(self, parts):
        flat = [w for p in parts for w in p]
        if not all(isinstance(w, TorchQWeight) for w in flat):
            dense = [[w.dequant(self.dtype('f32')) if isinstance(w, TorchQWeight) else w for w in p] for p in parts]
            return super().expert_weights(dense)
        bits, group = flat[0].bits, flat[0].group
        if any(w.bits != bits or w.group != group for w in flat):
            raise ValueError('experts quantized at different widths or groups cannot be stacked')
        experts = [
            (torch.cat([w.q for w in p], 0), torch.cat([w.scale for w in p], 0), torch.cat([w.bias for w in p], 0))
            for p in parts
        ]
        return TorchQExperts(
            q=torch.stack([e[0] for e in experts], 0),
            scale=torch.stack([e[1] for e in experts], 0),
            bias=torch.stack([e[2] for e in experts], 0),
            bits=bits,
            group=group,
            shape=(sum(w.shape[0] for w in parts[0]), parts[0][0].shape[1]),
        )

    def _init_expert_caches(self) -> None:
        """
        Pair co-routed offloaded expert matrices (e.g. a layer's `gate_up` and `down`) into shared `ExpertLruGroup`s
        and allocate proportional GPU LRU slot caches across all registered `OffloadedMicroscaledExperts`.
        """

        for p in self._peers:
            p._init_expert_caches()  # noqa: SLF001

        if self._expert_caches_ready or not self._offloaded_experts:
            return
        self._expert_caches_ready = True

        # Pair matrices sharing `<prefix>.gate_up`/`.down` or `<prefix>.w1`/`.w2` so each layer pays one host sync &
        # H2D DMA.
        by_prefix: dict[str, list[OffloadedMicroscaledExperts]] = {}
        ungrouped: list[OffloadedMicroscaledExperts] = []
        for w in self._offloaded_experts:
            if w.name and w.name.endswith(('.gate_up', '.down', '.w1', '.w2')):
                prefix = w.name.rsplit('.', 1)[0]
                by_prefix.setdefault(prefix, []).append(w)
            else:
                ungrouped.append(w)

        groups: list[ExpertLruGroup] = []
        for members in by_prefix.values():
            if len(members) > 1 and len({m.num_experts for m in members}) == 1:
                g = ExpertLruGroup(members)
                for m in members:
                    m.group = g
                groups.append(g)
            else:
                ungrouped.extend(members)
        for w in ungrouped:
            g = ExpertLruGroup((w,))
            w.group = g
            groups.append(g)

        budget_gib = self.expert_cache_gib
        if budget_gib is None:
            budget_bytes = 0
        elif budget_gib < 0:
            if self.device.type == 'cuda':
                torch.cuda.empty_cache()
                free_b, total_b = torch.cuda.mem_get_info(self.device)
                headroom_gib = min(3.4, max(2.6, (total_b / 2**30) * 0.11))
                budget_bytes = max(1 << 30, int(free_b) - int(headroom_gib * (1 << 30)))
            else:
                budget_bytes = 1 << 30
        else:
            budget_bytes = int(budget_gib * (1 << 30))

        bytes_per_slot_all = sum(w.per_expert_bytes() for w in self._offloaded_experts)
        slots = max(16, budget_bytes // max(1, bytes_per_slot_all)) if budget_bytes > 0 else 16
        for g in groups:
            g.alloc_cache(slots)
        if self.device.type == 'cuda' and groups:
            max_e = max(g.num_experts for g in groups)
            with torch.cuda.device(self.device):
                gpu_hits_slab = torch.zeros((len(groups), max_e), dtype=torch.int32, device=self.device)
                gpu_e2s_slab = torch.full((len(groups), max_e), -1, dtype=torch.int32, device=self.device)
            pin_hits_slab = torch.empty((len(groups), max_e), dtype=torch.int32, pin_memory=True)
            pin_e2s_slab = torch.full((len(groups), max_e), -1, dtype=torch.int32, pin_memory=True)
            for idx_g, g in enumerate(groups):
                g.attach_slabs(
                    gpu_hits_slab[idx_g, :g.num_experts],
                    gpu_e2s_slab[idx_g, :g.num_experts],
                    pin_hits_slab[idx_g, :g.num_experts],
                    pin_e2s_slab[idx_g, :g.num_experts],
                )
            with torch.cuda.device(self.device):
                gpu_e2s_slab.copy_(pin_e2s_slab, non_blocking=True)
            self._gpu_hits_slab = gpu_hits_slab
            self._gpu_e2s_slab = gpu_e2s_slab
            self._pin_hits_slab = pin_hits_slab
            self._pin_e2s_slab = pin_e2s_slab
        self._expert_groups = groups

        total_cache = sum(w.cache_bytes() for w in self._offloaded_experts)
        total_host = sum(w.nbytes() for w in self._offloaded_experts)
        zc_mode = (
            'zero-copy tiered'
            if self.triton and all(w.zero_copy_ready for w in self._offloaded_experts) else
            'staged LRU'
        )
        log.info(
            'offloaded experts (%s): %d matrices in %d groups (%.2f GiB host RAM), '
            'GPU cache %d/%d slots/matrix (%.2f GiB on %s)',
            zc_mode,
            len(self._offloaded_experts),
            len(groups),
            total_host / 2**30,
            self._offloaded_experts[0].cache_slots,
            self._offloaded_experts[0].num_experts,
            total_cache / 2**30,
            self.device,
        )

    def _collect_expert_groups(self) -> list[ExpertLruGroup]:
        seen: set[int] = set()
        out: list[ExpertLruGroup] = []
        for w in self._offloaded_experts:
            g = w.group
            if g is not None and id(g) not in seen:
                seen.add(id(g))
                out.append(g)
        return out

    def _reset_expert_hit_counters(self) -> None:
        for o in (self, *self._peers):
            groups = o._collect_expert_groups()  # noqa: SLF001
            use_slab = o._gpu_e2s_slab is not None and o._pin_e2s_slab is not None  # noqa: SLF001
            dirty = False
            for g in groups:
                g.reset_hit_counters()
                if g.commit_ready_promotions(wait=False, sync_e2s=not use_slab):
                    dirty = True
            if dirty and use_slab:
                with torch.cuda.device(o.device):
                    dst_e2s = check.not_none(o._gpu_e2s_slab)  # noqa: SLF001
                    src_e2s = check.not_none(o._pin_e2s_slab)  # noqa: SLF001
                    dst_e2s.copy_(src_e2s, non_blocking=True)

    def finish_prefill(self) -> None:
        """
        After a short/medium prompt prefill (`R <= offloaded_gemv_max_rows`) that took the zero-copy tiered expert
        kernel, bulk-read accumulated prompt hit counts and launch bounded `log1p`-scored async promotions on
        `copy_stream` so cold first turns start warmer without swamping decode LFU scores.
        """

        all_ops = [self, *self._peers]
        dev_groups: list[tuple[TorchOps, list[ExpertLruGroup]]] = []
        for o in all_ops:
            if o.device.type != 'cuda':
                continue
            groups = [
                g for g in o._collect_expert_groups()  # noqa: SLF001
                if g.gpu_hits is not None and g.cache_slots < g.num_experts
            ]
            if groups:
                dev_groups.append((o, groups))
        if not dev_groups:
            return

        for o, groups in dev_groups:
            if o._gpu_hits_slab is not None and o._pin_hits_slab is not None:  # noqa: SLF001
                with torch.cuda.device(o.device):
                    o._pin_hits_slab.copy_(o._gpu_hits_slab, non_blocking=True)  # noqa: SLF001
                    o._gpu_hits_slab.zero_()  # noqa: SLF001
            else:
                for g in groups:
                    g.queue_hits_read()

        for o, groups in dev_groups:
            with torch.cuda.device(o.device):
                torch.cuda.current_stream(o.device).synchronize()
            use_slab = o._gpu_e2s_slab is not None and o._pin_e2s_slab is not None  # noqa: SLF001
            dev_hits = int(o._pin_hits_slab.numpy().sum()) if o._pin_hits_slab is not None else 1  # noqa: SLF001
            if dev_hits == 0:
                dirty = False
                for g in groups:
                    if g.commit_ready_promotions(wait=False, sync_e2s=not use_slab):
                        dirty = True
                if dirty and use_slab:
                    with torch.cuda.device(o.device):
                        dst_e2s = check.not_none(o._gpu_e2s_slab)  # noqa: SLF001
                        src_e2s = check.not_none(o._pin_e2s_slab)  # noqa: SLF001
                        dst_e2s.copy_(src_e2s, non_blocking=True)
                continue

            if o._pcie_gbps <= 0.0:  # noqa: SLF001
                o._pcie_gbps = probe_pcie_h2d_gbps(o.device)  # noqa: SLF001

            n_g = len(groups)
            # Prioritize untouched (score == 0) cold-start slots without decaying warm decode scores: cold prompts
            # warm up to 12 experts/layer asynchronously (~4 ms on copy_stream, overlapped with MTP prefill), while
            # already-warm decode caches only replace truly stale slots (v_score near 0) for heavily hit prompt experts.
            dev_budget = max(n_g * 4, min(n_g * 12, int(o._pcie_gbps * 22.0)))  # noqa: SLF001
            per_layer = 12
            start = o._adapt_cursor % n_g  # noqa: SLF001
            pending: list[tuple[ExpertLruGroup, list[tuple[int, int]]]] = []
            any_e2s_dirty = False
            last_offset = -1

            for offset in range(n_g):
                g = groups[(start + offset) % n_g]
                k_allow = min(per_layer, dev_budget) if dev_budget > 0 else 0
                planned, dirty = g.apply_hits_and_plan(
                    decay=1.0,
                    allow_promote=k_allow > 0,
                    max_promote=k_allow,
                    margin=1.0,
                    ratio=2.0,
                    min_evict_score=2.0,
                    min_cand_score=1.0,
                    log_counts=True,
                    tally_stats=False,
                    sync_e2s=not use_slab,
                )
                if dirty:
                    any_e2s_dirty = True
                if planned:
                    dev_budget -= len(planned)
                    last_offset = offset
                    pending.append((g, planned))
            if last_offset >= 0:
                o._adapt_cursor = (start + last_offset + 1) % n_g  # noqa: SLF001

            if any_e2s_dirty and use_slab:
                with torch.cuda.device(o.device):
                    dst_e2s = check.not_none(o._gpu_e2s_slab)  # noqa: SLF001
                    src_e2s = check.not_none(o._pin_e2s_slab)  # noqa: SLF001
                    dst_e2s.copy_(src_e2s, non_blocking=True)

            if pending:
                if o._copy_stream is None:  # noqa: SLF001
                    o._copy_stream = torch.cuda.Stream(device=o.device)  # noqa: SLF001
                cs = o._copy_stream  # noqa: SLF001
                with torch.cuda.device(o.device):
                    unmap_ev = torch.cuda.Event()
                    unmap_ev.record(torch.cuda.current_stream(o.device))
                    cs.wait_event(unmap_ev)
                    for g, planned in pending:
                        g.enqueue_async_copies(planned, cs)
                    done_ev = torch.cuda.Event()
                    done_ev.record(cs)
                for g, planned in pending:
                    g.record_inflight(planned, done_ev)

    def _flush_expert_hit_stats(self) -> None:
        """Read any pending GPU hit counters into `w.hits`/`w.misses` without scheduling promotions."""

        all_ops = [self, *self._peers]
        queued: list[tuple[TorchOps, list[ExpertLruGroup]]] = []
        for o in all_ops:
            if o.device.type != 'cuda':
                continue
            groups = [g for g in o._collect_expert_groups() if g.gpu_hits is not None]  # noqa: SLF001
            if not groups:
                continue
            dirty = False
            for g in groups:
                if g.commit_ready_promotions(wait=True, sync_e2s=(o._gpu_e2s_slab is None)):  # noqa: SLF001
                    dirty = True
            if dirty and o._gpu_e2s_slab is not None and o._pin_e2s_slab is not None:  # noqa: SLF001
                with torch.cuda.device(o.device):
                    o._gpu_e2s_slab.copy_(o._pin_e2s_slab, non_blocking=True)  # noqa: SLF001
            if o._gpu_hits_slab is not None and o._pin_hits_slab is not None:  # noqa: SLF001
                with torch.cuda.device(o.device):
                    o._pin_hits_slab.copy_(o._gpu_hits_slab, non_blocking=True)  # noqa: SLF001
                    o._gpu_hits_slab.zero_()  # noqa: SLF001
            else:
                for g in groups:
                    g.queue_hits_read()
            queued.append((o, groups))
        for o, groups in queued:
            with torch.cuda.device(o.device):
                torch.cuda.current_stream(o.device).synchronize()
            for g in groups:
                g.apply_hits_and_plan(decay=1.0, allow_promote=False, sync_e2s=False)

    def _adapt_expert_caches(self) -> None:
        """
        Between-step adaptive hot-expert cache maintenance for zero-copy tiered experts. Uses one bulk D2H/H2D DMA per
        device via shared GPU/pinned slabs, auto-adjusts adaptation frequency between plain decode (T=1) and
        speculative verify (T>1), and distributes bounded async promotions breadth-first across all layers so no layer
        starves during topic shifts.
        """

        all_ops = [self, *self._peers]
        dev_groups: list[tuple[TorchOps, list[ExpertLruGroup]]] = []
        for o in all_ops:
            if o.device.type != 'cuda':
                continue
            groups = [
                g for g in o._collect_expert_groups()  # noqa: SLF001
                if g.gpu_hits is not None and g.cache_slots < g.num_experts
            ]
            if groups:
                dev_groups.append((o, groups))
        if not dev_groups:
            return

        self._adapt_step += 1
        if self._adapt_step % self._adapt_period != 0:
            for o, groups in dev_groups:
                dirty = False
                use_slab = o._gpu_e2s_slab is not None and o._pin_e2s_slab is not None  # noqa: SLF001
                for g in groups:
                    if g.commit_ready_promotions(wait=False, sync_e2s=not use_slab):
                        dirty = True
                if dirty and use_slab:
                    with torch.cuda.device(o.device):
                        dst_e2s = check.not_none(o._gpu_e2s_slab)  # noqa: SLF001
                        src_e2s = check.not_none(o._pin_e2s_slab)  # noqa: SLF001
                        dst_e2s.copy_(src_e2s, non_blocking=True)
            return

        # Bulk-read and zero GPU hit counters across all layers with one D2H copy per device.
        for o, groups in dev_groups:
            if o._gpu_hits_slab is not None and o._pin_hits_slab is not None:  # noqa: SLF001
                with torch.cuda.device(o.device):
                    o._pin_hits_slab.copy_(o._gpu_hits_slab, non_blocking=True)  # noqa: SLF001
                    o._gpu_hits_slab.zero_()  # noqa: SLF001
            else:
                for g in groups:
                    g.queue_hits_read()

        total_hits_all = 0
        total_groups_all = 0
        for o, groups in dev_groups:
            with torch.cuda.device(o.device):
                torch.cuda.current_stream(o.device).synchronize()
            if o._pcie_gbps <= 0.0:  # noqa: SLF001
                o._pcie_gbps = probe_pcie_h2d_gbps(o.device)  # noqa: SLF001

            use_slab = o._gpu_e2s_slab is not None and o._pin_e2s_slab is not None  # noqa: SLF001
            dev_hits = int(o._pin_hits_slab.numpy().sum()) if o._pin_hits_slab is not None else -1  # noqa: SLF001
            if dev_hits == 0:
                dirty = False
                for g in groups:
                    if g.commit_ready_promotions(wait=False, sync_e2s=not use_slab):
                        dirty = True
                if dirty and use_slab:
                    with torch.cuda.device(o.device):
                        dst_e2s = check.not_none(o._gpu_e2s_slab)  # noqa: SLF001
                        src_e2s = check.not_none(o._pin_e2s_slab)  # noqa: SLF001
                        dst_e2s.copy_(src_e2s, non_blocking=True)
                continue
            if dev_hits > 0:
                total_hits_all += dev_hits
            total_groups_all += len(groups)

            n_g = len(groups)
            # On T=1 plain decode (~20 ms/step), cap async promotions to ~2.5 ms of PCIe DMA so copy_stream stays
            # behind compute. On T>1 speculative rounds (~40-100 ms/round, 4-5x more routed experts/round), scale
            # budget so every layer can promote 1-2 hot cold-misses per round during topic shifts (warm rounds have
            # few qualifying misses and naturally issue near-zero DMA).
            if self._adapt_period == 1:
                dev_budget = max(n_g, min(n_g * 2, int(o._pcie_gbps * 3.5)))  # noqa: SLF001
                per_layer = 2
                decay = 0.92
                margin = 0.35
                ratio = 1.10
                min_evict_score = 1.5
            else:
                dev_budget = max(8, min(28, int(o._pcie_gbps * 1.1)))  # noqa: SLF001
                per_layer = 1
                decay = 0.88
                margin = 0.15
                ratio = 1.05
                min_evict_score = 0.0
            start = o._adapt_cursor % n_g  # noqa: SLF001
            pending: list[tuple[ExpertLruGroup, list[tuple[int, int]]]] = []
            any_e2s_dirty = False
            last_offset = -1

            # Breadth-first pass across layers so every layer adapts evenly without starving deeper layers.
            for offset in range(n_g):
                g = groups[(start + offset) % n_g]
                k_allow = min(per_layer, dev_budget) if dev_budget > 0 else 0
                planned, dirty = g.apply_hits_and_plan(
                    decay=decay,
                    allow_promote=k_allow > 0,
                    max_promote=k_allow,
                    margin=margin,
                    ratio=ratio,
                    min_evict_score=min_evict_score,
                    sync_e2s=not use_slab,
                )
                if dirty:
                    any_e2s_dirty = True
                if planned:
                    dev_budget -= len(planned)
                    last_offset = offset
                    pending.append((g, planned))
            if last_offset >= 0:
                o._adapt_cursor = (start + last_offset + 1) % n_g  # noqa: SLF001

            if any_e2s_dirty and use_slab:
                with torch.cuda.device(o.device):
                    dst_e2s = check.not_none(o._gpu_e2s_slab)  # noqa: SLF001
                    src_e2s = check.not_none(o._pin_e2s_slab)  # noqa: SLF001
                    dst_e2s.copy_(src_e2s, non_blocking=True)

            if pending:
                if o._copy_stream is None:  # noqa: SLF001
                    o._copy_stream = torch.cuda.Stream(device=o.device)  # noqa: SLF001
                cs = o._copy_stream  # noqa: SLF001
                with torch.cuda.device(o.device):
                    unmap_ev = torch.cuda.Event()
                    unmap_ev.record(torch.cuda.current_stream(o.device))
                    cs.wait_event(unmap_ev)
                    for g, planned in pending:
                        g.enqueue_async_copies(planned, cs)
                    done_ev = torch.cuda.Event()
                    done_ev.record(cs)
                for g, planned in pending:
                    g.record_inflight(planned, done_ev)

        if total_groups_all > 0 and total_hits_all > 0:
            avg_hits = total_hits_all / total_groups_all
            # Multi-token speculative verify steps (T > 1) accumulate >15 expert hits/layer/step -> adapt every round;
            # single-token decode (T = 1) accumulates ~10/layer/step -> adapt every 2 steps.
            self._adapt_period = 1 if avg_hits > 15.0 else 2

    def expert_cache_stats(self) -> dict[str, ta.Any]:
        """Aggregate hit/miss and VRAM statistics across all offloaded expert caches (including peer devices)."""

        self._flush_expert_hit_stats()
        all_ops = [self, *self._peers]
        all_ws = [w for o in all_ops for w in o._offloaded_experts]  # noqa: SLF001
        hits = sum(w.hits for w in all_ws)
        misses = sum(w.misses for w in all_ws)
        total = hits + misses
        per_dev = {
            str(o.device): (
                o._offloaded_experts[0].cache_slots if o._offloaded_experts else 0  # noqa: SLF001
            )
            for o in all_ops
            if o._offloaded_experts  # noqa: SLF001
        }
        return {
            'matrices': len(all_ws),
            'slots_per_matrix': all_ws[0].cache_slots if all_ws else 0,
            'slots_by_device': per_dev,
            'cache_gib': sum(w.cache_bytes() for w in all_ws) / 2**30,
            'host_gib': sum(w.nbytes() for w in all_ws) / 2**30,
            'hits': hits,
            'misses': misses,
            'hit_rate': (hits / total) if total else 0.0,
        }

    def microscaled_matrix(self, mm: MicroscaledMatrix, dtype, name=None):
        f32 = torch.float32
        fp4 = mm.fmt in ('nvfp4', 'mxfp4')
        e4m3_scale = mm.fmt == 'nvfp4'
        scale_values = e4m3_values() if e4m3_scale else pow2_scale_values()
        scales_u8 = self.array(mm.scales)
        scales_fp8 = scales_u8.view(self.FP8) if e4m3_scale else None
        return TorchMicroscaledWeight(
            fmt=mm.fmt,
            codes=self.array(mm.codes),
            scales=scales_u8,
            scales_fp8=scales_fp8,
            outer=self.array(mm.outer, f32) if mm.outer is not None else None,
            code_values=self.array(e2m1_pair_values() if fp4 else e4m3_values()[:, None], f32),
            scale_values=self.array(scale_values[:, None], f32),
            code_table=self.array(e2m1_values() if fp4 else e4m3_values(), f32),
            scale_table=self.array(scale_values, f32),
            block=mm.block,
            shape=mm.shape,
        )

    def microscaled(self, mw: MicroscaledWeight, dtype, name=None):
        if self.expert_cache_gib is not None:
            w = OffloadedMicroscaledExperts(mw, self.device, staging=self._offload_staging, name=name)
            self._offloaded_experts.append(w)
            self._expert_caches_ready = False
            return w

        f32 = torch.float32
        fp4 = mw.fmt in ('nvfp4', 'mxfp4')
        e4m3_scale = mw.fmt == 'nvfp4'
        scale_values = e4m3_values() if e4m3_scale else pow2_scale_values()
        return TorchMicroscaledExperts(
            fmt=mw.fmt,
            codes=self.array(mw.codes),
            scales=self.array(mw.scales),
            outer=self.array(mw.outer, f32) if mw.outer is not None else None,
            code_values=self.array(e2m1_pair_values() if fp4 else e4m3_values()[:, None], f32),
            scale_values=self.array(scale_values[:, None], f32),
            code_table=self.array(e2m1_values() if fp4 else e4m3_values(), f32),
            scale_table=self.array(scale_values, f32),
            block=mw.block,
            shape=(mw.shape[1], mw.shape[2]),
        )

    def block_fp8_experts(
            self,
            bw: BlockFp8Weight,
            dtype,
            *,
            bits: int | None = None,
            group: int = 64,
            search: bool = False,
            name: str | None = None,
    ):
        """
        Adopt 2-D block-scaled FP8 experts on CUDA in bounded chunks (peak temp ~400 MiB): decodes FP8 directly on
        the GPU and optionally affine-quantizes each chunk straight into `TorchQExperts` without materializing the
        full dense stack.
        """

        E, N, K = bw.shape
        if bits is None or bits >= 8:
            # FP8 is already 8 bits/param: keep the checkpoint's exact native codes and scales on bits=None or bits>=8.
            nb = self.device.type == 'cuda'
            codes_t = torch.from_numpy(bw.codes).to(self.device, non_blocking=nb).view(self.FP8)
            scale_t = torch.from_numpy(bw.scale_inv).to(self.device, dtype=torch.float32, non_blocking=nb)
            return TorchBlockFp8Experts(
                codes=codes_t,
                scale_inv=scale_t,
                block_n=bw.block_n,
                block_k=bw.block_k,
                shape=(N, K),
            )

        if self.device.type != 'cuda':
            dense = bw.dequantize()
            if K % group == 0:
                return self.quantize_experts(dense, bits, group, dtype, search=search, name=name)
            return self.weight(dense, dtype, name)

        chunk = max(1, min(32, (256 << 20) // max(1, N * K * 4)))
        with torch.cuda.device(self.device):
            if K % group == 0:
                qs: list[torch.Tensor] = []
                scs: list[torch.Tensor] = []
                bis: list[torch.Tensor] = []
                for e0 in range(0, E, chunk):
                    e1 = min(e0 + chunk, E)
                    r_g = torch.from_numpy(bw.codes[e0:e1]).to(self.device, non_blocking=True)
                    r_g = r_g.view(self.FP8).float()
                    s_g = torch.from_numpy(bw.scale_inv[e0:e1]).to(self.device, non_blocking=True)
                    s_g = s_g.repeat_interleave(bw.block_n, dim=1)[:, :N].repeat_interleave(bw.block_k, dim=2)[:, :, :K]
                    g = (r_g * s_g).reshape(e1 - e0, N, K // group, group)
                    q_p, s_p, b_p = self._quantize_groups_torch(g, bits, dtype, search)
                    qs.append(q_p)
                    scs.append(s_p)
                    bis.append(b_p)
                return TorchQExperts(
                    q=torch.cat(qs, dim=0),
                    scale=torch.cat(scs, dim=0),
                    bias=torch.cat(bis, dim=0),
                    bits=bits,
                    group=group,
                    shape=(N, K),
                )

            out = torch.empty((E, N, K), dtype=dtype, device=self.device)
            for e0 in range(0, E, chunk):
                e1 = min(e0 + chunk, E)
                r_g = torch.from_numpy(bw.codes[e0:e1]).to(self.device, non_blocking=True)
                r_g = r_g.view(self.FP8).float()
                s_g = torch.from_numpy(bw.scale_inv[e0:e1]).to(self.device, non_blocking=True)
                s_g = s_g.repeat_interleave(bw.block_n, dim=1)[:, :N].repeat_interleave(bw.block_k, dim=2)[:, :, :K]
                out[e0:e1] = (r_g * s_g).to(dtype)
            return out

    def expert_dense(self, w, e, dtype):
        if isinstance(w, OffloadedMicroscaledExperts):
            return w.dequant_range(e, e + 1, dtype, triton=self.triton)[0]
        if isinstance(w, TorchQExperts) and self.triton and w.q.is_cuda:
            return dequantize(w.q[e], w.scale[e], w.bias[e], w.bits, w.group, w.shape, dtype)
        if isinstance(w, TorchBlockFp8Experts) and self.triton and w.codes.is_cuda:
            return fp8_block_dequantize(w.codes[e], w.scale_inv[e], w.block_n, w.block_k, w.shape, dtype)
        if isinstance(w, TorchMicroscaledExperts) and self.triton and w.codes.is_cuda:
            return mdequantize(
                w.codes[e],
                w.scales[e],
                w.outer[e:e + 1] if w.outer is not None else None,
                w.code_table,
                w.scale_table,
                w.block,
                w.shape,
                dtype,
            )
        if isinstance(w, (TorchQExperts, TorchBlockFp8Experts, TorchMicroscaledExperts)):
            return w.dequant(dtype, torch.full((1,), e, dtype=torch.int64, device=self.device))[0]
        return super().expert_dense(w, e, dtype)

    # The experts a prefill decodes to dense at a time (`expert_linear_grouped`): one launch writes that many, and
    # what they take while their rows are multiplied is what a long prefill's peak grows by -- 0.34 GiB for 32 of
    # Inkling 2 Mini's larger matrix at bfloat16.
    microscaled_dense_stack: int = 32

    def expert_linear_grouped(self, rows, w, eids, x_div: int = 1):
        """
        For packed experts with the Triton kernels: the rows sorted by expert on the device, the experts decoded a
        run at a time in one launch each, and each expert present multiplied into its rows where they lie. (The
        composed form's decode and matmul per expert, with its slices and its concatenation, was a second of every
        prefill chunk on Inkling 2 Mini -- 12,288 experts a chunk over its 48 visits, bound by their launches.)
        """

        if isinstance(w, OffloadedMicroscaledExperts):
            if not self._expert_caches_ready:
                self._init_expert_caches()
            E = w.num_experts
            n = w.shape[0]
            ids = eids.to(torch.int64)
            order = torch.argsort(ids, stable=True)
            counts = torch.bincount(ids, minlength=E).tolist()
            sorted_rows = rows[order // x_div] if x_div > 1 else rows[order]
            out = torch.empty((ids.shape[0], n), dtype=rows.dtype, device=rows.device)

            offsets: list[tuple[int, int]] = []
            at = 0
            for c in counts:
                offsets.append((at, c))
                at += c

            group = w.group
            if group is not None:
                group.commit_ready_promotions(wait=True)

            e2s = group._expert_to_slot if (group is not None and w.slot_codes is not None) else None  # noqa: SLF001
            hot_eids: list[int] = []
            hot_slots: list[int] = []
            cold_eids: list[int] = []
            for e, c in enumerate(counts):
                if not c:
                    continue
                if e2s is not None and e2s[e] >= 0:
                    hot_eids.append(e)
                    hot_slots.append(e2s[e])
                else:
                    cold_eids.append(e)

            chunk = self.microscaled_dense_stack
            cold_chunks = [cold_eids[i:i + chunk] for i in range(0, len(cold_eids), chunk)]
            use_async_cold = bool(cold_chunks) and self.device.type == 'cuda' and w.host_pinned

            # Upload all hot/cold index arrays in one non-blocking transfer so chunks avoid per-chunk host syncs.
            n_hot = len(hot_eids)
            n_cold = len(cold_eids)
            idx_cat = [*hot_eids, *hot_slots, *cold_eids]
            if idx_cat:
                if self.device.type == 'cuda':
                    idx_gpu = torch.tensor(idx_cat, dtype=torch.int64, pin_memory=True).to(
                        self.device,
                        non_blocking=True,
                    )
                else:
                    idx_gpu = torch.tensor(idx_cat, dtype=torch.int64, device=self.device)
                hot_e_gpu = idx_gpu[:n_hot]
                hot_s_gpu = idx_gpu[n_hot:2 * n_hot]
                cold_e_gpu = idx_gpu[2 * n_hot:]
            else:
                hot_e_gpu = hot_s_gpu = cold_e_gpu = torch.empty((0,), dtype=torch.int64, device=self.device)

            # Start the first cold chunk's async H2D DMA on copy_stream right away so it overlaps with hot VRAM work.
            buf_c: list[torch.Tensor] = []
            buf_s: list[torch.Tensor] = []
            ready_ev: list[torch.cuda.Event] = []
            done_ev: list[torch.cuda.Event] = []
            if use_async_cold:
                if self._copy_stream is None:
                    self._copy_stream = torch.cuda.Stream(device=self.device)
                cs = self._copy_stream
                max_m = max(len(ch) for ch in cold_chunks)
                n_bufs = 2 if len(cold_chunks) > 1 else 1
                with torch.cuda.device(self.device):
                    for _ in range(n_bufs):
                        bc = torch.empty((max_m, *w.host_codes.shape[1:]), dtype=torch.uint8, device=self.device)
                        bs = torch.empty((max_m, *w.host_scales.shape[1:]), dtype=torch.uint8, device=self.device)
                        bc.record_stream(cs)
                        bs.record_stream(cs)
                        buf_c.append(bc)
                        buf_s.append(bs)
                        ready_ev.append(torch.cuda.Event())
                        done_ev.append(torch.cuda.Event())
                    w.copy_cold_ids_async(cold_chunks[0], buf_c[0], buf_s[0], cs)
                    ready_ev[0].record(cs)

            # 1. Compute all VRAM-resident hot experts directly from HBM (zero PCIe traffic).
            for i in range(0, n_hot, chunk):
                j_end = min(i + chunk, n_hot)
                he = hot_eids[i:j_end]
                dense = w.dequant_hot_slots(hot_e_gpu[i:j_end], hot_s_gpu[i:j_end], rows.dtype, triton=self.triton)
                for j, e in enumerate(he):
                    st_r, cnt_r = offsets[e]
                    torch.mm(sorted_rows[st_r:st_r + cnt_r], dense[j].T, out=out[st_r:st_r + cnt_r])
                del dense

            # 2. Plan prefill cache promotions after all hot experts have finished reading `slot_codes`.
            if group is not None and w is group.members[0]:
                group.plan_prefill_cache(counts)

            # 3. Compute only active cold experts with double-buffered async H2D DMA overlapped with decode + cuBLAS.
            if use_async_cold:
                cs = check.not_none(self._copy_stream)
                with torch.cuda.device(self.device):
                    cur_s = torch.cuda.current_stream(self.device)
                    n_bufs = len(buf_c)
                    c_pos = 0
                    for ci, ch in enumerate(cold_chunks):
                        b = ci % n_bufs
                        if ci + 1 < len(cold_chunks):
                            nb = (ci + 1) % n_bufs
                            if ci + 1 >= n_bufs:
                                cs.wait_event(done_ev[nb])
                            w.copy_cold_ids_async(cold_chunks[ci + 1], buf_c[nb], buf_s[nb], cs)
                            ready_ev[nb].record(cs)
                        cur_s.wait_event(ready_ev[b])
                        m = len(ch)
                        dense = w.decode_staged(
                            ch,
                            cold_e_gpu[c_pos:c_pos + m],
                            buf_c[b][:m],
                            buf_s[b][:m],
                            rows.dtype,
                            triton=self.triton,
                        )
                        c_pos += m
                        done_ev[b].record(cur_s)
                        for j, e in enumerate(ch):
                            st_r, cnt_r = offsets[e]
                            torch.mm(sorted_rows[st_r:st_r + cnt_r], dense[j].T, out=out[st_r:st_r + cnt_r])
                        del dense
            elif n_cold:
                for ch in cold_chunks:
                    dense = w.dequant_ids(ch, rows.dtype, triton=self.triton)
                    for j, e in enumerate(ch):
                        st_r, cnt_r = offsets[e]
                        torch.mm(sorted_rows[st_r:st_r + cnt_r], dense[j].T, out=out[st_r:st_r + cnt_r])
                    del dense

            del buf_c, buf_s, sorted_rows
            if group is not None:
                group.finish_prefill_member(w)
            return torch.empty_like(out).index_copy_(0, order, out)

        if isinstance(w, torch.Tensor) and w.dim() == 3 and rows.is_cuda and hasattr(torch, '_grouped_mm'):
            if rows.dtype in (torch.bfloat16, torch.float16, torch.float32):
                E = w.shape[0]
                ids = eids.to(torch.int64)
                order = torch.argsort(ids, stable=True)
                offs = torch.bincount(ids, minlength=E).cumsum(0, dtype=torch.int32)
                sorted_rows = rows[order // x_div] if x_div > 1 else rows[order]
                out = torch._grouped_mm(sorted_rows, w.to(rows.dtype).transpose(1, 2), offs=offs)  # noqa: SLF001
                return torch.empty_like(out).index_copy_(0, order, out)

        if not (
                isinstance(w, (TorchQExperts, TorchBlockFp8Experts, TorchMicroscaledExperts)) and
                self.triton and
                rows.is_cuda
        ):
            rows_exp = rows.repeat_interleave(x_div, 0) if x_div > 1 else rows
            return super().expert_linear_grouped(rows_exp, w, eids)

        if isinstance(w, TorchQExperts):
            E = w.q.shape[0]
        else:
            E = w.codes.shape[0]
        n, k = w.shape
        ids = eids.to(torch.int64)
        order = torch.argsort(ids, stable=True)
        counts_t = torch.bincount(ids, minlength=E)
        counts = counts_t.tolist()  # (read on the host: this is a prefill's)
        sorted_rows = rows[order // x_div] if x_div > 1 else rows[order]
        out = torch.empty((ids.shape[0], n), dtype=rows.dtype, device=rows.device)

        # Keep scratch <= ~256 MiB while amortizing dequant + grouped_mm launches (64 experts on Qwen4 = 256 MiB).
        elem_b = max(2, out.element_size())
        chunk = max(
            self.microscaled_dense_stack,
            min(E, (256 << 20) // max(1, n * k * elem_b)),
        )
        use_grouped_mm = hasattr(torch, '_grouped_mm') and rows.dtype in (torch.bfloat16, torch.float16, torch.float32)

        at = 0
        for e0 in range(0, E, chunk):
            e1 = min(e0 + chunk, E)
            tot = sum(counts[e0:e1])
            if not tot:
                continue
            if isinstance(w, TorchQExperts):
                dense = dequantize(w.q[e0:e1], w.scale[e0:e1], w.bias[e0:e1], w.bits, w.group, w.shape, rows.dtype)
            elif isinstance(w, TorchBlockFp8Experts):
                dense = fp8_block_dequantize(
                    w.codes[e0:e1],
                    w.scale_inv[e0:e1],
                    w.block_n,
                    w.block_k,
                    w.shape,
                    rows.dtype,
                )
            else:
                dense = mdequantize(
                    w.codes[e0:e1],
                    w.scales[e0:e1],
                    w.outer[e0:e1] if w.outer is not None else None,
                    w.code_table,
                    w.scale_table,
                    w.block,
                    w.shape,
                    rows.dtype,
                )
            if use_grouped_mm:
                offs = counts_t[e0:e1].cumsum(0, dtype=torch.int32)
                out[at:at + tot] = torch._grouped_mm(  # noqa: SLF001
                    sorted_rows[at:at + tot],
                    dense.transpose(1, 2),
                    offs=offs,
                )
                at += tot
            else:
                for e in range(e0, e1):
                    c = counts[e]
                    if c:
                        torch.mm(sorted_rows[at:at + c], dense[e - e0].T, out=out[at:at + c])
                        at += c

        return torch.empty_like(out).index_copy_(0, order, out)

    # With the Triton kernel a row costs the expert's own work and nothing else, so a prefill's rows go through it
    # too until they are so many that decoding each expert present once (`expert_linear_grouped`) is less: that
    # many rows an expert of the stack. Measured on Inkling 2 Mini's 128 experts (the 5090, seconds of a prefill):
    #
    #     tokens        16    64    128   256   384   512   768   1024
    #     by the row    0.11  0.11  0.17  0.36  0.54  0.72  1.09  1.48
    #     grouped       0.29  0.36  0.40  0.42  0.44  0.48  0.51  0.54
    #
    # They cross near 310 tokens, 19 rows an expert. (48 when the grouped path decoded and multiplied an expert at
    # a time and cost a second whatever the rows; and at 8, first set by guess, a 129-token prefill took 1.1 s
    # where a 128-token one took 0.2.)
    microscaled_gemv_rows_per_expert: int = 20

    # Experts held dense (a GGUF's that are in no packed format) have no kernel: a row's expert is gathered -- a copy
    # of it -- and multiplied. So many rows are gathered at once, and no more: a captured step keeps what it
    # allocated for as long as it lives, so gathering every row's expert in one go held rows x an expert's bytes in
    # every step captured (Inkling 2 Mini from a GGUF, 10 MiB an expert: 0.3 GiB in a four-row verify step, 2.5 in a
    # 32-token prefill step, and a server with a draft model and `--step-prefill-max` out of the card's memory on
    # its second request). A token's eight at a time, the step keeps 79 MiB whatever its rows.
    expert_gather_rows: int = 8

    # Max routed rows handled by the deduplicated zero-copy tiered GEMV kernel before switching to grouped dequant +
    # cuBLAS (beats grouped dequant + per-expert torch.mm up to ~200 tokens / 2048 routed rows with zero host syncs).
    offloaded_gemv_max_rows: int = 2048

    def expert_linear(self, x, w, eids, x_div=1):
        if isinstance(w, OffloadedMicroscaledExperts):
            if not torch.compiler.is_compiling():
                self._offload_touched = True
            if not self._expert_caches_ready:
                self._init_expert_caches()
            if w.zero_copy_ready and self.triton and x.is_cuda:
                if eids.shape[0] <= self.offloaded_gemv_max_rows:
                    group = w.group
                    if group is None:
                        raise RuntimeError('offloaded expert group not initialized')
                    # Record GPU hits on the group leader for both decode and short-prompt tiered prefill (R <= 2048);
                    # `finish_prefill()` consumes short-prompt hits with log1p scoring so they never swamp decode LFU.
                    hits = group.gpu_hits if (w is group.members[0]) else None
                    return mgemv_experts_tiered(
                        x,
                        eids.to(torch.int32),
                        group.gpu_e2s,  # type: ignore[arg-type]
                        w.slot_codes,  # type: ignore[arg-type]
                        w.slot_scales,  # type: ignore[arg-type]
                        w.gpu_outer,
                        w.host_ptrs,  # type: ignore[arg-type]
                        w.code_table,
                        w.scale_table,
                        w.block,
                        w.shape,
                        hits=hits,
                        x_div=x_div,
                    )
                return self.expert_linear_grouped(x, w, eids, x_div=x_div)
            if self._graph_recorder is not None and self.triton and x.is_cuda:
                slot_eids = self._graph_recorder.split(w, eids)
                return mgemv_experts(
                    x,
                    slot_eids,
                    check.not_none(w.slot_codes),
                    check.not_none(w.slot_scales),
                    w.slot_outer,
                    w.code_table,
                    w.scale_table,
                    w.block,
                    w.shape,
                    x_div=x_div,
                )
            if eids.shape[0] <= self.microscaled_gemv_rows_per_expert * w.num_experts:
                fetched = w.fetch_slots(eids)
                if fetched is not None:
                    sc, ss, so, slot_eids = fetched
                    if self.triton and x.is_cuda:
                        return mgemv_experts(
                            x,
                            slot_eids,
                            sc,
                            ss,
                            so,
                            w.code_table,
                            w.scale_table,
                            w.block,
                            w.shape,
                            x_div=x_div,
                        )
                    rows = x.repeat_interleave(x_div, 0) if x_div > 1 else x
                    dense = w._dequant_tensors(  # noqa: SLF001
                        sc[slot_eids.to(torch.int64)],
                        ss[slot_eids.to(torch.int64)],
                        so[slot_eids.to(torch.int64)] if so is not None else None,
                        x.dtype,
                    )
                    return (dense @ rows[:, :, None])[..., 0]
            return self.expert_linear_grouped(x, w, eids, x_div=x_div)

        if not isinstance(w, (TorchQExperts, TorchBlockFp8Experts, TorchMicroscaledExperts)):
            if (
                    isinstance(w, torch.Tensor) and
                    w.dim() == 3 and
                    x.is_cuda and
                    eids.shape[0] > self.expert_gather_max_rows
            ):
                return self.expert_linear_grouped(x, w, eids, x_div=x_div)
            rows = x.repeat_interleave(x_div, 0) if x_div > 1 else x
            n = self.expert_gather_rows
            if not (n < rows.shape[0] <= self.expert_gather_max_rows):
                return super().expert_linear(x, w, eids, x_div)
            return torch.cat([
                (w[eids[a:a + n]] @ rows[a:a + n, :, None])[..., 0]
                for a in range(0, rows.shape[0], n)
            ], 0)
        if isinstance(w, TorchQExperts) and self.triton and x.is_cuda:
            if eids.shape[0] <= self.microscaled_gemv_rows_per_expert * w.q.shape[0]:
                return qgemv_experts(
                    x,
                    eids.to(torch.int32),
                    w.q,
                    w.scale.to(x.dtype),
                    w.bias.to(x.dtype),
                    w.bits,
                    w.group,
                    w.shape,
                    x_div=x_div,
                )
            return self.expert_linear_grouped(x, w, eids, x_div=x_div)
        if isinstance(w, TorchBlockFp8Experts) and self.triton and x.is_cuda:
            if eids.shape[0] <= self.microscaled_gemv_rows_per_expert * w.codes.shape[0]:
                return fp8_block_gemv_experts(
                    x,
                    eids.to(torch.int32),
                    w.codes,
                    w.scale_inv,
                    w.block_n,
                    w.block_k,
                    w.shape,
                    x_div=x_div,
                )
            return self.expert_linear_grouped(x, w, eids, x_div=x_div)
        if isinstance(w, TorchMicroscaledExperts) and self.triton and x.is_cuda:
            if eids.shape[0] <= self.microscaled_gemv_rows_per_expert * w.codes.shape[0]:
                return mgemv_experts(
                    x,
                    eids.to(torch.int32),
                    w.codes,
                    w.scales,
                    w.outer,
                    w.code_table,
                    w.scale_table,
                    w.block,
                    w.shape,
                    x_div=x_div,
                )
            return self.expert_linear_grouped(x, w, eids, x_div=x_div)
        rows = x.repeat_interleave(x_div, 0) if x_div > 1 else x
        if rows.shape[0] > self.expert_gather_max_rows:
            return self.expert_linear_grouped(rows, w, eids)  # (a prefill's rows: expert by expert)
        return (w.dequant(x.dtype, eids) @ rows[:, :, None])[..., 0]

    def kv_gather(self, state, positions, dtype):
        if len(state) == 2:
            return state[0][0][:, positions], state[1][0][:, positions]
        kq, ks, vq, vs = (a[0][:, positions] for a in state)
        return self._fp8_dequant(kq, ks, dtype), self._fp8_dequant(vq, vs, dtype)

    def kv_dense(self, state, dtype):
        if len(state) == 2:
            return state[0], state[1]
        return self._fp8_dequant(state[0], state[1], dtype), self._fp8_dequant(state[2], state[3], dtype)

    def kv_concat(self, state, k, v):
        if self.kv_dtype != 'fp8':
            return super().kv_concat(state, k, v)
        if len(state) != 4:
            state = self.kv_adapt(state)
        kq, ks = self._fp8_quant(k)
        vq, vs = self._fp8_quant(v)
        return (
            torch.cat([state[0], kq], 2),
            torch.cat([state[1], ks], 2),
            torch.cat([state[2], vq], 2),
            torch.cat([state[3], vs], 2),
        )

    def kv_pad(self, state, capacity):
        out = []
        for a in state:
            n = a.shape[2]
            if n < capacity:
                shape = list(a.shape)
                shape[2] = capacity - n
                if a.dtype == self.FP8:
                    pad = torch.zeros(shape, dtype=torch.uint8, device=a.device).view(self.FP8)
                else:
                    pad = torch.zeros(shape, dtype=a.dtype, device=a.device)
                a = torch.cat([a, pad], 2)
            elif n > capacity:
                raise ValueError(f'KV longer ({n}) than capacity ({capacity})')
            out.append(a)
        return tuple(out)

    kv_in_place = True
    capture_sampling = True

    def kv_reserve(self, state, capacity, into=None):
        # index writes are in place here, so a prefill fills capacity buffers (the decoder's own, in the end)
        n = self.kv_len(state)
        if n >= capacity:
            return state
        if (
                into is not None and
                len(into) == len(state) and
                all(
                    d.shape[2] == capacity and d.dtype == s.dtype and d.device == s.device and
                    d.shape[:2] == s.shape[:2] and d.shape[3:] == s.shape[3:]
                    for d, s in zip(into, state)
                )
        ):
            # an earlier decoder's buffers: no allocation and no zero fill, just the state's own positions
            if n:
                for d, s in zip(into, state):
                    d[:, :, :n].copy_(s)
            return tuple(into)
        return self.kv_pad(state, capacity)

    def kv_write_state(self, state, pos, k, v):
        return self.kv_write_tokens(state, pos, k, v)

    def assign(self, dst, src):
        dst.copy_(src)
        return dst

    def kv_move(self, state, src, dst, n):
        for a in state:
            a[:, :, dst:dst + n] = a[:, :, src:src + n].clone()  # (a copy first: the two stretches may overlap)
        return state

    def kv_write_tokens(self, state, pos, k, v):
        # every position of the step in one indexed write per buffer (and one fp8 quantization): a T-token step made
        # T of each, per attention layer -- ~200 small kernels a speculative round on the 27B, and T-long chains of
        # in-place writes that torch.compile took minutes over past a dozen tokens
        if (
                self.kv_dtype != 'fp8' and
                self.fused and
                k.is_cuda and
                k.shape[0] == 1 and
                is_pow2(k.shape[-1]) and
                k.stride(3) == 1 and
                v.stride(3) == 1 and
                state[0].is_contiguous() and
                state[1].is_contiguous()
        ):
            kv_append(state[0], state[1], pos, k, v)
            return (state[0], state[1])

        idx = pos.reshape(1).to(torch.int64) + torch.arange(k.shape[2], device=k.device)
        if self.kv_dtype != 'fp8':
            kbuf, vbuf = state
            kbuf.index_copy_(2, idx, k.to(kbuf.dtype))
            vbuf.index_copy_(2, idx, v.to(vbuf.dtype))
            return (kbuf, vbuf)
        kq, ks = self._fp8_quant(k)
        vq, vs = self._fp8_quant(v)
        kbuf, ksb, vbuf, vsb = state
        # In place, same objects out. Item assignment with an index array is an index_put_ on the fp8 buffer itself,
        # which is the one indexed write that works here: index_copy_ has no float8 kernel (cpu or cuda), and writing
        # through a uint8 view of the buffer breaks torch.compile - inductor stores the view's bytes through the
        # buffer's own fp8-typed pointer, and Triton has no int -> fp8 value cast ('cannot cast uint8[..] to
        # fp8e4nv').
        kbuf[:, :, idx] = kq
        vbuf[:, :, idx] = vq
        ksb.index_copy_(2, idx, ks)
        vsb.index_copy_(2, idx, vs)
        return (kbuf, ksb, vbuf, vsb)

    def sdpa_state(self, q, state, scale, past):
        if len(state) == 2:
            return self.sdpa(
                q,
                state[0],
                state[1],
                scale,
                past,
            )
        kq, ks, vq, vs = state
        if self.triton and q.shape[2] > 1:
            return attn_prefill(
                q,
                kq,
                vq,
                scale,
                past,
                ks=ks,
                vs=vs,
            )
        return self.sdpa(
            q,
            self._fp8_dequant(kq, ks, q.dtype),
            self._fp8_dequant(vq, vs, q.dtype),
            scale,
            past,
        )

    def sdpa_static_state(self, q, state, pos, ar, scale):
        if len(state) == 2:
            return self.sdpa_static(q, state[0], state[1], pos, ar, scale)
        kq, ks, vq, vs = state
        if self.triton:
            return attn_decode(q, kq, vq, pos, scale, self.attn_splits, ks=ks, vs=vs)
        kd = self._fp8_dequant(kq, ks, q.dtype)
        vd = self._fp8_dequant(vq, vs, q.dtype)
        return super().sdpa_static(q, kd, vd, pos, ar, scale)

    def sdpa_causal_partials(self, q, k, v, last, scale):
        if not (self.triton and q.is_cuda):
            return super().sdpa_causal_partials(q, k, v, last, scale)

        # The decode attention kernel, which reads each query row's own keys and keeps no [T, L] of scores: a
        # prefill's rows at once. One split of the keys -- the splits are for a step's few rows to fill the device
        # with, and each costs a partial per row.
        T = q.shape[2]
        m, l, o = attn_decode_partials(
            q,
            k,
            v,
            torch.tensor(max(last, -T), dtype=torch.int32, device=q.device),
            scale,
            self.attn_splits if T <= 16 else 1,
        )
        return torch.clamp(m, min=-1e30), l, o  # (a row with no key: -inf from the kernel)

    def sdpa_static_rel(self, q, state, pos, ar, scale, rel, rel_proj, sink):
        if not (self.triton and q.is_cuda and isinstance(rel_proj, torch.Tensor)):
            return super().sdpa_static_rel(q, state, pos, ar, scale, rel, rel_proj, sink)
        return self.sdpa_static_rel_split(q, state, pos, scale, rel, rel_proj, sink)

    def sdpa_static_rel_split(self, q, state, pos, scale, rel, rel_proj, sink):
        """
        `sdpa_static_rel`, length-aware, in two parts whose softmax partials are merged with the sink. The keys at
        least E back carry no relative term: they go through the decode attention kernel at a position E earlier (row
        t then sees the keys up to pos - E + t, which are exactly those), reading the positions in use and no others.
        The E - 1 + T nearest are gathered and scored with the term, as a window E long: the window kernel's
        partials (torch_fused.py), a tile of them a set.
        """

        B, H, T, D = q.shape
        E = rel_proj.shape[0]

        if len(state) == 2:
            kbuf, vbuf = state
            ks = vs = None
        else:
            kbuf, ks, vbuf, vs = state
        far_pos = torch.clamp(pos - E, min=-T)
        m_far, l_far, o_far = attn_decode_partials(q, kbuf, vbuf, far_pos, scale, self.attn_splits, ks=ks, vs=vs)

        n = E - 1 + T
        far = [(m_far, l_far, o_far)]

        # (slot j of the near keys stands for position pos - (E - 1) + j: none where that is negative, and the
        # kernel leaves those, like the ones E or more back from a query, out -- and never reads them)
        if ks is None and self.fused and is_pow2(D) and is_pow2(rel_proj.shape[-1]) and kbuf.is_contiguous():
            # plain buffers: read where they lie
            base = (pos - (E - 1)).to(torch.int32)
            return sdpa_window_rel(q, kbuf, vbuf, pos, scale, rel, rel_proj, sink, E, far, base=base, slots=n)

        kpos = (pos.reshape(1) - (E - 1)) + torch.arange(n, device=q.device, dtype=torch.int32)
        kg, vg = self.kv_gather(state, torch.clamp(kpos, min=0), q.dtype)  # [KV, n, D]
        return sdpa_window_rel(q, kg[None], vg[None], pos, scale, rel, rel_proj, sink, E, far)

    def index_mask(self, idx, valid, width):
        m = torch.zeros((*idx.shape[:-1], width), dtype=torch.bool, device=idx.device)
        m.scatter_(-1, idx.to(torch.int64), valid.bool())
        return m

    def sdpa_masked(self, q, k, v, scale, keep):
        if not q.is_cuda:
            return super().sdpa_masked(q, k, v, scale, keep)
        return F.scaled_dot_product_attention(
            q,
            k,
            v,
            attn_mask=keep.bool()[:, None],
            scale=scale,
            enable_gqa=(k.shape[1] != q.shape[1]),
        )

    def sdpa_gathered(self, q, state, pos, ok, scale):
        if (
                self.fused and
                q.is_cuda and
                q.shape[0] == 1 and
                is_pow2(q.shape[-1])
        ):
            if len(state) == 2 and state[0].stride(3) == 1 and state[1].stride(3) == 1:
                return sdpa_gathered(q, state[0], state[1], pos, ok, scale)
            if len(state) == 4 and state[0].stride(3) == 1 and state[2].stride(3) == 1:
                return sdpa_gathered(q, state[0], state[2], pos, ok, scale, ks=state[1], vs=state[3])
        return super().sdpa_gathered(q, state, pos, ok, scale)

    def sdpa(
            self,
            q,
            k,
            v,
            scale,
            past,
    ):
        B, H, T, D = q.shape
        KV = k.shape[1]
        L = k.shape[2]
        if self.triton and T > 1:
            # flash-attention with the KV offset: no [T, L] mask, no key blocks above the diagonal, GQA by index
            return attn_prefill(q, k, v, scale, past)
        if KV != H:
            k = k.repeat_interleave(H // KV, dim=1)
            v = v.repeat_interleave(H // KV, dim=1)
        if T == 1:
            return F.scaled_dot_product_attention(q, k, v, scale=scale)
        if past == 0:
            return F.scaled_dot_product_attention(q, k, v, is_causal=True, scale=scale)
        mask = torch.ones(T, L, dtype=torch.bool, device=q.device).tril(diagonal=past)
        return F.scaled_dot_product_attention(q, k, v, attn_mask=mask, scale=scale)

    def conv1d_causal(self, x, w):
        return F.conv1d(x, w[:, None, :], groups=w.shape[0])

    def compile_fn(self, fn):
        if not self.compile:
            return fn
        if self._offloaded_experts or any(p._offloaded_experts for p in self._peers):  # noqa: SLF001
            self._init_expert_caches()
        if self.compile_cache and not self._cache_loaded:
            self._cache_loaded = True
            load_compile_cache(self.compile_cache)
        return _DeferredCompile(fn)

    def save_compile_cache(self) -> str | None:
        if self.compile and self.compile_cache and save_compile_cache(self.compile_cache):
            return self.compile_cache
        return None

    def _capture(self, fn, carry=None):
        mode = self.capture_mode
        if mode == 'auto':
            mode = 'graph' if self.device.type == 'cuda' else 'plain'
        if mode == 'plain':
            return fn
        all_ops = [self, *self._peers]
        has_offload = any(o._offloaded_experts for o in all_ops)  # noqa: SLF001
        if has_offload:
            self._init_expert_caches()
        needs_host_split = any(
            not (w.zero_copy_ready and o.triton)
            for o in all_ops
            for w in o._offloaded_experts  # noqa: SLF001
        )
        pre_replay = self._adapt_expert_caches if (has_offload and not needs_host_split and mode == 'graph') else None
        on_warmup_done = self._reset_expert_hit_counters if has_offload else None
        state_token: ta.Callable[[], ta.Any] | None = None
        on_warmup_begin: ta.Callable[[], None] | None = None
        check_offload: ta.Callable[[], bool] | None = None
        if has_offload:
            def _begin_warmup() -> None:
                for o in all_ops:
                    o._offload_touched = False  # noqa: SLF001

            def _check_offload() -> bool:
                return any(o._offload_touched for o in all_ops)  # noqa: SLF001

            on_warmup_begin = _begin_warmup
            check_offload = _check_offload

            def _slot_token() -> tuple[int, ...]:
                return tuple(
                    w.slot_codes.data_ptr() if w.slot_codes is not None else 0
                    for o in all_ops
                    for w in o._offloaded_experts  # noqa: SLF001
                )

            state_token = _slot_token
        if mode == 'graph' and (needs_host_split or self._peers) and self.device.type == 'cuda':
            return SegmentedCudaGraphStep(self, fn, carry=carry, pre_replay=pre_replay)
        return CudaGraphStep(
            fn,
            use_graph=(mode == 'graph'),
            carry=carry,
            pre_replay=pre_replay,
            on_warmup_begin=on_warmup_begin,
            on_warmup_done=on_warmup_done,
            check_offload=check_offload,
            state_token=state_token,
        )

    def capture(self, fn):
        return self._capture(fn)

    def capture_carrying(self, fn, outputs_from, inputs_from):
        return self._capture(fn, (outputs_from, inputs_from))

    def rope(
            self,
            x,
            offset,
            dims,
            theta,
    ):
        # composed reference, with the tables cached per (offset, T) since decode hits the same shapes repeatedly
        key = (offset, x.shape[2], dims, theta, x.dtype)
        tabs = self.__dict__.setdefault('_rope_cache', {})
        if key not in tabs:
            if len(tabs) > 256:
                tabs.clear()
            cos_np, sin_np = self.rope_tables(offset, x.shape[2], dims, theta)
            tabs[key] = (self.array(cos_np, x.dtype), self.array(sin_np, x.dtype))
        cos, sin = tabs[key]
        xr = x[..., :dims]
        half = dims // 2
        rot = torch.cat([-xr[..., half:], xr[..., :half]], dim=-1)
        xr = xr * cos[None, None] + rot * sin[None, None]
        if dims == x.shape[-1]:
            return xr
        return torch.cat([xr, x[..., dims:]], dim=-1)
