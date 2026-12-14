"""
Host-resident embedding tables (`HostEmbeddingTable`), for tables too large to keep on a GPU (Flash-Next's 48 GiB FP8
n-gram table: 320M rows of 160 dims, of which each token reads 16 rows = 2.56 KB). Backends never adopt these onto the
device; layers gather the rows for each step's token ids on the host and upload only those rows.
"""
import abc
import mmap
import typing as ta

from omcore import lang

from .microscaled import e4m3_values


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


##


def _advise_random(shards: ta.Sequence[np.ndarray]) -> None:
    """Hint to the OS that memmapped shards are read randomly (avoids sequential readahead on hash lookups)."""

    madv_random = getattr(mmap, 'MADV_RANDOM', None)
    if madv_random is None:
        return
    seen: set[int] = set()
    for s in shards:
        base: ta.Any = s
        while getattr(base, 'base', None) is not None:
            base = base.base
        if isinstance(base, mmap.mmap) and id(base) not in seen and hasattr(base, 'madvise'):
            seen.add(id(base))
            try:
                base.madvise(madv_random)
            except OSError:
                pass


class HostEmbeddingTable(lang.Abstract):
    """An embedding table kept in host memory (or memory-mapped from disk) and gathered on the host by row id."""

    @property
    @abc.abstractmethod
    def shape(self) -> tuple[int, int]:
        """(num_rows, dim)."""

        raise NotImplementedError

    @abc.abstractmethod
    def nbytes(self) -> int:
        """Bytes held on the host (or mapped)."""

        raise NotImplementedError

    @abc.abstractmethod
    def gather(self, ids: np.ndarray) -> np.ndarray:
        """Gather rows at integer `ids` [*lead] -> float32 [*lead, dim], contiguous."""

        raise NotImplementedError

    def gather_list(self, ids: ta.Sequence[int]) -> np.ndarray:
        """Gather rows at a flat sequence of row ids -> float32 [len(ids), dim], contiguous."""

        return self.gather(np.asarray(ids, dtype=np.int64))


class DenseHostTable(HostEmbeddingTable):
    """A single host numpy array (float32, float16, or uint16-bf16) gathered by row id."""

    def __init__(self, data: np.ndarray, *, bf16: bool = False) -> None:
        super().__init__()

        self._data = data
        self._bf16 = bf16
        self._shape = (int(data.shape[0]), int(data.shape[1]))

    @property
    def shape(self) -> tuple[int, int]:
        return self._shape

    def nbytes(self) -> int:
        return int(self._data.nbytes)

    def gather(self, ids: np.ndarray) -> np.ndarray:
        ids_arr = np.asarray(ids, dtype=np.int64)
        rows = self._data[ids_arr]
        if self._bf16:
            u32 = rows.view(np.uint16).astype(np.uint32) << 16
            return np.ascontiguousarray(u32.view(np.float32))
        return np.ascontiguousarray(rows, dtype=np.float32)


class ShardedFp8Table(HostEmbeddingTable):
    """
    Row-sharded FP8 E4M3 embedding table with a shared scalar `scale`: each shard is a memory-mapped uint8 array
    `[rows_i, dim]` straight from safetensors (zero load-time copy). Decoding uses a pre-scaled 256-entry float32 LUT,
    turning a 16-row decode lookup into a ~10 us host operation.
    """

    def __init__(self, shards: ta.Sequence[np.ndarray], scale: float) -> None:
        super().__init__()

        if not shards:
            raise ValueError('ShardedFp8Table requires at least one shard')

        self._shards = list(shards)
        _advise_random(self._shards)
        self._dim = int(shards[0].shape[1])
        self._row_counts = [int(s.shape[0]) for s in self._shards]
        self._total_rows = sum(self._row_counts)
        self._uniform = self._row_counts[0] if all(r == self._row_counts[0] for r in self._row_counts) else 0
        self._ends = np.cumsum(self._row_counts, dtype=np.int64)
        self._starts = self._ends - np.asarray(self._row_counts, dtype=np.int64)
        self._lut = np.ascontiguousarray(e4m3_values() * np.float32(scale), dtype=np.float32)
        self._shard_mvs: list[memoryview] | None = (
            [memoryview(s).cast('B') for s in self._shards]
            if all(s.flags.c_contiguous and s.dtype == np.uint8 for s in self._shards) else
            None
        )

    @property
    def shape(self) -> tuple[int, int]:
        return (self._total_rows, self._dim)

    def nbytes(self) -> int:
        return sum(int(s.nbytes) for s in self._shards)

    def _gather_fast(self, rows: ta.Sequence[int]) -> np.ndarray:
        n = len(rows)
        dim = self._dim
        if n == 0:
            return np.empty((0, dim), dtype=np.float32)
        uniform = self._uniform
        mvs = self._shard_mvs
        if mvs is not None:
            buf = bytearray(n * dim)
            mv = memoryview(buf)
            pos = 0
            for r in rows:
                s = r // uniform
                off = (r - s * uniform) * dim
                mv[pos:pos + dim] = mvs[s][off:off + dim]
                pos += dim
            raw = np.frombuffer(buf, dtype=np.uint8).reshape(n, dim)
            return np.ascontiguousarray(self._lut[raw])
        raw = np.empty((n, dim), dtype=np.uint8)
        shards = self._shards
        for idx, r in enumerate(rows):
            s = r // uniform
            raw[idx] = shards[s][r - s * uniform]
        return np.ascontiguousarray(self._lut[raw])

    def gather_list(self, ids: ta.Sequence[int]) -> np.ndarray:
        if len(ids) <= 256 and self._uniform:
            return self._gather_fast(ids)
        return self.gather(np.asarray(ids, dtype=np.int64))

    def gather(self, ids: np.ndarray) -> np.ndarray:
        ids_arr = np.asarray(ids, dtype=np.int64)
        flat = ids_arr.reshape(-1)
        n = int(flat.shape[0])
        if n == 0:
            return np.empty((*ids_arr.shape, self._dim), dtype=np.float32)

        uniform = self._uniform
        if n <= 256 and uniform:
            # Decode / verify hot path: 16..256 individual rows; copy raw bytes and apply the 256-entry LUT once.
            return self._gather_fast(flat.tolist()).reshape(*ids_arr.shape, self._dim)

        out = np.empty((n, self._dim), dtype=np.float32)
        lut = self._lut
        shards = self._shards

        if uniform:
            s_ids = flat // uniform
            local = flat - s_ids * uniform
        else:
            s_ids = np.searchsorted(self._ends, flat, side='right')
            local = flat - self._starts[s_ids]

        order = np.argsort(s_ids, kind='stable')
        sorted_s = s_ids[order]
        cuts = np.flatnonzero(np.r_[True, sorted_s[1:] != sorted_s[:-1]])
        ends = np.r_[cuts[1:], n]
        for a, b in zip(cuts.tolist(), ends.tolist()):
            pos = order[a:b]
            out[pos] = lut[shards[int(sorted_s[a])][local[pos]]]

        return out.reshape(*ids_arr.shape, self._dim)


