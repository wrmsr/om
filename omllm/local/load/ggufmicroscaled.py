# ruff: noqa: N806
"""
GGML's NVFP4 and lossless-BF16 MXFP8 tensors as the microscaled weights the engine holds (ops/microscaled.py).

For NVFP4, the two layouts carry the same bytes, grouped differently:

    ggml    a row is super-blocks of 64 weights in 36 bytes: four scale bytes, one per 16 weights, then for each 16
            weights eight code bytes -- weights 0..7 in the bytes' low nibbles, weights 8..15 in their high nibbles
    ours    a row's codes two a byte in order, the low nibble first, and its scale bytes in an array of their own

A scale byte is the same E4M3 code in both and a nibble the same E2M1 code, so regrouping is all there is to do: no
value is decoded, and a file written from a checkpoint's own NVFP4 comes back as that checkpoint's bytes. The factor a
matrix has of its own (`outer`) is a tensor a GGUF keeps beside the weight, `<name>.scale`.

For MXFP8 experts that a lossless GGUF stores decoded as BF16 (GGUF has no native MXFP8 type), `mxfp8_from_ggml_bf16`
and `mxfp8_from_dense` recover an exact bit-identical MXFP8 representation (`e4m3(code) * 2^(scale - 127)` per 32-value
block) and self-verify every element against the decoded values, returning None for any non-MXFP8 or lossy tensor.

Written from the format's layout as llama.cpp reads it (the vendored `gguf.quants.NVFP4` decodes the same bytes).
"""
import concurrent.futures
import typing as ta

from omcore import check
from omcore import lang

from ..ops.microscaled import MicroscaledWeight
from ..ops.microscaled import e4m3_values
from ..ops.microscaled import pow2_scale_values


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


##


GGML_NVFP4_WEIGHTS = 64  # a super-block's weights
GGML_NVFP4_BYTES = 36  # ... and its bytes
GGML_NVFP4_BLOCKS = 4  # ... and its blocks of 16 weights, a scale each

MXFP8_BLOCK = 32
_MAX_WORKERS = 8


