"""
The second stage of the loader pipeline: a planned `ParamSpec` to a parameter adopted by the backend. In order of
preference: the parameter cache; a re-pack of tensors the source already holds quantized at the planned width (no
requantization, so no second rounding); the source's tensors read as float32 and quantized or adopted dense. Whatever
was computed goes back into the cache.
"""
import typing as ta

from omcore import lang

from ..ops.base import Ops
from ..ops.base import Weight
from ..ops.microscaled import concat_microscaled_matrices
from ..ops.quant import QExperts
from ..ops.quant import QWeight
from ..ops.quant import from_native
from ..ops.quant import quantize as quantize_np
from ..ops.quant import quantize_experts as quantize_experts_np
from .paramcache import ParamCache
from .plan import ParamSpec


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


Acquired: ta.TypeAlias = ta.Literal['cache', 'native', 'host', 'repack', 'quantize', 'dense']


##


class ParamMaterializer:
    def __init__(
            self,
            src: ta.Any,
            ops: Ops,
            *,
            dtype: ta.Any,
            group: int,
            search: bool,
            cache: ParamCache | None = None,
            ops_for: ta.Callable[[str], Ops] | None = None,
    ) -> None:
        """`dtype` is the backend's compute dtype (`ops.dtype(...)`); `src` a `load.weights.TensorSource`."""

        super().__init__()

        self._src = src
        self._ops = ops
        self._ops_for = ops_for
        self._dtype = dtype
        self._f32 = ops.dtype('f32')
        self._group = group
        self._search = search
        self._cache = cache

    def _target_ops(self, name: str) -> Ops:
        return self._ops_for(name) if self._ops_for is not None else self._ops

    def _cached(self, spec: ParamSpec) -> tuple[Weight, bool] | None:
        if self._cache is None:
            return None

        got = self._cache.get(spec.name)
        if got is None:
            return None

        ops = self._target_ops(spec.name)
        if isinstance(got, QExperts):
            return ops.qexperts(got, self._dtype, name=spec.name), True
        if isinstance(got, QWeight):
            return ops.qweight(got, self._dtype, name=spec.name), True

        return ops.weight(got, self._f32 if spec.keep_f32 else self._dtype, name=spec.name), False

    def _repacked(self, spec: ParamSpec, bits: int) -> Weight | None:
        """Every part natively quantized at the planned width and group: stacked as-is (their codes are rows)."""

        natives = [self._src.get_quant(p) for p in spec.parts]
        if not all(nq is not None and nq.bits == bits and nq.group == self._group for nq in natives):
            return None

        qw = from_native(
            np.concatenate([nq.values for nq in natives], 0),
            np.concatenate([nq.scale for nq in natives], 0),
            np.concatenate([nq.bias for nq in natives], 0),
            bits,
            self._group,
        )
        if self._cache is not None:
            self._cache.put(spec.name, qw)

        return self._target_ops(spec.name).qweight(qw, self._dtype, name=spec.name)

    def _native(self, spec: ParamSpec) -> Weight | None:
        """
        A tensor the source stores in a microscaled float format (ops/microscaled.py), adopted as it is: the
        checkpoint's own bytes, which are the weights exactly and smaller than any re-encoding of them. Neither
        quantized (whatever the recipe's width: it is for the tensors a source holds dense) nor cached.
        """

        if len(spec.parts) != 1:
            return None

        mw = self._src.get_microscaled(spec.parts[0])
        if mw is None:
            return None

        return self._target_ops(spec.name).microscaled(mw, self._dtype, name=spec.name)

    def _native_matrix(self, spec: ParamSpec) -> Weight | None:
        """
        One or more 2-D matrices stored in a microscaled float format (ops/microscaled.py), fused along the output rows
        when compatible and adopted as stored.
        """

        parts = [self._src.get_microscaled_matrix(p) for p in spec.parts]
        if not all(p is not None for p in parts):
            return None

        mm = concat_microscaled_matrices([p for p in parts if p is not None])
        if mm is None:
            return None

        return self._target_ops(spec.name).microscaled_matrix(mm, self._dtype, name=spec.name)

    def _block_fp8(self, spec: ParamSpec) -> tuple[Weight, bool] | None:
        """A 2-D block-scaled FP8 expert stack: kept packed or decoded and quantized on-device in one pass."""

        if len(spec.parts) != 1:
            return None

        bw = self._src.get_block_fp8(spec.parts[0])
        if bw is None:
            return None

        ops = self._target_ops(spec.name)
        w = ops.block_fp8_experts(
            bw,
            self._dtype,
            bits=spec.bits,
            group=self._group,
            search=self._search,
            name=spec.name,
        )
        quantized = spec.bits is not None and spec.bits < 8 and bw.shape[2] % self._group == 0
        if quantized and self._cache is not None:
            try:
                self._cache.put(spec.name, ops.export_qexperts(w))
            except NotImplementedError:
                pass
        return w, quantized

    def _quantized_experts(self, spec: ParamSpec, arr: np.ndarray, bits: int) -> Weight:
        ops = self._target_ops(spec.name)

        if self._cache is None:
            return ops.quantize_experts(arr, bits, self._group, self._dtype, self._search, name=spec.name)

        try:
            p = ops.quantize_experts(arr, bits, self._group, self._dtype, self._search, name=spec.name)
            qe = ops.export_qexperts(p)
        except NotImplementedError:
            qe = quantize_experts_np(arr, bits, self._group, self._search)
            p = ops.qexperts(qe, self._dtype, name=spec.name)

        self._cache.put(spec.name, qe)
        return p

    def _host_table(self, spec: ParamSpec) -> Weight | None:
        """A host-resident embedding table (ops/hosttable.py): stays on the host, never adopted onto the device."""

        if len(spec.parts) != 1:
            return None

        return self._src.get_host_table(spec.parts[0])

    def _read(self, spec: ParamSpec) -> np.ndarray:
        if len(spec.parts) == 1:
            return np.array(self._src.get(spec.parts[0]), dtype=np.float32, copy=True)

        return np.concatenate([np.asarray(self._src.get(p), dtype=np.float32) for p in spec.parts], 0)

    def _quantized(self, spec: ParamSpec, arr: np.ndarray, bits: int) -> Weight:
        ops = self._target_ops(spec.name)

        if self._cache is None:
            return ops.quantize(arr, bits, self._group, self._dtype, self._search, name=spec.name)

        try:  # quantize on the device (fast) and export it for the cache; else the canonical numpy quantizer
            p = ops.quantize(arr, bits, self._group, self._dtype, self._search, name=spec.name)
            qw = ops.export_qweight(p)
        except NotImplementedError:
            qw = quantize_np(arr, bits, self._group, self._search)
            p = ops.qweight(qw, self._dtype, name=spec.name)

        self._cache.put(spec.name, qw)
        return p

    def materialize(self, spec: ParamSpec) -> tuple[Weight, Acquired, bool]:
        """The adopted parameter, how it was obtained, and whether it is held quantized."""

        if (ht := self._host_table(spec)) is not None:
            return ht, 'host', False

        if (p := self._native(spec)) is not None:
            return p, 'native', False

        if (p := self._native_matrix(spec)) is not None:
            return p, 'native', False

        if spec.bits is not None and (got := self._cached(spec)) is not None:
            return got[0], 'cache', got[1]

        if (bfp8 := self._block_fp8(spec)) is not None:
            return bfp8[0], 'quantize' if bfp8[1] else 'native', bfp8[1]

        if spec.bits is None and (got := self._cached(spec)) is not None:
            return got[0], 'cache', got[1]

        bits = spec.bits

        if bits is not None and (p := self._repacked(spec, bits)) is not None:
            return p, 'repack', True

        arr = self._read(spec)

        if bits is not None and arr.ndim == 3 and arr.shape[2] % self._group == 0:
            return self._quantized_experts(spec, arr, bits), 'quantize', True

        if bits is not None and arr.ndim == 2 and arr.shape[1] % self._group == 0:
            return self._quantized(spec, arr, bits), 'quantize', True

        if self._cache is not None:
            self._cache.put(spec.name, arr)

        ops = self._target_ops(spec.name)
        return ops.weight(arr, self._f32 if spec.keep_f32 else self._dtype, name=spec.name), 'dense', False