class ShardedDenseTable(HostEmbeddingTable):
    """
    Row-sharded dense embedding table (BF16 stored as uint16, F16, or F32): each shard is a memory-mapped array
    `[rows_i, dim]` straight from safetensors (zero load-time copy), for large host-resident tables such as Qwen4's
    BF16 n-gram embedding table (~41 GB across 128 shards).
    """

    def __init__(self, shards: ta.Sequence[np.ndarray], *, bf16: bool = False) -> None:
        super().__init__()

        if not shards:
            raise ValueError('ShardedDenseTable requires at least one shard')

        self._shards = list(shards)
        _advise_random(self._shards)
        self._bf16 = bf16
        self._dim = int(shards[0].shape[1])
        self._row_counts = [int(s.shape[0]) for s in self._shards]
        self._total_rows = sum(self._row_counts)
        self._uniform = self._row_counts[0] if all(r == self._row_counts[0] for r in self._row_counts) else 0
        self._ends = np.cumsum(self._row_counts, dtype=np.int64)
        self._starts = self._ends - np.asarray(self._row_counts, dtype=np.int64)
        self._raw_dtype = shards[0].dtype
        self._row_bytes = self._dim * int(self._raw_dtype.itemsize)
        self._shard_mvs: list[memoryview] | None = (
            [memoryview(s).cast('B') for s in self._shards]
            if all(s.flags.c_contiguous and s.dtype == self._raw_dtype for s in self._shards) else
            None
        )

    @property
    def shape(self) -> tuple[int, int]:
        return (self._total_rows, self._dim)

    def nbytes(self) -> int:
        return sum(int(s.nbytes) for s in self._shards)

    def _decode(self, rows: np.ndarray) -> np.ndarray:
        if self._bf16:
            return (rows.view(np.uint16).astype(np.uint32) << 16).view(np.float32)
        return np.asarray(rows, dtype=np.float32)

    def _gather_fast(self, rows: ta.Sequence[int]) -> np.ndarray:
        n = len(rows)
        dim = self._dim
        if n == 0:
            return np.empty((0, dim), dtype=np.float32)
        uniform = self._uniform
        mvs = self._shard_mvs
        if mvs is not None:
            rb = self._row_bytes
            buf = bytearray(n * rb)
            mv = memoryview(buf)
            pos = 0
            for r in rows:
                s = r // uniform
                off = (r - s * uniform) * rb
                mv[pos:pos + rb] = mvs[s][off:off + rb]
                pos += rb
            raw = np.frombuffer(buf, dtype=self._raw_dtype).reshape(n, dim)
            return np.ascontiguousarray(self._decode(raw), dtype=np.float32)
        raw = np.empty((n, dim), dtype=self._raw_dtype)
        shards = self._shards
        for idx, r in enumerate(rows):
            s = r // uniform
            raw[idx] = shards[s][r - s * uniform]
        return np.ascontiguousarray(self._decode(raw), dtype=np.float32)

    def gather_list(self, ids: ta.Sequence[int]) -> np.ndarray:
        if len(ids) <= 256 and self._uniform:
            return self._gather_fast(ids)
        return self.gather(np.asarray(ids, dtype=np.int64))

    def gather(self, ids: np.ndarray) -> np.ndarray:
        ids_arr = np.asarray(ids, dtype=np.int64)
        flat = ids_arr.reshape(-1)
        n = int(flat.shape[0])
        if n == 0:
            return np.empty((*ids_arr.shape, self._dim), dtype=np.float32)

        uniform = self._uniform
        if n <= 256 and uniform:
            return self._gather_fast(flat.tolist()).reshape(*ids_arr.shape, self._dim)

        out = np.empty((n, self._dim), dtype=np.float32)
        shards = self._shards

        if uniform:
            s_ids = flat // uniform
            local = flat - s_ids * uniform
        else:
            s_ids = np.searchsorted(self._ends, flat, side='right')
            local = flat - self._starts[s_ids]

        order = np.argsort(s_ids, kind='stable')
        sorted_s = s_ids[order]
        cuts = np.flatnonzero(np.r_[True, sorted_s[1:] != sorted_s[:-1]])
        ends = np.r_[cuts[1:], n]
        for a, b in zip(cuts.tolist(), ends.tolist()):
            pos = order[a:b]
            out[pos] = self._decode(shards[int(sorted_s[a])][local[pos]])

        return out.reshape(*ids_arr.shape, self._dim)
