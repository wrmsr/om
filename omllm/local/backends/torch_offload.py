# ruff: noqa: N803 N806 N812
"""
Host-RAM + GPU-LRU-cached microscaled expert stacks (`OffloadedMicroscaledExperts`), paired LRU groups
(`ExpertLruGroup`), pinned staging ring (`PinnedStagingRing`), and segmented CUDA-graph capture
(`SegmentedCudaGraphStep`), for ultra-sparse MoE models whose routed experts exceed a single card's VRAM (Flash-Next's
48 layers x 512 NVFP4 experts = 63.3 GiB on a 32 GiB card with 256 GiB of host RAM).

All experts' packed codes and scales live zero-copy in pageable host memory (avoiding tens of GiB of `cudaHostAlloc`
pinning at load time); each matrix holds a GPU LRU slot cache of `C` hot experts sized proportionally from
`TorchOps.expert_cache_gib`. A layer's `gate_up` and `down` stacks share one `ExpertLruGroup` so each layer performs a
single `eids` host read, one LRU decision, and one coalesced `non_blocking=True` H2D DMA through `PinnedStagingRing`
(~64-128 MiB total across the model) followed by device-side `index_copy_` scatters into both slot buffers.

For decode and verify steps on CUDA, `SegmentedCudaGraphStep` splits CUDA graph capture cleanly around each layer's
host expert fetch using one shared `graph_pool_handle()`, recording all dense backbone, router, attention, DeltaNet,
and `mgemv_experts` launches into 49 replayed graphs (eliminating ~2,900 eager Python launches per token).
"""
import collections
import contextlib
import ctypes
import gc
import sys
import typing as ta
import weakref

from omcore import check
from omcore import lang

from ..ops.microscaled import MicroscaledWeight
from ..ops.microscaled import e2m1_pair_values
from ..ops.microscaled import e2m1_values
from ..ops.microscaled import e4m3_values
from ..ops.microscaled import pow2_scale_values
from .torch_triton import mdequantize


if ta.TYPE_CHECKING:
    import numpy as np  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import torch  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import torch.nn.functional as F  # type: ignore[import-not-found,import-untyped,unused-ignore]
else:
    np = lang.proxy_import('numpy')
    torch = lang.proxy_import('torch')
    F = lang.proxy_import('torch.nn.functional')


##


_MADV_HUGEPAGE = 14
_CUDA_HOST_REGISTER_PORTABLE = 1
_CUDA_HOST_REGISTER_MAPPED = 2
_LIBC: ta.Any = None
_CUDART_CDLL: ta.Any = None
_CUDART_CDLL_PROBED = False


def _try_madvise_hugepage(t: torch.Tensor) -> None:
    global _LIBC
    if sys.platform != 'linux' or t.numel() < (2 << 20):
        return
    try:  # type: ignore[unreachable,unused-ignore]
        if _LIBC is None:
            _LIBC = ctypes.CDLL('libc.so.6')
        ptr = int(t.data_ptr())
        # Align down to 4 KiB page boundary.
        aligned = ptr & ~0xFFF
        length = int(t.numel() * t.element_size()) + (ptr - aligned)
        _LIBC.madvise(ctypes.c_void_p(aligned), ctypes.c_size_t(length), ctypes.c_int(_MADV_HUGEPAGE))
    except Exception:  # noqa
        pass


_CUDA_MEMCPY_H2D = 1
_CUDA_MEMCPY_D2H = 2


def _get_cudart_cdll() -> ta.Any:
    global _CUDART_CDLL, _CUDART_CDLL_PROBED
    if _CUDART_CDLL_PROBED:
        return _CUDART_CDLL
    _CUDART_CDLL_PROBED = True
    for name in ('libcudart.so', 'libcudart.so.13', 'libcudart.so.12', None):
        try:
            lib = ctypes.CDLL(name)
            fn = getattr(lib, 'cudaHostGetDevicePointer', None)
            if fn is not None:
                fn.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, ctypes.c_uint]
                fn.restype = ctypes.c_int
                mc = getattr(lib, 'cudaMemcpyAsync', None)
                if mc is not None:
                    mc.argtypes = [
                        ctypes.c_void_p,
                        ctypes.c_void_p,
                        ctypes.c_size_t,
                        ctypes.c_int,
                        ctypes.c_void_p,
                    ]
                    mc.restype = ctypes.c_int
                _CUDART_CDLL = lib
                return lib
        except Exception:  # noqa
            continue
    return None


def probe_pcie_h2d_gbps(device: torch.device, *, nbytes: int = 16 << 20) -> float:
    """Measure approximate pinned host->device PCIe bandwidth (GB/s) in ~1-2 ms for topology-aware pipeline splits."""

    if device.type != 'cuda':
        return 1.0
    try:
        with torch.cuda.device(device):
            src = torch.empty((nbytes,), dtype=torch.uint8, pin_memory=True)
            dst = torch.empty((nbytes,), dtype=torch.uint8, device=device)
            dst.copy_(src, non_blocking=True)
            torch.cuda.synchronize(device)
            s = torch.cuda.Event(enable_timing=True)
            e = torch.cuda.Event(enable_timing=True)
            s.record()
            for _ in range(3):
                dst.copy_(src, non_blocking=True)
            e.record()
            torch.cuda.synchronize(device)
            ms = max(s.elapsed_time(e), 1e-3)
            return (3.0 * nbytes) / (ms * 1e-3) / 1e9
    except Exception:  # noqa
        return 1.0


def _cuda_host_unregister(_owner: ta.Any, ptr: int, rt: ta.Any) -> None:
    try:
        if torch.cuda.is_initialized():
            rt.cudaHostUnregister(ptr)
    except Exception:  # noqa
        pass


def _try_cuda_host_register(
        t: torch.Tensor,
        owner: ta.Any,
        *,
        device: torch.device | None = None,
) -> tuple[bool, int]:
    """
    Page-lock an already-allocated host tensor via `cudaHostRegister(..., Portable | Mapped)` so any CUDA device can
    both DMA straight from it and dereference its UVA device pointer directly inside zero-copy Triton kernels. Falls
    back to `Portable` only (DMA without zero-copy) or `PinnedStagingRing` if registration is refused.
    """

    nbytes = int(t.numel() * t.element_size())
    if nbytes == 0:
        return False, 0
    try:
        with torch.cuda.device(device) if device is not None and device.type == 'cuda' else contextlib.nullcontext():
            rt = torch.cuda.cudart()
            if rt is None:
                return False, 0
            ptr = int(t.data_ptr())
            mapped = True
            rc = int(rt.cudaHostRegister(ptr, nbytes, _CUDA_HOST_REGISTER_PORTABLE | _CUDA_HOST_REGISTER_MAPPED))
            if rc != 0:
                mapped = False
                rc = int(rt.cudaHostRegister(ptr, nbytes, _CUDA_HOST_REGISTER_PORTABLE))
                if rc != 0:
                    return False, 0
            dev_ptr = 0
            if mapped:
                lib = _get_cudart_cdll()
                if lib is not None:
                    out_p = ctypes.c_void_p()
                    if int(lib.cudaHostGetDevicePointer(ctypes.byref(out_p), ctypes.c_void_p(ptr), 0)) == 0:
                        dev_ptr = int(out_p.value or 0)
            # Hold a strong reference to the backing numpy array `owner` inside the finalizer so `cudaHostUnregister`
            # runs before the buffer's pages are released.
            fin = weakref.finalize(t, _cuda_host_unregister, owner, ptr, rt)
            fin.atexit = False
            return True, dev_ptr
    except Exception:  # noqa
        return False, 0


def _host_u8(
        arr: np.ndarray,
        *,
        register_cuda: bool = False,
        device: torch.device | None = None,
) -> tuple[torch.Tensor, bool, int]:
    src = np.ascontiguousarray(arr, dtype=np.uint8)
    if not src.flags.writeable:
        src = src.copy()
    t = torch.from_numpy(src)
    _try_madvise_hugepage(t)
    if register_cuda:
        pinned, dev_ptr = _try_cuda_host_register(t, src, device=device)
    else:
        pinned, dev_ptr = False, 0
    return t, pinned, dev_ptr