def microscaled_from_ggml_nvfp4(blocks: np.ndarray, outer: np.ndarray) -> MicroscaledWeight:
    """
    `blocks` uint8 [E, N, K / 64 * 36]: a stack of E matrices [N, K] as a GGUF stores them (and as the vendored
    reader hands an NVFP4 tensor: its bytes, memory-mapped); `outer` float32 [E]. Regrouped a matrix at a time in
    parallel across up to 8 worker threads: a model's stack is hundreds of megabytes, and one matrix's bytes stay in
    cache through the passes over them.
    """

    check.arg(blocks.dtype == np.uint8 and blocks.ndim == 3, f'{blocks.dtype=} {blocks.shape=}')
    E, N, B = (int(d) for d in blocks.shape)
    check.arg(B % GGML_NVFP4_BYTES == 0, f'{blocks.shape=} is not whole NVFP4 super-blocks')
    S = B // GGML_NVFP4_BYTES
    K = S * GGML_NVFP4_WEIGHTS
    n_blocks = S * GGML_NVFP4_BLOCKS

    codes = np.empty((E, N, K // 2), dtype=np.uint8)
    scales = np.empty((E, N, n_blocks), dtype=np.uint8)
    codes_view = codes.reshape(E, N, n_blocks, 8)

    def _regroup(e: int) -> None:
        sb = np.asarray(blocks[e]).reshape(N, S, GGML_NVFP4_BYTES)
        scales[e] = sb[:, :, :GGML_NVFP4_BLOCKS].reshape(N, n_blocks)

        # a block's eight code bytes, as four pairs: weights 2j and 2j + 1 are the low nibbles of pair j's two bytes,
        # weights 8 + 2j and 9 + 2j their high nibbles
        pairs = sb[:, :, GGML_NVFP4_BLOCKS:].reshape(N, n_blocks, 4, 2)
        first = pairs[..., 0]
        second = pairs[..., 1]
        # (uint8: the shift drops the second byte's high nibble)
        codes_view[e, :, :, :4] = (first & 0x0F) | (second << 4)
        codes_view[e, :, :, 4:] = (first >> 4) | (second & 0xF0)

    if E >= 4 and blocks.nbytes >= (4 << 20):
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(_MAX_WORKERS, E)) as pool:
            list(pool.map(_regroup, range(E)))
    else:
        for e in range(E):
            _regroup(e)

    return MicroscaledWeight(
        'nvfp4',
        codes,
        scales,
        np.ascontiguousarray(outer, dtype=np.float32),
        (E, N, K),
    )


def _pack_mxfp8_expert(
        arr: np.ndarray,
        e4m3_lut: np.ndarray,
        scale_lut: np.ndarray,
) -> tuple[np.ndarray, np.ndarray] | None:
    """
    Losslessly re-encode one `[N, K]` float32 matrix as MXFP8 (`codes` uint8 `[N, K]`, `scales` uint8 `[N, K // 32]`),
    or return None if any element does not round-trip bit-for-bit identically.
    """

    if not np.isfinite(arr).all():
        return None

    N, K = arr.shape
    nb = K // MXFP8_BLOCK
    b = np.ascontiguousarray(arr, dtype=np.float32).reshape(N, nb, MXFP8_BLOCK)
    amax = np.abs(b).max(axis=-1)  # [N, nb]

    amax_u32 = amax.view(np.uint32)
    e_max = ((amax_u32 >> 23) & 0xFF).astype(np.int32) - 127
    # E4M3 max finite value is 448 = 1.75 * 2^8; 1.875 * 2^8 = 480 would map to E4M3 NaN (0x7F), so bump the block
    # scale exponent by +1 whenever the block's largest mantissa exceeds 1.75 (0x600000 in float32 mantissa bits).
    need_hi = (amax_u32 & 0x7FFFFF) > 0x600000
    scale_exp = np.where(amax == 0.0, 0, e_max - np.where(need_hi, 7, 8))
    scale_exp = np.clip(scale_exp, -127, 127)
    scales = (scale_exp + 127).astype(np.uint8)

    inv_scale = np.ldexp(np.ones_like(amax, dtype=np.float32), -scale_exp)
    v = b * inv_scale[..., None]

    bits = v.view(np.uint32)
    sign = ((bits >> 24) & 0x80).astype(np.uint8)
    mag_bits = bits & 0x7FFFFFFF
    f_exp = (mag_bits >> 23).astype(np.int32) - 127
    f_mant = mag_bits & 0x7FFFFF

    is_norm = f_exp >= -6
    e4 = np.clip(f_exp + 7, 0, 15).astype(np.uint8)
    m3 = ((f_mant >> 20) & 0x7).astype(np.uint8)
    norm_code = (e4 << 3) | m3
    sub_code = np.clip(np.rint(np.abs(v) * np.float32(512.0)), 0, 7).astype(np.uint8)
    codes = sign | np.where(is_norm, norm_code, sub_code)

    decoded = e4m3_lut[codes] * scale_lut[scales][..., None]
    if not np.array_equal(decoded, b):
        return None

    return codes.reshape(N, K), scales


def mxfp8_from_dense(x: np.ndarray) -> MicroscaledWeight | None:
    """
    Losslessly pack a float32 `[E, N, K]` stack into MXFP8 (`K % 32 == 0`), or return None if any element cannot be
    represented bit-identically as `e4m3(code) * 2^(scale - 127)`.
    """

    if x.ndim != 3:
        return None
    E, N, K = (int(d) for d in x.shape)
    if E == 0 or K == 0 or K % MXFP8_BLOCK != 0:
        return None

    e4m3_lut = e4m3_values()
    scale_lut = pow2_scale_values()

    first = _pack_mxfp8_expert(np.asarray(x[0], dtype=np.float32), e4m3_lut, scale_lut)
    if first is None:
        return None

    codes = np.empty((E, N, K), dtype=np.uint8)
    scales = np.empty((E, N, K // MXFP8_BLOCK), dtype=np.uint8)
    codes[0], scales[0] = first

    def _pack(e: int) -> bool:
        got = _pack_mxfp8_expert(np.asarray(x[e], dtype=np.float32), e4m3_lut, scale_lut)
        if got is None:
            return False
        codes[e], scales[e] = got
        return True

    if E >= 4 and x.nbytes >= (4 << 20):
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(_MAX_WORKERS, E)) as pool:
            ok = all(pool.map(_pack, range(1, E)))
    else:
        ok = all(_pack(e) for e in range(1, E))

    if not ok:
        return None

    return MicroscaledWeight('mxfp8', codes, scales, None, (E, N, K))


def mxfp8_from_ggml_bf16(blocks: np.ndarray, shape: tuple[int, ...]) -> MicroscaledWeight | None:
    """
    Losslessly pack a GGML BF16 `[E, N, K]` tensor directly from its memory-mapped bytes (one expert at a time in
    parallel, avoiding a full-stack float32 copy), or return None if any value is not exact in MXFP8.
    """

    if len(shape) != 3:
        return None
    E, N, K = (int(d) for d in shape)
    if E == 0 or K == 0 or K % MXFP8_BLOCK != 0:
        return None

    raw_u16 = np.asarray(blocks).view(np.dtype('<u2')).reshape(E, N, K)
    e4m3_lut = e4m3_values()
    scale_lut = pow2_scale_values()

    def _decode_and_pack(e: int) -> tuple[np.ndarray, np.ndarray] | None:
        u32 = np.asarray(raw_u16[e], dtype=np.uint32)
        u32 <<= 16
        return _pack_mxfp8_expert(u32.view(np.float32), e4m3_lut, scale_lut)

    first = _decode_and_pack(0)
    if first is None:
        return None

    codes = np.empty((E, N, K), dtype=np.uint8)
    scales = np.empty((E, N, K // MXFP8_BLOCK), dtype=np.uint8)
    codes[0], scales[0] = first

    def _pack(e: int) -> bool:
        got = _decode_and_pack(e)
        if got is None:
            return False
        codes[e], scales[e] = got
        return True

    if E >= 4 and blocks.nbytes >= (4 << 20):
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(_MAX_WORKERS, E)) as pool:
            ok = all(pool.map(_pack, range(1, E)))
    else:
        ok = all(_pack(e) for e in range(1, E))

    if not ok:
        return None

    return MicroscaledWeight('mxfp8', codes, scales, None, (E, N, K))
