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
_LIBC: ta.Any = None


def _try_madvise_hugepage(t: torch.Tensor) -> None:
    global _LIBC
    if sys.platform != 'linux' or t.numel() < (2 << 20):
        return
    try:
        if _LIBC is None:
            _LIBC = ctypes.CDLL('libc.so.6')
        ptr = int(t.data_ptr())
        # Align down to 4 KiB page boundary.
        aligned = ptr & ~0xFFF
        length = int(t.numel() * t.element_size()) + (ptr - aligned)
        _LIBC.madvise(ctypes.c_void_p(aligned), ctypes.c_size_t(length), ctypes.c_int(_MADV_HUGEPAGE))
    except Exception:  # noqa
        pass


def _cuda_host_unregister(_owner: ta.Any, ptr: int, rt: ta.Any) -> None:
    try:
        if torch.cuda.is_initialized():
            rt.cudaHostUnregister(ptr)
    except Exception:  # noqa
        pass


def _try_cuda_host_register(t: torch.Tensor, owner: ta.Any) -> bool:
    """
    Page-lock an already-allocated host tensor via `cudaHostRegister(..., cudaHostRegisterPortable)` so any CUDA device
    can DMA straight from it with zero intermediate host memcpy. Far faster than `cudaHostAlloc` (~0.2 s/GiB vs
    ~7.8 s/GiB on hugepage-backed memory); falls back cleanly to `PinnedStagingRing` if registration is refused.
    """

    nbytes = int(t.numel() * t.element_size())
    if nbytes == 0:
        return False
    try:
        rt = torch.cuda.cudart()
        if rt is None:
            return False
        ptr = int(t.data_ptr())
        rc = int(rt.cudaHostRegister(ptr, nbytes, _CUDA_HOST_REGISTER_PORTABLE))
        if rc != 0:
            return False
        # Hold a strong reference to the backing numpy array `owner` inside the finalizer so `cudaHostUnregister` runs
        # before the buffer's pages are released.
        fin = weakref.finalize(t, _cuda_host_unregister, owner, ptr, rt)
        fin.atexit = False
        return True
    except Exception:  # noqa
        return False


def _host_u8(arr: np.ndarray, *, register_cuda: bool = False) -> tuple[torch.Tensor, bool]:
    src = np.ascontiguousarray(arr, dtype=np.uint8)
    if not src.flags.writeable:
        src = src.copy()
    t = torch.from_numpy(src)
    _try_madvise_hugepage(t)
    pinned = _try_cuda_host_register(t, src) if register_cuda else False
    return t, pinned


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
        self._lru: collections.OrderedDict[int, int] = collections.OrderedDict()
        self._free_slots: list[int] = []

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

        self.cache_slots = slots
        self._expert_to_slot = [-1] * self.num_experts
        self._lru.clear()
        self._free_slots = list(range(slots - 1, -1, -1))
        self._last_eids = None
        self._last_slot_ids = None

        for m in self.members:
            m._alloc_buffers(slots)  # noqa: SLF001

        if slots == self.num_experts:
            for e in range(self.num_experts):
                self._expert_to_slot[e] = e
                self._lru[e] = e
            self._free_slots.clear()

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
                    slot = victim_slot

                e2s[e] = slot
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

        nvfp4 = mw.fmt == 'nvfp4'
        scale_values = e4m3_values() if nvfp4 else pow2_scale_values()
        self.gpu_outer: torch.Tensor | None = (
            torch.from_numpy(np.ascontiguousarray(mw.outer, dtype=np.float32)).to(device)
            if mw.outer is not None else
            None
        )
        self.code_values: torch.Tensor = torch.from_numpy(
            np.ascontiguousarray(e2m1_pair_values() if nvfp4 else e4m3_values()[:, None], dtype=np.float32),
        ).to(device)
        self.scale_values: torch.Tensor = torch.from_numpy(
            np.ascontiguousarray(scale_values[:, None], dtype=np.float32),
        ).to(device)
        self.code_table: torch.Tensor = torch.from_numpy(
            np.ascontiguousarray(e2m1_values() if nvfp4 else e4m3_values(), dtype=np.float32),
        ).to(device)
        self.scale_table: torch.Tensor = torch.from_numpy(
            np.ascontiguousarray(scale_values, dtype=np.float32),
        ).to(device)

        reg = device.type == 'cuda'
        self.host_codes, codes_pinned = _host_u8(mw.codes, register_cuda=reg)
        self.host_scales, scales_pinned = _host_u8(mw.scales, register_cuda=reg)
        self.host_pinned: bool = codes_pinned and scales_pinned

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
        if slots == self.num_experts:
            self.slot_codes.copy_(self.host_codes)
            self.slot_scales.copy_(self.host_scales)
            if self.slot_outer is not None and self.gpu_outer is not None:
                self.slot_outer.copy_(self.gpu_outer)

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
        self.segments: list[tuple[torch.device, torch.cuda.CUDAGraph, _SegmentAction]] = []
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

    def switch_device(self, dev: torch.device) -> None:
        """Close the current segment and start capturing a new segment on `dev` (without a transfer action)."""

        if dev == self._cur_dev:
            return
        cur = check.not_none(self._cur)
        with torch.cuda.device(self._cur_dev):
            cur.capture_end()
        self.segments.append((self._cur_dev, cur, None))
        self._begin_on(dev)

    def transfer_many(self, dst_dev: torch.device, xs: ta.Sequence[torch.Tensor]) -> tuple[torch.Tensor, ...]:
        """Pause capture on the current device, record a cross-device copy into static buffers, and resume on dst."""

        if all(x.device == dst_dev for x in xs):
            return tuple(xs)
        cur = check.not_none(self._cur)
        src_dev = self._cur_dev
        with torch.cuda.device(src_dev):
            cur.capture_end()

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
        self._begin_on(dst_dev)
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

        cur = check.not_none(self._cur)
        dev = self._cur_dev
        with torch.cuda.device(dev):
            cur.capture_end()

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
    ) -> None:
        super().__init__()

        self._ops = ops
        self.fn = fn
        self.carry = carry
        self.static_in: list[torch.Tensor] = []
        self.static_out: tuple[torch.Tensor, ...] = ()
        self.segments: list[tuple[torch.device, torch.cuda.CUDAGraph, _SegmentAction]] = []
        self._slot_ptrs: list[tuple[OffloadedMicroscaledExperts, int]] = []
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

            with contextlib.ExitStack() as stack:
                for s in streams.values():
                    stack.enter_context(torch.cuda.stream(s))
                for _ in range(2):
                    self.fn(*self.static_in)
            for d, s in streams.items():
                torch.cuda.current_stream(d).wait_stream(s)
                torch.cuda.synchronize(d)

            recorder = _SegmentedGraphRecorder(devices)
            collecting = gc.isenabled()
            gc.disable()
            for o in all_ops:
                o._graph_recorder = recorder  # noqa: SLF001
            try:
                with contextlib.ExitStack() as stack:
                    for s in streams.values():
                        stack.enter_context(torch.cuda.stream(s))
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
            self.segments = recorder.segments
            self._slot_ptrs = [
                (m, check.not_none(m.slot_codes).data_ptr())
                for _, _, act in self.segments
                if isinstance(act, _HostExpertFetch)
                for m in act.group.members
            ]
            return self._replay()

        for dst, src in zip(self.static_in, args):
            if src is not dst:
                if dst.is_cuda:
                    with torch.cuda.device(dst.device):
                        dst.copy_(src)
                else:
                    dst.copy_(src)
        return self._replay()