class PinnedStagingRing:
    """
    A small ring of pinned host byte slabs + a reusable GPU scratch slab for coalesced `non_blocking=True` H2D DMA of
    missed experts (packing codes and scales -- and paired `gate_up` + `down` matrices -- back-to-back into one PCIe
    transfer). Four ring entries keep host gathers overlapped ahead of GPU execution without blocking on the
    immediately preceding DMA.
    """

    def __init__(self, device: torch.device, *, ring_size: int = 4) -> None:
        super().__init__()

        self.device = device
        self._ring_size = ring_size
        self._idx = 0
        self._pin: list[torch.Tensor | None] = [None] * ring_size
        self._events: list[torch.cuda.Event | None] = [None] * ring_size
        self._gpu: torch.Tensor | None = None
        # Shared small pinned index buffers per ring slot (avoids per-layer cudaHostAlloc overhead).
        self._pin_i32: list[torch.Tensor | None] = [None] * ring_size
        self._pin_i64_s: list[torch.Tensor | None] = [None] * ring_size
        self._pin_i64_e: list[torch.Tensor | None] = [None] * ring_size
        self._idx_slot = 0

    def copy_i32_into(self, vals: list[int], dst: torch.Tensor) -> None:
        n = len(vals)
        slot = self._idx_slot
        self._idx_slot = (slot + 1) % self._ring_size
        buf = self._pin_i32[slot]
        if buf is None or buf.numel() < n:
            buf = torch.empty((max(n, 128),), dtype=torch.int32, pin_memory=True)
            self._pin_i32[slot] = buf
        buf.numpy()[:n] = vals
        dst.copy_(buf[:n], non_blocking=True)

    def to_device_i64(self, vals: list[int], *, which: str) -> torch.Tensor:
        n = len(vals)
        slot = self._idx_slot
        arr = self._pin_i64_s if which == 's' else self._pin_i64_e
        buf = arr[slot]
        if buf is None or buf.numel() < n:
            buf = torch.empty((max(n, 128),), dtype=torch.int64, pin_memory=True)
            arr[slot] = buf
        buf.numpy()[:n] = vals
        return buf[:n].to(self.device, non_blocking=True)

    def _acquire(self, nbytes: int) -> tuple[torch.Tensor, torch.Tensor, torch.cuda.Event]:
        slot = self._idx
        self._idx = (self._idx + 1) % self._ring_size

        ev = self._events[slot]
        if ev is not None:
            ev.synchronize()
        else:
            ev = torch.cuda.Event()
            self._events[slot] = ev

        pin = self._pin[slot]
        if pin is None or pin.numel() < nbytes:
            # For real models (>= 1 MiB miss), reserve a 32 MiB slab upfront so decode misses never trigger mid-token
            # `cudaHostAlloc` resizes; keep small unit tests tiny.
            if nbytes >= (1 << 20):
                alloc = max(32 << 20, ((nbytes + (8 << 20) - 1) // (8 << 20)) * (8 << 20))
            else:
                alloc = max(64 << 10, nbytes)
            pin = torch.empty((alloc,), dtype=torch.uint8, pin_memory=True)
            self._pin[slot] = pin

        if self._gpu is None or self._gpu.numel() < nbytes:
            if nbytes >= (1 << 20):
                alloc = max(32 << 20, ((nbytes + (8 << 20) - 1) // (8 << 20)) * (8 << 20))
            else:
                alloc = max(64 << 10, nbytes)
            self._gpu = torch.empty((alloc,), dtype=torch.uint8, device=self.device)

        return pin, self._gpu, ev

    def upload_indexed_many(
            self,
            tensors: ta.Sequence[torch.Tensor],
            indices: list[int],
    ) -> list[torch.Tensor]:
        """Gather `indices` along dim 0 from several pageable uint8 host tensors in one coalesced H2D DMA."""

        m = len(indices)
        shapes = [(m, *t.shape[1:]) for t in tensors]
        sizes = [m * int(t[0].numel()) for t in tensors]
        total = sum(sizes)

        pin, gpu, ev = self._acquire(total)
        # Single-threaded numpy slice memcpy avoids PyTorch OpenMP barrier contention on shared hosts while saturating
        # host-to-pinned bandwidth deterministically for any miss count.
        pin_np = pin.numpy()
        off = 0
        for t, sh, sz in zip(tensors, shapes, sizes):
            dst_np = pin_np[off:off + sz].reshape(sh)
            src_np = t.numpy()
            for j, e in enumerate(indices):
                dst_np[j] = src_np[e]
            off += sz

        gpu[:total].copy_(pin[:total], non_blocking=True)
        ev.record()

        out: list[torch.Tensor] = []
        off = 0
        for sh, sz in zip(shapes, sizes):
            out.append(gpu[off:off + sz].view(sh))
            off += sz
        return out

    def upload_indexed(
            self,
            host_codes: torch.Tensor,
            host_scales: torch.Tensor,
            indices: list[int],
    ) -> tuple[torch.Tensor, torch.Tensor]:
        c, s = self.upload_indexed_many((host_codes, host_scales), indices)
        return c, s

    def upload_slice(
            self,
            host_codes: torch.Tensor,
            host_scales: torch.Tensor,
            e0: int,
            e1: int,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        """Copy contiguous slice `[e0:e1]` of pageable host `(codes, scales)` via one coalesced H2D DMA."""

        m = e1 - e0
        c_shape = (m, *host_codes.shape[1:])
        s_shape = (m, *host_scales.shape[1:])
        c_bytes = m * int(host_codes[0].numel())
        s_bytes = m * int(host_scales[0].numel())
        total = c_bytes + s_bytes

        pin, gpu, ev = self._acquire(total)
        pin_np = pin.numpy()
        pin_np[:c_bytes].reshape(c_shape)[:] = host_codes.numpy()[e0:e1]
        pin_np[c_bytes:total].reshape(s_shape)[:] = host_scales.numpy()[e0:e1]

        gpu[:total].copy_(pin[:total], non_blocking=True)
        ev.record()
        return gpu[:c_bytes].view(c_shape), gpu[c_bytes:total].view(s_shape)


class ExpertLruGroup:
    """
    Shared GPU LRU cache controller for one or more `OffloadedMicroscaledExperts` that always receive the same expert
    ids (e.g. a layer's `gate_up` and `down` projections). Keeps all member matrices synchronized to identical slot
    indices so a layer pays only one `eids` host sync, one LRU update, and one coalesced H2D DMA per step.
    """

    def __init__(self, members: ta.Sequence[OffloadedMicroscaledExperts]) -> None:
        super().__init__()

        self.members: tuple[OffloadedMicroscaledExperts, ...] = tuple(members)
        self.num_experts = self.members[0].num_experts
        self.device = self.members[0].device
        self.staging = self.members[0].staging

        self.cache_slots: int = 0
        self._expert_to_slot: list[int] = [-1] * self.num_experts
        self._slot_to_expert: list[int] = []
        self._lru: collections.OrderedDict[int, int] = collections.OrderedDict()
        self._free_slots: list[int] = []

        # GPU-resident residency & hit tables for zero-copy tiered Triton kernels (`mgemv_experts_tiered`), plus
        # exponentially decayed frequency scores and lock-free two-phase async promotion state.
        self.gpu_e2s: torch.Tensor | None = None
        self.gpu_hits: torch.Tensor | None = None
        self._scores: np.ndarray = np.zeros((self.num_experts,), dtype=np.float32)
        self._pin_hits_read: torch.Tensor | None = None
        self._pin_e2s_write: torch.Tensor | None = None
        self._inflight: list[tuple[int, int, torch.cuda.Event]] = []
        self._inflight_experts: set[int] = set()

        # Zero-PCIe prefill cache warming plan (reuses GPU-uploaded chunks from `dequant_range`).
        self._prefill_plan: dict[int, int] = {}
        self._prefill_remaining: set[int] = set()

        # Short-circuit state for eager follower calls (`down` seeing the same `eids` tensor as `gate_up`).
        self._last_eids: torch.Tensor | None = None
        self._last_slot_ids: torch.Tensor | None = None

        # Short-circuit state during segmented CUDA graph capture.
        self._capture_eids: torch.Tensor | None = None
        self._capture_slot_ids: torch.Tensor | None = None

    def alloc_cache(self, slots: int) -> None:
        slots = max(1, min(int(slots), self.num_experts))
        if self.cache_slots == slots and all(m.slot_codes is not None for m in self.members):
            return

        if self._inflight:
            self.commit_ready_promotions(wait=True)
        self._inflight.clear()
        self._inflight_experts.clear()
        self._prefill_plan.clear()
        self._prefill_remaining.clear()

        self.cache_slots = slots
        self._expert_to_slot = [-1] * self.num_experts
        self._slot_to_expert = [-1] * slots
        self._lru.clear()
        self._free_slots = list(range(slots - 1, -1, -1))
        self._scores.fill(0.0)
        self._last_eids = None
        self._last_slot_ids = None

        for m in self.members:
            m._alloc_buffers(slots)  # noqa: SLF001

        # Pre-populate all allocated GPU slots with experts 0..slots-1 (score 0.0) so no VRAM slots sit empty
        # on cold start; any expert touched during prefill or decode immediately outscores 0.0 and wins eviction.
        for e in range(slots):
            self._expert_to_slot[e] = e
            self._slot_to_expert[e] = e
            self._lru[e] = e
        self._free_slots.clear()

        if self.device.type == 'cuda':
            with torch.cuda.device(self.device):
                if self.gpu_e2s is None or self.gpu_e2s.shape[0] != self.num_experts:
                    self.gpu_e2s = torch.tensor(self._expert_to_slot, dtype=torch.int32, device=self.device)
                else:
                    self._sync_gpu_e2s()
                if self.gpu_hits is None or self.gpu_hits.shape[0] != self.num_experts:
                    self.gpu_hits = torch.zeros((self.num_experts,), dtype=torch.int32, device=self.device)
                else:
                    self.gpu_hits.zero_()
        else:
            self.gpu_e2s = None
            self.gpu_hits = None

    def attach_slabs(
            self,
            gpu_hits_row: torch.Tensor,
            gpu_e2s_row: torch.Tensor,
            pin_hits_row: torch.Tensor,
            pin_e2s_row: torch.Tensor,
    ) -> None:
        """Bind shared per-device GPU and pinned host rows (`[E]` int32) for single-DMA bulk adaptation."""

        self.gpu_hits = gpu_hits_row
        self.gpu_e2s = gpu_e2s_row
        self._pin_hits_read = pin_hits_row
        self._pin_e2s_write = pin_e2s_row
        pin_e2s_row.numpy()[:] = self._expert_to_slot

    def attach_pinned_buffers(self, hits_row: torch.Tensor, e2s_row: torch.Tensor) -> None:
        """Bind shared per-device pinned host rows (`[E]` int32) to avoid per-layer `cudaHostAlloc` overhead."""

        self._pin_hits_read = hits_row
        self._pin_e2s_write = e2s_row

    def _sync_gpu_e2s(self) -> None:
        if self.gpu_e2s is None:
            return
        if self.device.type == 'cuda':
            if self._pin_e2s_write is None:
                self._pin_e2s_write = torch.empty((self.num_experts,), dtype=torch.int32, pin_memory=True)
            self._pin_e2s_write.numpy()[:] = self._expert_to_slot
            with torch.cuda.device(self.device):
                lib = _get_cudart_cdll()
                if lib is not None and hasattr(lib, 'cudaMemcpyAsync'):
                    s_ptr = ctypes.c_void_p(torch.cuda.current_stream(self.device).cuda_stream)
                    rc = int(lib.cudaMemcpyAsync(
                        ctypes.c_void_p(self.gpu_e2s.data_ptr()),
                        ctypes.c_void_p(self._pin_e2s_write.data_ptr()),
                        self.num_experts * 4,
                        _CUDA_MEMCPY_H2D,
                        s_ptr,
                    ))
                    if rc == 0:
                        return
                self.gpu_e2s.copy_(self._pin_e2s_write, non_blocking=True)
        else:
            self.gpu_e2s.copy_(torch.tensor(self._expert_to_slot, dtype=torch.int32))

    def has_free_slots(self) -> bool:
        return bool(self._free_slots)

    def reset_hit_counters(self) -> None:
        if self.gpu_hits is not None:
            with torch.cuda.device(self.device):
                self.gpu_hits.zero_()

    def queue_hits_read(self) -> bool:
        """Asynchronously copy GPU hit counters into pinned host RAM and zero them on `self.device`."""

        if self.gpu_hits is None:
            return False
        if self._pin_hits_read is None:
            self._pin_hits_read = torch.empty((self.num_experts,), dtype=torch.int32, pin_memory=True)
        with torch.cuda.device(self.device):
            lib = _get_cudart_cdll()
            if lib is not None and hasattr(lib, 'cudaMemcpyAsync'):
                s_ptr = ctypes.c_void_p(torch.cuda.current_stream(self.device).cuda_stream)
                rc = int(lib.cudaMemcpyAsync(
                    ctypes.c_void_p(self._pin_hits_read.data_ptr()),
                    ctypes.c_void_p(self.gpu_hits.data_ptr()),
                    self.num_experts * 4,
                    _CUDA_MEMCPY_D2H,
                    s_ptr,
                ))
                if rc == 0:
                    self.gpu_hits.zero_()
                    return True
            self._pin_hits_read.copy_(self.gpu_hits, non_blocking=True)
            self.gpu_hits.zero_()
        return True

    def commit_ready_promotions(self, *, wait: bool = False, sync_e2s: bool = True) -> bool:
        """
        Publish any completed async `copy_stream` promotions into `gpu_e2s`. Safe to call before the next compute
        step on `self.device`: a slot is only published after its `copy_done` CUDA event has fired.
        """

        if not self._inflight:
            return False
        remaining: list[tuple[int, int, torch.cuda.Event]] = []
        changed = False
        with torch.cuda.device(self.device):
            cur_stream = torch.cuda.current_stream(self.device)
            for slot, e, ev in self._inflight:
                if wait or ev.query():
                    if wait:
                        cur_stream.wait_event(ev)
                    self._expert_to_slot[e] = slot
                    self._slot_to_expert[slot] = e
                    self._lru[e] = slot
                    self._inflight_experts.discard(e)
                    changed = True
                else:
                    remaining.append((slot, e, ev))
        self._inflight = remaining
        if changed:
            if self._pin_e2s_write is not None:
                self._pin_e2s_write.numpy()[:] = self._expert_to_slot
            if sync_e2s:
                self._sync_gpu_e2s()
        return changed

    def apply_hits_and_plan(
            self,
            *,
            decay: float = 0.85,
            allow_promote: bool = True,
            max_promote: int = 2,
            margin: float = 0.15,
            ratio: float = 1.05,
            min_evict_score: float = 0.0,
            min_cand_score: float = 0.0,
            log_counts: bool = False,
            tally_stats: bool = True,
            sync_e2s: bool = True,
    ) -> tuple[list[tuple[int, int]], bool]:
        """
        Consume `_pin_hits_read` (caller must have synchronized `self.device`), update hit/miss stats and decayed
        frequency scores, and optionally plan up to `max_promote` `(slot, expert_id)` async promotions. Returns
        `(planned, e2s_dirty)`. When `sync_e2s=False`, the caller flushes the shared per-device `gpu_e2s` slab in one
        bulk DMA.
        """

        if self._pin_hits_read is None:
            return [], False
        counts = self._pin_hits_read.numpy()
        nz = np.flatnonzero(counts)
        e2s = self._expert_to_slot

        if nz.size:
            total_cnt = int(counts[nz].sum())
            if tally_stats:
                hit_cnt = 0
                miss_cnt = 0
                for e_np in nz:
                    e = int(e_np)
                    c = int(counts[e])
                    if e2s[e] >= 0:
                        hit_cnt += c
                    else:
                        miss_cnt += c
                for m in self.members:
                    m.hits += hit_cnt
                    m.misses += miss_cnt
            self._scores *= decay
            use_log = log_counts or total_cnt > 160
            self._scores[nz] += np.log1p(counts[nz]) if use_log else counts[nz]
        else:
            self._scores *= decay

        # Publish any completed async promotions now that the finished step's hits/misses have been tallied against
        # the previous residency table, so newly resident slots are visible before planning the next batch.
        e2s_dirty = self.commit_ready_promotions(wait=False, sync_e2s=False)

        if not allow_promote or self.cache_slots >= self.num_experts or max_promote <= 0 or not nz.size:
            if e2s_dirty and sync_e2s:
                self._sync_gpu_e2s()
            return [], e2s_dirty

        cold_cands = [
            int(e_np)
            for e_np in nz
            if e2s[int(e_np)] < 0 and int(e_np) not in self._inflight_experts
        ]
        if not cold_cands:
            if e2s_dirty and sync_e2s:
                self._sync_gpu_e2s()
            return [], e2s_dirty
        if len(cold_cands) > 1:
            cold_cands.sort(key=lambda e: float(self._scores[e]), reverse=True)

        planned: list[tuple[int, int]] = []
        scores = self._scores

        idx = 0
        while idx < len(cold_cands) and len(planned) < max_promote and self._free_slots:
            cand = cold_cands[idx]
            idx += 1
            slot = self._free_slots.pop()
            self._inflight_experts.add(cand)
            planned.append((slot, cand))

        need = max_promote - len(planned)
        if idx < len(cold_cands) and need > 0:
            s2e = np.asarray(self._slot_to_expert, dtype=np.int32)
            res_mask = s2e >= 0
            res_experts = s2e[res_mask]
            if res_experts.size:
                res_scores = scores[res_experts]
                if need == 1:
                    r_order = [int(np.argmin(res_scores))]
                elif res_experts.size > need:
                    part = np.argpartition(res_scores, need - 1)[:need]
                    r_order = [int(part[i]) for i in np.argsort(res_scores[part])]
                else:
                    r_order = [int(i) for i in np.argsort(res_scores)]
                for r_i in r_order:
                    if idx >= len(cold_cands) or len(planned) >= max_promote:
                        break
                    cand = cold_cands[idx]
                    victim = int(res_experts[r_i])
                    v_score = float(scores[victim])
                    c_score = float(scores[cand])
                    if c_score < min_cand_score:
                        break
                    if v_score > 0.0 and c_score < min_evict_score:
                        break
                    if c_score <= v_score * ratio + margin:
                        break
                    slot = e2s[victim]
                    e2s[victim] = -1
                    self._slot_to_expert[slot] = -1
                    self._lru.pop(victim, None)
                    self._inflight_experts.add(cand)
                    planned.append((slot, cand))
                    e2s_dirty = True
                    idx += 1

        if e2s_dirty:
            if self._pin_e2s_write is not None:
                self._pin_e2s_write.numpy()[:] = e2s
            if sync_e2s:
                self._sync_gpu_e2s()
        return planned, e2s_dirty

    def enqueue_async_copies(self, planned: list[tuple[int, int]], copy_stream: torch.cuda.Stream) -> None:
        """Issue raw `cudaMemcpyAsync` host->GPU slot DMAs on `copy_stream` (caller manages stream sync & events)."""

        lib = _get_cudart_cdll()
        use_raw = lib is not None and hasattr(lib, 'cudaMemcpyAsync')
        s_ptr = ctypes.c_void_p(copy_stream.cuda_stream)
        for m in self.members:
            sc = check.not_none(m.slot_codes)
            ss = check.not_none(m.slot_scales)
            if use_raw and m.host_pinned:
                sc_base = int(sc.data_ptr())
                ss_base = int(ss.data_ptr())
                hc_base = int(m.host_codes.data_ptr())
                hs_base = int(m.host_scales.data_ptr())
                c_bytes = int(m.host_codes[0].numel())
                s_bytes = int(m.host_scales[0].numel())
                for slot, cand in planned:
                    rc1 = int(lib.cudaMemcpyAsync(
                        ctypes.c_void_p(sc_base + slot * c_bytes),
                        ctypes.c_void_p(hc_base + cand * c_bytes),
                        c_bytes,
                        _CUDA_MEMCPY_H2D,
                        s_ptr,
                    ))
                    rc2 = int(lib.cudaMemcpyAsync(
                        ctypes.c_void_p(ss_base + slot * s_bytes),
                        ctypes.c_void_p(hs_base + cand * s_bytes),
                        s_bytes,
                        _CUDA_MEMCPY_H2D,
                        s_ptr,
                    ))
                    if rc1 != 0 or rc2 != 0:
                        with torch.cuda.stream(copy_stream):
                            sc[slot].copy_(m.host_codes[cand], non_blocking=True)
                            ss[slot].copy_(m.host_scales[cand], non_blocking=True)
            else:
                with torch.cuda.stream(copy_stream):
                    for slot, cand in planned:
                        sc[slot].copy_(m.host_codes[cand], non_blocking=True)
                        ss[slot].copy_(m.host_scales[cand], non_blocking=True)

    def record_inflight(self, planned: list[tuple[int, int]], done_ev: torch.cuda.Event) -> None:
        for slot, cand in planned:
            self._inflight.append((slot, cand, done_ev))

    def start_async_promotions(self, planned: list[tuple[int, int]], copy_stream: torch.cuda.Stream) -> None:
        """
        Issue non-blocking host->GPU slot DMAs for `planned` `(slot, expert_id)` pairs on `copy_stream`.
        Caller guarantees previous compute on `self.device` has finished and any evicted victims were unmapped
        from `gpu_e2s` on `current_stream(self.device)`.
        """

        if not planned:
            return
        with torch.cuda.device(self.device):
            unmap_ev = torch.cuda.Event()
            unmap_ev.record(torch.cuda.current_stream(self.device))
            copy_stream.wait_event(unmap_ev)
            self.enqueue_async_copies(planned, copy_stream)
            done_ev = torch.cuda.Event()
            done_ev.record(copy_stream)
        self.record_inflight(planned, done_ev)

    def plan_prefill_cache(self, counts: ta.Sequence[int]) -> None:
        """
        Prepare a zero-PCIe cache warming plan for an upcoming `expert_linear_grouped` pass: picks the highest-frequency
        uncached experts seen in this prefill chunk so `capture_prefill_chunk` copies them VRAM-to-VRAM as each chunk
        is uploaded for dequantization.
        """

        self.commit_ready_promotions(wait=True)
        self._prefill_plan.clear()
        self._prefill_remaining.clear()
        if self.device.type != 'cuda' or self.cache_slots <= 0 or self.cache_slots >= self.num_experts:
            return

        c_arr = np.asarray(counts, dtype=np.float32)
        nz = np.flatnonzero(c_arr)
        if not nz.size:
            return

        # log1p keeps prefill frequency ordering intact while remaining comparable to single-token decode scores.
        self._scores *= 0.85
        self._scores[nz] += np.log1p(c_arr[nz])

        e2s = self._expert_to_slot
        scores = self._scores
        cold = [int(e_np) for e_np in nz if e2s[int(e_np)] < 0]
        if not cold:
            return
        cold.sort(key=lambda e: float(scores[e]), reverse=True)

        plan: dict[int, int] = {}
        idx = 0
        while idx < len(cold) and self._free_slots:
            cand = cold[idx]
            idx += 1
            plan[cand] = self._free_slots.pop()

        unmapped = False
        if idx < len(cold):
            resident = [e for e in self._slot_to_expert if e >= 0]
            if resident:
                resident.sort(key=lambda e: float(scores[e]))
                r_idx = 0
                while idx < len(cold) and r_idx < len(resident):
                    cand = cold[idx]
                    victim = resident[r_idx]
                    if float(scores[cand]) <= float(scores[victim]) * 1.25 + 0.5:
                        break
                    slot = e2s[victim]
                    e2s[victim] = -1
                    self._slot_to_expert[slot] = -1
                    self._lru.pop(victim, None)
                    plan[cand] = slot
                    unmapped = True
                    idx += 1
                    r_idx += 1

        if unmapped:
            self._sync_gpu_e2s()
        if plan:
            self._prefill_plan = plan
            self._prefill_remaining = {id(m) for m in self.members}

    def capture_prefill_chunk(
            self,
            member: OffloadedMicroscaledExperts,
            e0: int,
            e1: int,
            gpu_codes: torch.Tensor,
            gpu_scales: torch.Tensor,
    ) -> None:
        if not self._prefill_plan or id(member) not in self._prefill_remaining:
            return
        sc = check.not_none(member.slot_codes)
        ss = check.not_none(member.slot_scales)
        so = member.slot_outer
        go = member.gpu_outer
        for e in range(e0, e1):
            slot = self._prefill_plan.get(e)
            if slot is not None:
                sc[slot].copy_(gpu_codes[e - e0])
                ss[slot].copy_(gpu_scales[e - e0])
                if so is not None and go is not None:
                    so[slot].copy_(go[e])

    def capture_prefill_ids(
            self,
            member: OffloadedMicroscaledExperts,
            eids: ta.Sequence[int],
            gpu_codes: torch.Tensor,
            gpu_scales: torch.Tensor,
    ) -> None:
        """VRAM-to-VRAM copy of any planned cache promotions present in a sparse cold prefill batch."""

        if not self._prefill_plan or id(member) not in self._prefill_remaining:
            return
        sc = check.not_none(member.slot_codes)
        ss = check.not_none(member.slot_scales)
        so = member.slot_outer
        go = member.gpu_outer
        for idx, e in enumerate(eids):
            slot = self._prefill_plan.get(e)
            if slot is not None:
                sc[slot].copy_(gpu_codes[idx])
                ss[slot].copy_(gpu_scales[idx])
                if so is not None and go is not None:
                    so[slot].copy_(go[e])

    def finish_prefill_member(self, member: OffloadedMicroscaledExperts) -> None:
        if not self._prefill_plan:
            return
        self._prefill_remaining.discard(id(member))
        if not self._prefill_remaining:
            for e, slot in self._prefill_plan.items():
                self._expert_to_slot[e] = slot
                self._slot_to_expert[slot] = e
                self._lru[e] = slot
            self._prefill_plan.clear()
            self._sync_gpu_e2s()

    def _copy_i32_into(self, vals: list[int], dst: torch.Tensor) -> None:
        if self.staging is not None and self.device.type == 'cuda':
            self.staging.copy_i32_into(vals, dst)
        else:
            dst.copy_(torch.tensor(vals, dtype=torch.int32))

    def _to_device_i64(self, vals: list[int], *, which: str) -> torch.Tensor:
        if self.staging is not None and self.device.type == 'cuda':
            return self.staging.to_device_i64(vals, which=which)
        return torch.tensor(vals, dtype=torch.int64, device=self.device)

    def fetch_into(self, eids: torch.Tensor, dst_slot_ids: torch.Tensor | None = None) -> torch.Tensor | None:
        """
        Ensure every expert in `eids` [R] is present in every member's GPU LRU cache, updating `dst_slot_ids` in place
        when provided (segmented CUDA graph replay) or returning a new int32 `[R]` tensor. Returns None if unique
        experts exceed `cache_slots`.
        """

        if self.cache_slots == 0:
            self.alloc_cache(min(32, self.num_experts))

        if self.cache_slots == self.num_experts:
            for m in self.members:
                m.hits += int(eids.shape[0])
            if dst_slot_ids is not None:
                dst_slot_ids.copy_(eids.to(torch.int32))
                return dst_slot_ids
            return eids.to(torch.int32)

        eids_list = eids.tolist()
        needed: list[int] = list(dict.fromkeys(eids_list))
        if len(needed) > self.cache_slots:
            return None

        needed_set = set(needed)
        e2s = self._expert_to_slot
        lru = self._lru
        free = self._free_slots

        misses: list[int] = []
        hit_cnt = 0
        for e in needed:
            if e2s[e] >= 0:
                lru.move_to_end(e)
                hit_cnt += 1
            else:
                misses.append(e)

        miss_cnt = len(misses)
        for m in self.members:
            m.hits += hit_cnt
            m.misses += miss_cnt

        if misses:
            miss_slots: list[int] = []
            for e in misses:
                if free:
                    slot = free.pop()
                else:
                    victim_e = -1
                    victim_slot = -1
                    for cand_e, cand_slot in lru.items():
                        if cand_e not in needed_set:
                            victim_e = cand_e
                            victim_slot = cand_slot
                            break
                    if victim_e < 0:
                        return None
                    del lru[victim_e]
                    e2s[victim_e] = -1
                    self._slot_to_expert[victim_slot] = -1
                    slot = victim_slot

                e2s[e] = slot
                self._slot_to_expert[slot] = e
                lru[e] = slot
                miss_slots.append(slot)

            if self.device.type == 'cuda' and all(m.host_pinned for m in self.members):
                # Zero-memcpy path: host buffers are page-locked via `cudaHostRegister(..., Portable)`, so each missed
                # expert DMAs straight into its GPU cache slot asynchronously over PCIe without staging or scatter.
                for m in self.members:
                    sc = check.not_none(m.slot_codes)
                    ss = check.not_none(m.slot_scales)
                    for e, slot in zip(misses, miss_slots):
                        sc[slot].copy_(m.host_codes[e], non_blocking=True)
                        ss[slot].copy_(m.host_scales[e], non_blocking=True)
                if any(m.slot_outer is not None and m.gpu_outer is not None for m in self.members):
                    s_idx = self._to_device_i64(miss_slots, which='s')
                    e_idx = self._to_device_i64(misses, which='e')
                    for m in self.members:
                        if m.slot_outer is not None and m.gpu_outer is not None:
                            m.slot_outer.index_copy_(0, s_idx, m.gpu_outer.index_select(0, e_idx))
            elif self.staging is not None and self.device.type == 'cuda':
                s_idx = self._to_device_i64(miss_slots, which='s')
                e_idx = self._to_device_i64(misses, which='e')
                host_tensors: list[torch.Tensor] = []
                for m in self.members:
                    host_tensors.append(m.host_codes)
                    host_tensors.append(m.host_scales)
                gpu_tensors = self.staging.upload_indexed_many(host_tensors, misses)
                for idx_m, m in enumerate(self.members):
                    check.not_none(m.slot_codes).index_copy_(0, s_idx, gpu_tensors[2 * idx_m])
                    check.not_none(m.slot_scales).index_copy_(0, s_idx, gpu_tensors[2 * idx_m + 1])
                    if m.slot_outer is not None and m.gpu_outer is not None:
                        m.slot_outer.index_copy_(0, s_idx, m.gpu_outer.index_select(0, e_idx))
            else:
                s_idx = self._to_device_i64(miss_slots, which='s')
                e_idx = self._to_device_i64(misses, which='e')
                e_cpu = torch.tensor(misses, dtype=torch.int64)
                for m in self.members:
                    check.not_none(m.slot_codes).index_copy_(
                        0,
                        s_idx,
                        m.host_codes.index_select(0, e_cpu).to(self.device),
                    )
                    check.not_none(m.slot_scales).index_copy_(
                        0,
                        s_idx,
                        m.host_scales.index_select(0, e_cpu).to(self.device),
                    )
                    if m.slot_outer is not None and m.gpu_outer is not None:
                        m.slot_outer.index_copy_(0, s_idx, m.gpu_outer.index_select(0, e_idx))

            self._sync_gpu_e2s()

        mapped = [e2s[e] for e in eids_list]
        if dst_slot_ids is not None:
            self._copy_i32_into(mapped, dst_slot_ids)
            return dst_slot_ids

        out = torch.empty((len(mapped),), dtype=torch.int32, device=self.device)
        self._copy_i32_into(mapped, out)
        self._last_eids = eids
        self._last_slot_ids = out
        return out


class OffloadedMicroscaledExperts:
    """
    Microscaled experts kept in pageable host RAM with a per-matrix GPU LRU slot cache and shared pinned DMA staging
    ring. Implements the same conceptual contract as `TorchMicroscaledExperts`, with `fetch_slots` for decode/verify
    and `dequant_range` for chunked prefill.
    """

    def __init__(
            self,
            mw: MicroscaledWeight,
            device: torch.device,
            *,
            staging: PinnedStagingRing | None = None,
            name: str | None = None,
    ) -> None:
        super().__init__()

        self.fmt = mw.fmt
        self.block = mw.block
        self.num_experts = int(mw.shape[0])
        self.shape = (int(mw.shape[1]), int(mw.shape[2]))
        self.device = device
        self.staging = staging
        self.name = name

        fp4 = mw.fmt in ('nvfp4', 'mxfp4')
        e4m3_scale = mw.fmt == 'nvfp4'
        scale_values = e4m3_values() if e4m3_scale else pow2_scale_values()
        self.gpu_outer: torch.Tensor | None = (
            torch.from_numpy(np.ascontiguousarray(mw.outer, dtype=np.float32)).to(device)
            if mw.outer is not None else
            None
        )
        self.code_values: torch.Tensor = torch.from_numpy(
            np.ascontiguousarray(e2m1_pair_values() if fp4 else e4m3_values()[:, None], dtype=np.float32),
        ).to(device)
        self.scale_values: torch.Tensor = torch.from_numpy(
            np.ascontiguousarray(scale_values[:, None], dtype=np.float32),
        ).to(device)
        self.code_table: torch.Tensor = torch.from_numpy(
            np.ascontiguousarray(e2m1_values() if fp4 else e4m3_values(), dtype=np.float32),
        ).to(device)
        self.scale_table: torch.Tensor = torch.from_numpy(
            np.ascontiguousarray(scale_values, dtype=np.float32),
        ).to(device)

        reg = device.type == 'cuda'
        self.host_codes, codes_pinned, codes_devptr = _host_u8(mw.codes, register_cuda=reg, device=device)
        self.host_scales, scales_pinned, scales_devptr = _host_u8(mw.scales, register_cuda=reg, device=device)
        self.host_pinned: bool = codes_pinned and scales_pinned
        self.zero_copy_ready: bool = (
            reg
            and self.host_pinned
            and codes_devptr != 0
            and scales_devptr != 0
        )
        self.host_ptrs: torch.Tensor | None = (
            torch.tensor([codes_devptr, scales_devptr], dtype=torch.int64, device=device)
            if self.zero_copy_ready else
            None
        )

        self.cache_slots: int = 0
        self.slot_codes: torch.Tensor | None = None
        self.slot_scales: torch.Tensor | None = None
        self.slot_outer: torch.Tensor | None = None
        self.group: ExpertLruGroup | None = None

        self.hits: int = 0
        self.misses: int = 0

    def nbytes(self) -> int:
        return (
            self.host_codes.numel()
            + self.host_scales.numel()
            + (self.gpu_outer.numel() * 4 if self.gpu_outer is not None else 0)
        )

    def per_expert_bytes(self) -> int:
        return (
            int(self.host_codes[0].numel())
            + int(self.host_scales[0].numel())
            + (4 if self.gpu_outer is not None else 0)
        )

    def cache_bytes(self) -> int:
        if self.slot_codes is None or self.slot_scales is None:
            return 0
        return (
            self.slot_codes.numel()
            + self.slot_scales.numel()
            + (self.slot_outer.numel() * 4 if self.slot_outer is not None else 0)
        )

    def _alloc_buffers(self, slots: int) -> None:
        self.cache_slots = slots
        self.slot_codes = torch.empty((slots, *self.host_codes.shape[1:]), dtype=torch.uint8, device=self.device)
        self.slot_scales = torch.empty((slots, *self.host_scales.shape[1:]), dtype=torch.uint8, device=self.device)
        self.slot_outer = (
            torch.empty((slots,), dtype=torch.float32, device=self.device)
            if self.gpu_outer is not None else
            None
        )
        self.slot_codes.copy_(self.host_codes[:slots], non_blocking=self.host_pinned)
        self.slot_scales.copy_(self.host_scales[:slots], non_blocking=self.host_pinned)
        if self.slot_outer is not None and self.gpu_outer is not None:
            self.slot_outer.copy_(self.gpu_outer[:slots])

    def _ensure_group(self) -> ExpertLruGroup:
        if self.group is None:
            self.group = ExpertLruGroup((self,))
        return self.group

    def alloc_cache(self, slots: int) -> None:
        """Allocate `slots` GPU cache entries on this matrix's LRU group (clamped to `[1, num_experts]`)."""

        self._ensure_group().alloc_cache(slots)

    def fetch_slots(
            self,
            eids: torch.Tensor,
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor | None, torch.Tensor] | None:
        """
        Ensure every expert in `eids` [R] is present in the GPU LRU slot cache and return
        `(slot_codes, slot_scales, slot_outer, slot_eids)` ready for `mgemv_experts`. Returns None when the unique
        experts in `eids` exceed `cache_slots` (caller should fall back to chunked grouped execution).
        """

        group = self._ensure_group()
        if group.cache_slots == 0:
            group.alloc_cache(min(32, self.num_experts))

        if group._last_eids is eids and group._last_slot_ids is not None:  # noqa: SLF001
            return (
                check.not_none(self.slot_codes),
                check.not_none(self.slot_scales),
                self.slot_outer,
                group._last_slot_ids,  # noqa: SLF001
            )

        slot_ids = group.fetch_into(eids)
        if slot_ids is None:
            return None
        return (
            check.not_none(self.slot_codes),
            check.not_none(self.slot_scales),
            self.slot_outer,
            slot_ids,
        )

    def dequant_range(
            self,
            e0: int,
            e1: int,
            dtype: torch.dtype,
            *,
            triton: bool,
    ) -> torch.Tensor:
        """Copy contiguous experts `[e0:e1]` from host RAM to `device` and decode them to `[e1 - e0, N, K]`."""

        if self.host_pinned and self.device.type == 'cuda':
            c = self.host_codes[e0:e1].to(self.device, non_blocking=True)
            s = self.host_scales[e0:e1].to(self.device, non_blocking=True)
        elif self.staging is not None and self.device.type == 'cuda':
            c, s = self.staging.upload_slice(self.host_codes, self.host_scales, e0, e1)
        else:
            c = self.host_codes[e0:e1].to(self.device)
            s = self.host_scales[e0:e1].to(self.device)
        if self.group is not None:
            self.group.capture_prefill_chunk(self, e0, e1, c, s)
        o = self.gpu_outer[e0:e1] if self.gpu_outer is not None else None
        if triton and self.device.type == 'cuda':
            return mdequantize(
                c,
                s,
                o,
                self.code_table,
                self.scale_table,
                self.block,
                self.shape,
                dtype,
            )
        return self._dequant_tensors(c, s, o, dtype)

    def dequant_hot_slots(
            self,
            e_idx: torch.Tensor,
            slot_idx: torch.Tensor,
            dtype: torch.dtype,
            *,
            triton: bool,
    ) -> torch.Tensor:
        """Decode VRAM-resident cache slots directly from HBM with zero PCIe traffic."""

        c = check.not_none(self.slot_codes).index_select(0, slot_idx)
        s = check.not_none(self.slot_scales).index_select(0, slot_idx)
        o = self.gpu_outer.index_select(0, e_idx) if self.gpu_outer is not None else None
        if triton and self.device.type == 'cuda':
            return mdequantize(
                c,
                s,
                o,
                self.code_table,
                self.scale_table,
                self.block,
                self.shape,
                dtype,
            )
        return self._dequant_tensors(c, s, o, dtype)

    def copy_cold_ids_async(
            self,
            eids: ta.Sequence[int],
            dst_codes: torch.Tensor,
            dst_scales: torch.Tensor,
            copy_stream: torch.cuda.Stream,
    ) -> None:
        """Asynchronously copy sparse cold experts from pinned host RAM into GPU staging buffers on `copy_stream`."""

        lib = _get_cudart_cdll()
        use_raw = lib is not None and hasattr(lib, 'cudaMemcpyAsync') and self.host_pinned
        if use_raw:
            s_ptr = ctypes.c_void_p(copy_stream.cuda_stream)
            dc_base = int(dst_codes.data_ptr())
            ds_base = int(dst_scales.data_ptr())
            hc_base = int(self.host_codes.data_ptr())
            hs_base = int(self.host_scales.data_ptr())
            c_bytes = int(self.host_codes[0].numel())
            s_bytes = int(self.host_scales[0].numel())
            for i, e in enumerate(eids):
                rc1 = int(lib.cudaMemcpyAsync(
                    ctypes.c_void_p(dc_base + i * c_bytes),
                    ctypes.c_void_p(hc_base + e * c_bytes),
                    c_bytes,
                    _CUDA_MEMCPY_H2D,
                    s_ptr,
                ))
                rc2 = int(lib.cudaMemcpyAsync(
                    ctypes.c_void_p(ds_base + i * s_bytes),
                    ctypes.c_void_p(hs_base + e * s_bytes),
                    s_bytes,
                    _CUDA_MEMCPY_H2D,
                    s_ptr,
                ))
                if rc1 != 0 or rc2 != 0:
                    with torch.cuda.stream(copy_stream):
                        dst_codes[i].copy_(self.host_codes[e], non_blocking=True)
                        dst_scales[i].copy_(self.host_scales[e], non_blocking=True)
        else:
            with torch.cuda.stream(copy_stream):
                for i, e in enumerate(eids):
                    dst_codes[i].copy_(self.host_codes[e], non_blocking=self.host_pinned)
                    dst_scales[i].copy_(self.host_scales[e], non_blocking=self.host_pinned)

    def decode_staged(
            self,
            eids: ta.Sequence[int],
            e_idx: torch.Tensor | None,
            codes: torch.Tensor,
            scales: torch.Tensor,
            dtype: torch.dtype,
            *,
            triton: bool,
    ) -> torch.Tensor:
        """Capture any planned prefill cache promotions from staged GPU tensors and decode them to `[M, N, K]`."""

        if self.group is not None:
            self.group.capture_prefill_ids(self, eids, codes, scales)
        if self.gpu_outer is not None:
            idx_t = e_idx if e_idx is not None else torch.tensor(eids, dtype=torch.int64, device=self.device)
            o: torch.Tensor | None = self.gpu_outer.index_select(0, idx_t)
        else:
            o = None
        if triton and self.device.type == 'cuda':
            return mdequantize(
                codes,
                scales,
                o,
                self.code_table,
                self.scale_table,
                self.block,
                self.shape,
                dtype,
            )
        return self._dequant_tensors(codes, scales, o, dtype)

    def dequant_ids(
            self,
            eids: ta.Sequence[int],
            dtype: torch.dtype,
            *,
            triton: bool,
    ) -> torch.Tensor:
        """Upload and decode a sparse batch of cold expert ids (used for CPU or unpinned fallback)."""

        idx = list(eids)
        if self.staging is not None and self.device.type == 'cuda':
            c, s = self.staging.upload_indexed(self.host_codes, self.host_scales, idx)
        else:
            e_cpu = torch.tensor(idx, dtype=torch.int64)
            c = self.host_codes.index_select(0, e_cpu).to(self.device)
            s = self.host_scales.index_select(0, e_cpu).to(self.device)
        return self.decode_staged(idx, None, c, s, dtype, triton=triton)

    def dequant(self, dtype: torch.dtype, experts: torch.Tensor) -> torch.Tensor:
        """Composed decode for arbitrary expert indices `[R]` -> `[R, N, K]` in `dtype`."""

        idx = experts.detach().to('cpu', dtype=torch.int64).tolist()
        if self.staging is not None and self.device.type == 'cuda':
            c, s = self.staging.upload_indexed(self.host_codes, self.host_scales, idx)
        else:
            e_cpu = torch.tensor(idx, dtype=torch.int64)
            c = self.host_codes.index_select(0, e_cpu).to(self.device)
            s = self.host_scales.index_select(0, e_cpu).to(self.device)
        o = self.gpu_outer[experts.to(torch.int64)] if self.gpu_outer is not None else None
        return self._dequant_tensors(c, s, o, dtype)

    def _dequant_tensors(
            self,
            codes: torch.Tensor,
            scales: torch.Tensor,
            outer: torch.Tensor | None,
            dtype: torch.dtype,
    ) -> torch.Tensor:
        n, k = self.shape
        r = codes.shape[0]
        x = F.embedding(codes.to(torch.int32), self.code_values)
        s = F.embedding(scales.to(torch.int32), self.scale_values)
        if outer is not None:
            s = s * outer[:, None, None, None]
        return (x.reshape(r, n, k // self.block, self.block) * s).reshape(r, n, k).to(dtype)


class _GraphSplitAbortError(Exception):
    """Raised during segmented graph capture when a step's expert batch cannot fit inside the LRU cache."""


class _HostExpertFetch:
    __slots__ = ('eids', 'group', 'slot_ids')

    def __init__(self, group: ExpertLruGroup, eids: torch.Tensor, slot_ids: torch.Tensor) -> None:
        super().__init__()

        self.group = group
        self.eids = eids
        self.slot_ids = slot_ids


class _DeviceTransfer:
    __slots__ = ('dst_dev', 'pairs', 'src_dev')

    def __init__(
            self,
            src_dev: torch.device,
            dst_dev: torch.device,
            pairs: tuple[tuple[torch.Tensor, torch.Tensor], ...],
    ) -> None:
        super().__init__()

        self.src_dev = src_dev
        self.dst_dev = dst_dev
        self.pairs = pairs


_SegmentAction: ta.TypeAlias = _HostExpertFetch | _DeviceTransfer | None


class _SegmentedGraphRecorder:
    """
    Tracks active `torch.cuda.CUDAGraph` segments during capture across one or more CUDA devices, splitting at host
    expert fetch boundaries and inter-device transfers.
    """

    def __init__(self, devices: ta.Sequence[torch.device]) -> None:
        super().__init__()

        self._pools: dict[torch.device, ta.Any] = {d: torch.cuda.graph_pool_handle() for d in devices}
        self._cur_dev: torch.device = devices[0]
        self.segments: list[tuple[torch.device, torch.cuda.CUDAGraph | None, _SegmentAction]] = []
        self._cur: torch.cuda.CUDAGraph | None = None
        self._touched_groups: list[ExpertLruGroup] = []

    def _begin_on(self, dev: torch.device) -> None:
        self._cur_dev = dev
        with torch.cuda.device(dev):
            g = torch.cuda.CUDAGraph()
            g.capture_begin(pool=self._pools[dev])
            self._cur = g

    def begin(self) -> None:
        self._begin_on(self._cur_dev)

    def ensure_device(self, dev: torch.device) -> None:
        """Ensure capture is active on `dev`, starting a deferred segment or switching devices if needed."""

        if self._cur is None:
            self._begin_on(dev)
        elif dev != self._cur_dev:
            self.switch_device(dev)

    def switch_device(self, dev: torch.device) -> None:
        """Close the current segment (if any) and start capturing a new segment on `dev`."""

        if self._cur is not None and dev == self._cur_dev:
            return
        if self._cur is not None:
            with torch.cuda.device(self._cur_dev):
                self._cur.capture_end()
            self.segments.append((self._cur_dev, self._cur, None))
            self._cur = None
        self._begin_on(dev)

    def transfer_many(self, dst_dev: torch.device, xs: ta.Sequence[torch.Tensor]) -> tuple[torch.Tensor, ...]:
        """
        Pause capture on the current device and record a cross-device copy into static buffers. Capture on `dst_dev`
        is started lazily by `ensure_device` / `switch_device` so a trailing transfer with no subsequent kernels
        never captures or replays an empty CUDA graph.
        """

        if all(x.device == dst_dev for x in xs):
            return tuple(xs)
        cur = self._cur
        src_dev = self._cur_dev
        if cur is not None:
            with torch.cuda.device(src_dev):
                cur.capture_end()
            self._cur = None

        dsts: list[torch.Tensor] = []
        pairs: list[tuple[torch.Tensor, torch.Tensor]] = []
        with torch.cuda.device(dst_dev):
            for x in xs:
                if x.device == dst_dev:
                    dsts.append(x)
                else:
                    d = torch.empty_like(x, device=dst_dev)
                    dsts.append(d)
                    pairs.append((x, d))

        action = _DeviceTransfer(src_dev=src_dev, dst_dev=dst_dev, pairs=tuple(pairs))
        self.segments.append((src_dev, cur, action))
        self._cur_dev = dst_dev
        return tuple(dsts)

    def split(self, w: OffloadedMicroscaledExperts, eids: torch.Tensor) -> torch.Tensor:
        """
        Pause the current CUDA graph segment at `w`'s host fetch, record `(dev, graph, _HostExpertFetch)`, and start
        the next segment. Follower matrices sharing the same `ExpertLruGroup` and `eids` tensor reuse the leader's
        `slot_ids_buf` without splitting again.
        """

        group = w._ensure_group()  # noqa: SLF001
        if group.cache_slots == 0:
            group.alloc_cache(min(32, w.num_experts))
        if int(eids.shape[0]) > group.cache_slots:
            raise _GraphSplitAbortError

        if group._capture_eids is eids and group._capture_slot_ids is not None:  # noqa: SLF001
            return group._capture_slot_ids  # noqa: SLF001

        cur = self._cur
        dev = self._cur_dev
        if cur is not None:
            with torch.cuda.device(dev):
                cur.capture_end()
            self._cur = None

        n = int(eids.shape[0])
        slot_ids_buf = torch.arange(n, dtype=torch.int32, device=dev) % group.cache_slots
        self.segments.append((dev, cur, _HostExpertFetch(group, eids, slot_ids_buf)))
        group._capture_eids = eids  # noqa: SLF001
        group._capture_slot_ids = slot_ids_buf  # noqa: SLF001
        self._touched_groups.append(group)

        self._begin_on(dev)
        return slot_ids_buf

    def finish(self) -> None:
        if self._cur is not None:
            with torch.cuda.device(self._cur_dev):
                self._cur.capture_end()
            self.segments.append((self._cur_dev, self._cur, None))
            self._cur = None
        self.cleanup()

    def abort(self) -> None:
        if self._cur is not None:
            try:
                with torch.cuda.device(self._cur_dev):
                    self._cur.capture_end()
            except Exception:  # noqa
                pass
            self._cur = None
        self.cleanup()

    def cleanup(self) -> None:
        for g in self._touched_groups:
            g._capture_eids = None  # noqa: SLF001
            g._capture_slot_ids = None  # noqa: SLF001
        self._touched_groups.clear()


class SegmentedCudaGraphStep:
    """
    CUDA-graph capture for steps containing `OffloadedMicroscaledExperts` and/or multi-GPU layer stages: splits graph
    capture around each layer's host LRU fetch (`ExpertLruGroup.fetch_into`) and each inter-device transfer using one
    shared `torch.cuda.graph_pool_handle()` per CUDA device.
    """

    def __init__(
            self,
            ops: ta.Any,
            fn: ta.Callable[..., ta.Any],
            *,
            carry: tuple[int, int] | None = None,
            pre_replay: ta.Callable[[], None] | None = None,
    ) -> None:
        super().__init__()

        self._ops = ops
        self.fn = fn
        self.carry = carry
        self.pre_replay = pre_replay
        self.static_in: list[torch.Tensor] = []
        self.static_out: tuple[torch.Tensor, ...] = ()
        self.segments: list[tuple[torch.device, torch.cuda.CUDAGraph | None, _SegmentAction]] = []
        self._slot_ptrs: list[tuple[OffloadedMicroscaledExperts, int]] = []
        self._used_offload = False
        self._fallback = False

    def _all_ops(self) -> list[ta.Any]:
        return [self._ops, *getattr(self._ops, '_peers', ())]

    def _slots_moved(self) -> bool:
        return any(
            w.slot_codes is None or w.slot_codes.data_ptr() != ptr
            for w, ptr in self._slot_ptrs
        )

    def _replay(self) -> tuple[torch.Tensor, ...]:
        for dev, g, action in self.segments:
            if g is not None:
                with torch.cuda.device(dev):
                    g.replay()
            if isinstance(action, _HostExpertFetch):
                with torch.cuda.device(dev):
                    got = action.group.fetch_into(action.eids, action.slot_ids)
                if got is None:
                    raise RuntimeError('offloaded expert batch exceeded GPU LRU cache slots during graph replay')
            elif isinstance(action, _DeviceTransfer):
                dst_stream = torch.cuda.current_stream(action.dst_dev)
                src_stream = torch.cuda.current_stream(action.src_dev)
                dst_stream.wait_stream(src_stream)
                with torch.cuda.device(action.dst_dev):
                    for src, dst in action.pairs:
                        dst.copy_(src)
        return self.static_out

    def __call__(self, *args: torch.Tensor) -> tuple[torch.Tensor, ...]:
        if self._fallback:
            return tuple(self.fn(*args))

        if not self.static_in or self._slots_moved():
            self.static_in = list(args)
            all_ops = self._all_ops()
            self._ops._init_expert_caches()  # noqa: SLF001

            devices = list(dict.fromkeys(o.device for o in all_ops))
            streams = {d: torch.cuda.Stream(device=d) for d in devices}
            for d, s in streams.items():
                s.wait_stream(torch.cuda.current_stream(d))

            for o in all_ops:
                o._offload_touched = False  # noqa: SLF001

            with contextlib.ExitStack() as stack:
                for s in streams.values():
                    stack.enter_context(torch.cuda.stream(s))
                stack.enter_context(torch.cuda.device(devices[0]))
                for _ in range(2):
                    self.fn(*self.static_in)
            self._used_offload = any(getattr(o, '_offload_touched', False) for o in all_ops)
            for d, s in streams.items():
                torch.cuda.current_stream(d).wait_stream(s)
                torch.cuda.synchronize(d)
                with torch.cuda.device(d):
                    torch.cuda.empty_cache()
            if self._used_offload:
                self._ops._reset_expert_hit_counters()  # noqa: SLF001

            recorder = _SegmentedGraphRecorder(devices)
            collecting = gc.isenabled()
            gc.disable()
            for o in all_ops:
                o._graph_recorder = recorder  # noqa: SLF001
            try:
                with contextlib.ExitStack() as stack:
                    for s in streams.values():
                        stack.enter_context(torch.cuda.stream(s))
                    stack.enter_context(torch.cuda.device(devices[0]))
                    recorder.begin()
                    out = tuple(self.fn(*self.static_in))
                    if self.carry is not None:
                        outputs_from, inputs_from = self.carry
                        state = self.static_in[inputs_from:]
                        if len(out) - outputs_from != len(state):
                            raise ValueError('carried outputs and inputs differ in number')
                        # Group carried copies by device so each GPU writes its own static state on its own graph.
                        by_dev: dict[torch.device, list[tuple[torch.Tensor, torch.Tensor]]] = {}
                        for dst, src in zip(state, out[outputs_from:]):
                            if src is not dst:
                                by_dev.setdefault(dst.device, []).append((dst, src))
                        # Run current device's copies first to avoid an extra segment switch.
                        dev_order = [recorder._cur_dev, *[d for d in by_dev if d != recorder._cur_dev]]  # noqa: SLF001
                        for d in dev_order:
                            pairs = by_dev.get(d)
                            if not pairs:
                                continue
                            recorder.switch_device(d)
                            with torch.cuda.device(d):
                                for dst, src in pairs:
                                    dst.copy_(src)
                        out = (*out[:outputs_from], *state)
                    self.static_out = out
                    recorder.finish()
            except _GraphSplitAbortError:
                recorder.abort()
                self._fallback = True
                self.static_in = []
                return tuple(self.fn(*args))
            except BaseException:
                recorder.abort()
                self.static_in = []
                raise
            finally:
                for o in all_ops:
                    o._graph_recorder = None  # noqa: SLF001
                if collecting:
                    gc.enable()

            for d, s in streams.items():
                torch.cuda.current_stream(d).wait_stream(s)
                with torch.cuda.device(d):
                    torch.cuda.empty_cache()
            self.segments = recorder.segments
            self._slot_ptrs = (
                [
                    (w, check.not_none(w.slot_codes).data_ptr())
                    for o in all_ops
                    for w in o._offloaded_experts  # noqa: SLF001
                    if w.slot_codes is not None
                ]
                if self._used_offload else
                []
            )
            return self._replay()

        if self._used_offload and self.pre_replay is not None:
            self.pre_replay()
        for dst, src in zip(self.static_in, args):
            if src is not dst:
                if dst.is_cuda:
                    with torch.cuda.device(dst.device):
                        dst.copy_(src)
                else:
                    dst.copy_(src)
        return self._replay()
