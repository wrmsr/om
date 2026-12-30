# ruff: noqa: N803 N806 N812
"""
Triton kernel for `TorchQWeight`: y = x @ dequant(w).T without materialising dequant(w).

Decode is memory-bound, and `TorchQWeight.linear` expands the weight to bf16 before every matmul, so a step reads
~2.5 bytes per parameter instead of 0.5 (int4) or 1 (int8). This kernel reads the packed codes once, dequantizes in
registers and feeds the tensor cores directly, so the traffic is the packed weight plus a few scales.

Layout is quant.QWeight's: q uint8 [N, K] (int8) or [N, K // 2] (int4, low nibble = even k, high nibble = odd k);
scale, bias [N, K // GROUP] in the compute dtype; w = q * scale + bias.

Each program computes a [BLOCK_M, BLOCK_N] output tile over the whole K axis. BLOCK_M is 16 (the tensor-core
minimum); rows beyond M are masked to zero, so M == 1 runs the same code and simply wastes lanes it was not going
to use anyway. For int4 the even and odd elements are two separate `tl.dot`s against the low- and high-nibble
planes, which avoids interleaving in registers. Scales are loaded once per group ([BLOCK_N, groups per block])
and broadcast over the group through a reshape, never gathered per element. Larger M (prefill) is compute-bound
and should keep using dequant + cuBLAS; `TorchOps.linear` switches at `triton_max_m`.

Shared memory: the software pipeline stages every load that feeds a `tl.dot`, so the per-stage footprint is the
x tiles plus the dequantized weight tiles in the activation dtype. At BLOCK_N=32, BLOCK_K=128 that is ~14 KB (bf16)
or ~26 KB (f32) per stage; consumer Blackwell (sm_120) allows ~99 KB per block, so BLOCK_K=256 with 3 stages in
f32 does not fit -- keep BLOCK_K at 128 and let f32 use 2 stages.

With `TRITON_INTERPRET=1` the kernel runs on CPU through Triton's numpy interpreter (slow, f32 only), which is
how `tests/test_torch_triton.py` checks it without a GPU.

!!! This module uses STDLIB `dataclasses`, not omcore's, on purpose: torch.compile cannot trace the construction of an
omcore frozen dataclass, and when it meets one inside a compiled step it silently runs the whole step eagerly. Read the
block above `GemvConfig` before adding or changing a dataclass here or anywhere else a compiled step reaches. !!!
"""
import dataclasses as dc  # STDLIB, deliberately: see the block above GemvConfig
import json
import os
import typing as ta

from omcore import check
from omcore import lang


if ta.TYPE_CHECKING:
    import torch  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import triton  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import triton.language as tl  # type: ignore[import-not-found,import-untyped,unused-ignore]
else:
    torch = lang.proxy_import('torch')
    triton = lang.proxy_import('triton')
    tl = lang.proxy_import('triton.language')


##


HAVE_TRITON = lang.can_import('triton')  # found, not imported: the kernels are jitted on first use

# Keep `a * b + c` fused into FMAs in every Triton kernel -- ours and the ones torch.compile generates. That is Triton
# 3.9's default, which 3.10 turns off: every tuned table and baseline here was measured with it, and the int4 GEMV is
# ~3% slower without it (the 27B's gate_up: 70 vs 73 us). An environment variable, regrettably: Triton warns at every
# compile unless this one is set, and it is read at compile time, so setting it here, before any kernel compiles,
# covers the process. setdefault leaves an explicit choice in the environment alone.
os.environ.setdefault('TRITON_DEFAULT_FP_FUSION', '1')

# (N, K, bits, dtype, config) -> (block_k, num_stages, split_k) that launched successfully; filled by `_resolve`, which
# is the only place a launch may fail and be retried smaller (keeps try/except out of the traced hot path)
_RESOLVED: dict[tuple[ta.Any, ...], tuple[int, int, int]] = {}


def _qlinear_kernel(
        x_ptr,
        q_ptr,
        s_ptr,
        b_ptr,
        y_ptr,
        M,
        N,
        K,
        stride_xm,
        stride_ym,
        BITS: tl.constexpr,
        GROUP: tl.constexpr,
        BLOCK_M: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
        SPLIT_K: tl.constexpr,
        IEEE: tl.constexpr,
):
    pid_n = tl.program_id(0)
    pid_m = tl.program_id(1)
    pid_s = tl.program_id(2)  # split-K slice; partial sums land in y[pid_s]
    rm = pid_m * BLOCK_M + tl.arange(0, BLOCK_M)
    rn = pid_n * BLOCK_N + tl.arange(0, BLOCK_N)
    m_mask = rm < M
    n_mask = rn < N
    n_groups = K // GROUP
    k_lo = pid_s * (K // SPLIT_K)
    k_hi = k_lo + K // SPLIT_K
    acc = tl.zeros((BLOCK_M, BLOCK_N), dtype=tl.float32)

    G: tl.constexpr = BLOCK_K // GROUP  # groups per K block
    rg = tl.arange(0, G)

    if BITS == 4:
        KB: tl.constexpr = BLOCK_K // 2  # packed bytes per row per block
        GB: tl.constexpr = GROUP // 2  # packed bytes per group
        rb = tl.arange(0, KB)
        for k0 in range(k_lo, k_hi, BLOCK_K):
            kb = k0 // 2 + rb  # byte columns
            ke = k0 + 2 * rb  # even element columns; odd = ke + 1
            gcol = k0 // GROUP + rg  # [G] group columns of the scale plane
            q = tl.load(q_ptr + rn[:, None] * (K // 2) + kb[None, :], mask=n_mask[:, None], other=0)
            s = tl.load(s_ptr + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            b = tl.load(b_ptr + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            s = s.to(tl.float32)[:, :, None]  # [BLOCK_N, G, 1]
            b = b.to(tl.float32)[:, :, None]
            lo = tl.reshape((q & 0xF).to(tl.float32), (BLOCK_N, G, GB)) * s + b
            hi = tl.reshape((q >> 4).to(tl.float32), (BLOCK_N, G, GB)) * s + b
            lo = tl.reshape(lo, (BLOCK_N, KB))  # w[:, even]
            hi = tl.reshape(hi, (BLOCK_N, KB))  # w[:, odd]
            xe = tl.load(x_ptr + rm[:, None] * stride_xm + ke[None, :], mask=m_mask[:, None], other=0.0)
            xo = tl.load(x_ptr + rm[:, None] * stride_xm + (ke + 1)[None, :], mask=m_mask[:, None], other=0.0)
            if IEEE:
                acc = tl.dot(xe, tl.trans(lo.to(xe.dtype)), acc, input_precision='ieee')
                acc = tl.dot(xo, tl.trans(hi.to(xo.dtype)), acc, input_precision='ieee')
            else:
                acc = tl.dot(xe, tl.trans(lo.to(xe.dtype)), acc)
                acc = tl.dot(xo, tl.trans(hi.to(xo.dtype)), acc)
    else:
        rk0 = tl.arange(0, BLOCK_K)
        for k0 in range(k_lo, k_hi, BLOCK_K):
            rk = k0 + rk0
            gcol = k0 // GROUP + rg
            q = tl.load(q_ptr + rn[:, None] * K + rk[None, :], mask=n_mask[:, None], other=0)
            s = tl.load(s_ptr + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            b = tl.load(b_ptr + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            s = s.to(tl.float32)[:, :, None]
            b = b.to(tl.float32)[:, :, None]
            w = tl.reshape(q.to(tl.float32), (BLOCK_N, G, GROUP)) * s + b
            w = tl.reshape(w, (BLOCK_N, BLOCK_K))
            xt = tl.load(x_ptr + rm[:, None] * stride_xm + rk[None, :], mask=m_mask[:, None], other=0.0)
            if IEEE:
                acc = tl.dot(xt, tl.trans(w.to(xt.dtype)), acc, input_precision='ieee')
            else:
                acc = tl.dot(xt, tl.trans(w.to(xt.dtype)), acc)

    y = acc.to(y_ptr.dtype.element_ty)
    y_base = y_ptr + pid_s * M * stride_ym
    tl.store(y_base + rm[:, None] * stride_ym + rn[None, :], y, mask=m_mask[:, None] & n_mask[None, :])


def _attn_decode_kernel(
        q_ptr,
        k_ptr,
        v_ptr,
        ks_ptr,
        vs_ptr,
        pos_ptr,
        m_ptr,
        l_ptr,
        o_ptr,
        stride_qb,
        stride_qh,
        stride_qt,
        stride_kb,
        stride_kh,
        stride_kl,
        stride_ob,
        stride_oh,
        stride_os,
        stride_om,
        stride_mb,
        stride_mh,
        stride_ms,
        stride_sb,
        stride_sh,
        T,
        G,
        KV,
        RB,
        BLOCK_M: tl.constexpr,
        BLOCK_N: tl.constexpr,
        D: tl.constexpr,
        SPLITS: tl.constexpr,
        IEEE: tl.constexpr,
        SCALE: tl.constexpr,
        FP8: tl.constexpr,
):
    """
    Decode attention over the static KV buffer that reads only the positions in use: the number of key blocks comes
    from `pos` (a device scalar) at run time, so one fixed CUDA graph serves every sequence length and the work
    grows with the sequence, not the capacity. One program per (batch, kv head, row block, split): a kv head's rows
    are its G query heads x T tokens (row g*T + t), BLOCK_M to a program and RB programs' worth (one, for a decode
    step and a short verify: Triton folds RB == 1 away); a program walks its share of the key blocks up to pos + T
    with an online softmax and writes partial (max, sum, acc); the wrapper merges the SPLITS partials
    (flash-decoding). Query row (g, t) may see keys <= pos + t. With FP8 the buffers hold e4m3 codes and ks / vs the
    per-position scales: a key's score is the dot with its codes times its scale, a value is its codes times its
    scale. SCALE is a constexpr rather than a runtime float: eager Triton types a Python float argument as fp32 but
    torch.compile passes one as fp64, which changed the running max's dtype mid-loop and failed compilation; a
    literal is fp32 wherever it meets fp32.
    """

    pid = tl.program_id(0)
    s = tl.program_id(1)
    bk = pid // RB
    b = bk // KV
    kvh = bk % KV
    rm = (pid % RB) * BLOCK_M + tl.arange(0, BLOCK_M)  # this program's rows of the kv head's G * T
    rd = tl.arange(0, D)
    g_of = rm // T
    t_of = rm % T
    row_ok = rm < G * T
    q_off = b * stride_qb + (kvh * G + g_of)[:, None] * stride_qh + t_of[:, None] * stride_qt + rd[None, :]
    q = tl.load(q_ptr + q_off, mask=row_ok[:, None], other=0.0)  # [BLOCK_M, D]
    pos = tl.load(pos_ptr)
    n_valid = pos + T
    n_blocks = (n_valid + BLOCK_N - 1) // BLOCK_N
    per = (n_blocks + SPLITS - 1) // SPLITS
    blk_lo = s * per
    blk_hi = tl.minimum(blk_lo + per, n_blocks)
    m_i = tl.full([BLOCK_M], float('-inf'), tl.float32)
    l_i = tl.zeros([BLOCK_M], tl.float32)
    acc = tl.zeros([BLOCK_M, D], tl.float32)
    kv_base = b * stride_kb + kvh * stride_kh
    for blk in range(blk_lo, blk_hi):
        j = blk * BLOCK_N + tl.arange(0, BLOCK_N)
        kmask = j < n_valid
        kv_off = kv_base + j[:, None] * stride_kl + rd[None, :]
        k = tl.load(k_ptr + kv_off, mask=kmask[:, None], other=0.0)  # [BLOCK_N, D]
        if FP8:
            k = k.to(q.dtype)
        if IEEE:
            sc = tl.dot(q, tl.trans(k), input_precision='ieee') * SCALE
        else:
            sc = tl.dot(q, tl.trans(k)) * SCALE
        if FP8:
            ksc = tl.load(ks_ptr + b * stride_sb + kvh * stride_sh + j, mask=kmask, other=0.0)
            sc = sc * ksc[None, :]
        allowed = (j[None, :] <= (pos + t_of)[:, None]) & kmask[None, :]
        sc = tl.where(allowed, sc, float('-inf'))
        m_new = tl.maximum(m_i, tl.max(sc, 1))
        m_safe = tl.where(m_new == float('-inf'), 0.0, m_new)  # rows with no key yet: keep p = 0, alpha = 0
        alpha = tl.exp(m_i - m_safe)
        p = tl.exp(sc - m_safe[:, None])
        l_i = l_i * alpha + tl.sum(p, 1)
        v = tl.load(v_ptr + kv_off, mask=kmask[:, None], other=0.0)
        if FP8:
            vsc = tl.load(vs_ptr + b * stride_sb + kvh * stride_sh + j, mask=kmask, other=0.0)
            v = (v.to(tl.float32) * vsc[:, None]).to(q.dtype)
        if IEEE:
            acc = acc * alpha[:, None] + tl.dot(p.to(v.dtype), v, input_precision='ieee')
        else:
            acc = acc * alpha[:, None] + tl.dot(p.to(v.dtype), v)
        m_i = m_new
    mo = b * stride_mb + kvh * stride_mh + s * stride_ms + rm
    tl.store(m_ptr + mo, m_i)
    tl.store(l_ptr + mo, l_i)
    oo = b * stride_ob + kvh * stride_oh + s * stride_os + rm[:, None] * stride_om + rd[None, :]
    tl.store(o_ptr + oo, acc)


def attn_decode(
        q: torch.Tensor,
        kbuf: torch.Tensor,
        vbuf: torch.Tensor,
        pos: torch.Tensor,
        scale: float,
        splits: int = 32,
        num_warps: int = 4,
        ks: torch.Tensor | None = None,
        vs: torch.Tensor | None = None,
) -> torch.Tensor:
    """
    Ops.sdpa_static on the length-aware kernel: q [B, H, T, D] for positions pos..pos+T-1, kbuf / vbuf [B, KV, L, D]
    (positions 0..pos+T-1 valid), pos a 0-d int device tensor -> [B, H, T, D] in q's dtype. A kv head's G*T query rows
    go BLOCK_M = 32 to a program: one program for a decode step or a short verify (24 heads / 4 = 6 per kv head, so T
    <= 5 on the 27B), more for a longer one -- each walks the keys again, so a long verify's attention costs its
    row blocks' multiple of a short one's. The partials of the `splits` programs per head are merged here with a few
    torch ops (graph-capturable). With ks / vs ([B, KV, L] float32 scales) the buffers are fp8 e4m3 codes.
    """

    B, H, T, D = q.shape
    KV = kbuf.shape[1]
    G = H // KV
    m, l, o = _attn_decode_splits(q, kbuf, vbuf, pos, scale, splits, num_warps, ks, vs)

    # Merge the splits: softmax over all keys = weighted combination of the per-split partials. These lines are part
    # of a compiled step's graph and are to be left as they are written: rewritten to the same arithmetic (the
    # division moved after the rows are cut out, a `where` on the maximum) a compiled step rounded differently, and
    # the 27B's transcripts under several draft lengths parted from their baseline near token 209 while the
    # one-length ones still matched (2026-11-22). `attn_decode_partials` has its own.
    mx = m.amax(2, keepdim=True)  # [B, KV, 1, BM]
    w = torch.exp(m - mx)  # [B, KV, S, BM]; a split with no keys has m = -inf -> weight 0
    lsum = (w * l).sum(2)  # [B, KV, BM]
    out = (w[..., None] * o).sum(2) / lsum[..., None]  # [B, KV, BM, D]
    out = out[:, :, :G * T].reshape(B, KV, G, T, D).reshape(B, H, T, D)
    return out.to(q.dtype)


def attn_decode_partials(
        q: torch.Tensor,
        kbuf: torch.Tensor,
        vbuf: torch.Tensor,
        pos: torch.Tensor,
        scale: float,
        splits: int = 32,
        num_warps: int = 4,
        ks: torch.Tensor | None = None,
        vs: torch.Tensor | None = None,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """
    `attn_decode` short of its last division: per query row, its keys' scores' maximum `m` [B, H, T], and -- relative
    to it -- their exponentials' sum `l` [B, H, T] and the values weighted by them `o` [B, H, T, D], all float32. The
    attention's output is o / l; what else a softmax holds (other keys scored some other way, a sink) merges with
    these as one more partial. A row that sees no key (pos + t < 0) has m = -inf, l = 0, o = 0.
    """

    B, H, T, D = q.shape
    KV = kbuf.shape[1]
    G = H // KV
    m, l, o = _attn_decode_splits(q, kbuf, vbuf, pos, scale, splits, num_warps, ks, vs)

    mx = m.amax(2, keepdim=True)  # [B, KV, 1, BM]
    w = torch.exp(m - torch.where(mx == float('-inf'), 0.0, mx))  # [B, KV, S, BM]; a split with no keys: weight 0
    lsum = (w * l).sum(2)  # [B, KV, BM]
    osum = (w[..., None] * o).sum(2)  # [B, KV, BM, D]

    def rows_of(x: torch.Tensor) -> torch.Tensor:
        return x[:, :, :G * T].reshape(B, KV, G, T, *x.shape[3:]).reshape(B, H, T, *x.shape[3:])

    return rows_of(mx[:, :, 0]), rows_of(lsum), rows_of(osum)


def _attn_decode_splits(
        q: torch.Tensor,
        kbuf: torch.Tensor,
        vbuf: torch.Tensor,
        pos: torch.Tensor,
        scale: float,
        splits: int,
        num_warps: int,
        ks: torch.Tensor | None,
        vs: torch.Tensor | None,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """
    The decode attention kernel's launch: each split of the keys' partials, for every query row padded to whole
    blocks -- m, l [B, KV, splits, BM] and o [B, KV, splits, BM, D], float32 (a split with no keys: m = -inf).
    """

    B, H, T, D = q.shape
    KV = kbuf.shape[1]
    G = H // KV
    block_m = 32
    rb = triton.cdiv(G * T, block_m)
    rows = rb * block_m
    if D & (D - 1):
        raise ValueError(f'head_dim {D} must be a power of two')
    q = q.contiguous()
    if kbuf.stride(-1) != 1 or vbuf.stride(-1) != 1:
        raise ValueError('KV buffers must be contiguous along head_dim')
    m = torch.empty((B, KV, splits, rows), dtype=torch.float32, device=q.device)
    l = torch.empty_like(m)
    o = torch.empty((B, KV, splits, rows, D), dtype=torch.float32, device=q.device)
    fp8 = ks is not None
    if fp8:
        ks = check.not_none(ks).contiguous()
        vs = check.not_none(vs).contiguous()
    else:
        ks = vs = m  # unread
    ensure_kernels()

    def launch(block_m_: int, block_n_: int, num_stages: int) -> None:
        _attn_jit[(B * KV * rb, splits)](
            q,
            kbuf,
            vbuf,
            ks,
            vs,
            pos,
            m,
            l,
            o,
            q.stride(0),
            q.stride(1),
            q.stride(2),
            kbuf.stride(0),
            kbuf.stride(1),
            kbuf.stride(2),
            o.stride(0),
            o.stride(1),
            o.stride(2),
            o.stride(3),
            m.stride(0),
            m.stride(1),
            m.stride(2),
            ks.stride(0) if fp8 else 0,
            ks.stride(1) if fp8 else 0,
            T,
            G,
            KV,
            rb,
            BLOCK_M=block_m_,
            BLOCK_N=block_n_,
            D=D,
            SPLITS=splits,
            IEEE=(q.dtype == torch.float32),
            SCALE=float(scale),
            FP8=fp8,
            num_warps=num_warps,
            num_stages=num_stages,
        )

    cfg = _ATTN_CFG.get(('decode', D, q.dtype, fp8))
    if cfg is None:
        _resolve_attn('decode', (D, q.dtype, fp8), launch)
    else:
        launch(*cfg)
    return m, l, o


def _attn_window_decode_kernel(
        q_ptr,
        k_ptr,
        v_ptr,
        ks_ptr,
        vs_ptr,
        base_ptr,
        pos_ptr,
        m_ptr,
        l_ptr,
        o_ptr,
        stride_qb,
        stride_qh,
        stride_qt,
        stride_kb,
        stride_kh,
        stride_kl,
        stride_ob,
        stride_oh,
        stride_os,
        stride_om,
        stride_mb,
        stride_mh,
        stride_ms,
        stride_sb,
        stride_sh,
        T,
        G,
        KV,
        RB,
        SLOTS,
        BLOCK_M: tl.constexpr,
        BLOCK_N: tl.constexpr,
        D: tl.constexpr,
        SPLITS: tl.constexpr,
        WINDOW: tl.constexpr,
        IEEE: tl.constexpr,
        SCALE: tl.constexpr,
        FP8: tl.constexpr,
):
    """
    Sliding-window flash-decoding kernel for plain GQA (no relative bias or sink): `SLOTS` consecutive keys/values
    starting at device offset `base_ptr`, slot j representing logical position `pos + T - SLOTS + j`. Skips leading
    padding slots before sequence start (position 0) and outside the `WINDOW` span, so work grows with active keys
    up to `WINDOW`. Supports both plain (BF16/F16/F32) and FP8 KV buffers.
    """

    pid = tl.program_id(0)
    s = tl.program_id(1)
    bk = pid // RB
    b = bk // KV
    kvh = bk % KV
    rm = (pid % RB) * BLOCK_M + tl.arange(0, BLOCK_M)
    rd = tl.arange(0, D)
    g_of = rm // T
    t_of = rm % T
    row_ok = rm < G * T
    q_off = b * stride_qb + (kvh * G + g_of)[:, None] * stride_qh + t_of[:, None] * stride_qt + rd[None, :]
    q = tl.load(q_ptr + q_off, mask=row_ok[:, None], other=0.0)

    pos = tl.load(pos_ptr)
    base = tl.load(base_ptr)
    s_lo = tl.maximum(0, tl.maximum(SLOTS - T - pos, SLOTS - T - WINDOW + 1))
    n_active = tl.maximum(0, SLOTS - s_lo)
    n_blocks = (n_active + BLOCK_N - 1) // BLOCK_N
    per = (n_blocks + SPLITS - 1) // SPLITS
    blk_lo = s * per
    blk_hi = tl.minimum(blk_lo + per, n_blocks)

    m_i = tl.full([BLOCK_M], float('-inf'), tl.float32)
    l_i = tl.zeros([BLOCK_M], tl.float32)
    acc = tl.zeros([BLOCK_M, D], tl.float32)
    kv_base = b * stride_kb + kvh * stride_kh
    for blk in range(blk_lo, blk_hi):
        j = s_lo + blk * BLOCK_N + tl.arange(0, BLOCK_N)
        kmask = j < SLOTS
        buf_j = base + j
        kv_off = kv_base + buf_j[:, None] * stride_kl + rd[None, :]
        k = tl.load(k_ptr + kv_off, mask=kmask[:, None], other=0.0)
        if FP8:
            k = k.to(q.dtype)
        if IEEE:
            sc = tl.dot(q, tl.trans(k), input_precision='ieee') * SCALE
        else:
            sc = tl.dot(q, tl.trans(k)) * SCALE
        if FP8:
            ksc = tl.load(ks_ptr + b * stride_sb + kvh * stride_sh + buf_j, mask=kmask, other=0.0)
            sc = sc * ksc[None, :]
        kpos = pos + T - SLOTS + j
        delta = (SLOTS - T + t_of)[:, None] - j[None, :]
        allowed = kmask[None, :] & (kpos[None, :] >= 0) & (delta >= 0) & (delta < WINDOW)
        sc = tl.where(allowed, sc, float('-inf'))
        m_new = tl.maximum(m_i, tl.max(sc, 1))
        m_safe = tl.where(m_new == float('-inf'), 0.0, m_new)
        alpha = tl.exp(m_i - m_safe)
        p = tl.exp(sc - m_safe[:, None])
        l_i = l_i * alpha + tl.sum(p, 1)
        v = tl.load(v_ptr + kv_off, mask=kmask[:, None], other=0.0)
        if FP8:
            vsc = tl.load(vs_ptr + b * stride_sb + kvh * stride_sh + buf_j, mask=kmask, other=0.0)
            v = (v.to(tl.float32) * vsc[:, None]).to(q.dtype)
        if IEEE:
            acc = acc * alpha[:, None] + tl.dot(p.to(v.dtype), v, input_precision='ieee')
        else:
            acc = acc * alpha[:, None] + tl.dot(p.to(v.dtype), v)
        m_i = m_new

    mo = b * stride_mb + kvh * stride_mh + s * stride_ms + rm
    tl.store(m_ptr + mo, m_i)
    tl.store(l_ptr + mo, l_i)
    oo = b * stride_ob + kvh * stride_oh + s * stride_os + rm[:, None] * stride_om + rd[None, :]
    tl.store(o_ptr + oo, acc)


def attn_window_decode(
        q: torch.Tensor,
        kbuf: torch.Tensor,
        vbuf: torch.Tensor,
        base: torch.Tensor,
        slots: int,
        pos: torch.Tensor,
        scale: float,
        window: int,
        splits: int = 8,
        num_warps: int = 4,
        ks: torch.Tensor | None = None,
        vs: torch.Tensor | None = None,
) -> torch.Tensor:
    """
    Plain sliding-window flash-decoding over `slots` entries of `kbuf` / `vbuf` starting at 0-d device int `base`,
    for `q [B, H, T, D]` at positions `pos .. pos + T - 1`. Supports plain and FP8 KV buffers.
    """

    B, H, T, D = q.shape
    KV = kbuf.shape[1]
    G = H // KV
    if D & (D - 1):
        raise ValueError(f'head_dim {D} must be a power of two')
    fp8 = ks is not None
    if fp8:
        ks = check.not_none(ks)
        vs = check.not_none(vs)
    else:
        ks = vs = q
    ensure_kernels()
    bm = 32
    rb = triton.cdiv(G * T, bm)
    rows = rb * bm
    m = torch.empty((B, KV, splits, rows), dtype=torch.float32, device=q.device)
    l = torch.empty((B, KV, splits, rows), dtype=torch.float32, device=q.device)
    o = torch.empty((B, KV, splits, rows, D), dtype=torch.float32, device=q.device)
    base_i32 = base if base.dtype == torch.int32 else base.to(torch.int32)
    pos_i32 = pos if pos.dtype == torch.int32 else pos.to(torch.int32)

    def launch(block_m_: int, block_n_: int, num_stages: int) -> None:
        _attn_window_decode_jit[(B * KV * rb, splits)](
            q,
            kbuf,
            vbuf,
            ks,
            vs,
            base_i32,
            pos_i32,
            m,
            l,
            o,
            q.stride(0),
            q.stride(1),
            q.stride(2),
            kbuf.stride(0),
            kbuf.stride(1),
            kbuf.stride(2),
            o.stride(0),
            o.stride(1),
            o.stride(2),
            o.stride(3),
            m.stride(0),
            m.stride(1),
            m.stride(2),
            ks.stride(0) if fp8 else 0,
            ks.stride(1) if fp8 else 0,
            T,
            G,
            KV,
            rb,
            slots,
            BLOCK_M=block_m_,
            BLOCK_N=block_n_,
            D=D,
            SPLITS=splits,
            WINDOW=window,
            IEEE=(q.dtype == torch.float32),
            SCALE=float(scale),
            FP8=fp8,
            num_warps=num_warps,
            num_stages=num_stages,
        )

    cfg = _ATTN_CFG.get(('decode', D, q.dtype, fp8))
    if cfg is None:
        _resolve_attn('decode', (D, q.dtype, fp8), launch)
    else:
        launch(*cfg)

    mx = m.amax(2, keepdim=True)
    w = torch.exp(m - mx)
    lsum = (w * l).sum(2)
    out = (w[..., None] * o).sum(2) / lsum[..., None]
    out = out[:, :, :G * T].reshape(B, KV, G, T, D).reshape(B, H, T, D)
    return out.to(q.dtype)


def _attn_prefill_kernel(
        q_ptr,
        k_ptr,
        v_ptr,
        ks_ptr,
        vs_ptr,
        o_ptr,
        stride_qh,
        stride_qt,
        stride_kh,
        stride_kl,
        stride_oh,
        stride_ot,
        stride_sh,
        T,
        past,
        G,
        BLOCK_M: tl.constexpr,
        BLOCK_N: tl.constexpr,
        D: tl.constexpr,
        IEEE: tl.constexpr,
        SCALE: tl.constexpr,
        FP8: tl.constexpr,
        WINDOW: tl.constexpr,
):
    """
    Prefill attention (flash-attention forward) for T new queries against past + T keys, causal with the offset: query i
    sees keys j <= past + i (and with WINDOW > 0, j > past + i - WINDOW). One program per (batch*head, block of BLOCK_M
    queries); it walks only the key blocks overlapping its window with an online softmax and never touches blocks above
    the diagonal or before the window, so a chunk of a long prompt never materialises a [T, L] mask. Batch and head are
    one folded axis (the wrapper passes strides); head h reads kv head h // G.
    """

    pid_m = tl.program_id(0)
    bh = tl.program_id(1)
    bkv = bh // G  # kv row of this head: (b*H + h) // G == b*KV + h // G when heads are folded as b*H + h
    rm = pid_m * BLOCK_M + tl.arange(0, BLOCK_M)
    rd = tl.arange(0, D)
    q_ok = rm < T
    q = tl.load(q_ptr + bh * stride_qh + rm[:, None] * stride_qt + rd[None, :], mask=q_ok[:, None], other=0.0)
    m_i = tl.full([BLOCK_M], float('-inf'), tl.float32)
    l_i = tl.zeros([BLOCK_M], tl.float32)
    acc = tl.zeros([BLOCK_M, D], tl.float32)
    n_keys = past + tl.minimum((pid_m + 1) * BLOCK_M, T)  # the last query of this block sees keys < n_keys
    if WINDOW > 0:
        q_first = past + pid_m * BLOCK_M
        start_lo = tl.maximum(0, q_first - (WINDOW - 1))
        start_lo = (start_lo // BLOCK_N) * BLOCK_N
    else:
        start_lo = 0
    for start in range(start_lo, n_keys, BLOCK_N):
        j = start + tl.arange(0, BLOCK_N)
        kmask = j < n_keys
        kv_off = bkv * stride_kh + j[:, None] * stride_kl + rd[None, :]
        k = tl.load(k_ptr + kv_off, mask=kmask[:, None], other=0.0)
        if FP8:
            k = k.to(q.dtype)
        if IEEE:
            sc = tl.dot(q, tl.trans(k), input_precision='ieee') * SCALE
        else:
            sc = tl.dot(q, tl.trans(k)) * SCALE
        if FP8:
            ksc = tl.load(ks_ptr + bkv * stride_sh + j, mask=kmask, other=0.0)
            sc = sc * ksc[None, :]
        if WINDOW > 0:
            qpos = (past + rm)[:, None]
            allowed = (j[None, :] <= qpos) & (j[None, :] > qpos - WINDOW) & kmask[None, :]
        else:
            allowed = (j[None, :] <= (past + rm)[:, None]) & kmask[None, :]
        sc = tl.where(allowed, sc, float('-inf'))
        m_new = tl.maximum(m_i, tl.max(sc, 1))
        m_safe = tl.where(m_new == float('-inf'), 0.0, m_new)
        alpha = tl.exp(m_i - m_safe)
        p = tl.exp(sc - m_safe[:, None])
        l_i = l_i * alpha + tl.sum(p, 1)
        v = tl.load(v_ptr + kv_off, mask=kmask[:, None], other=0.0)
        if FP8:
            vsc = tl.load(vs_ptr + bkv * stride_sh + j, mask=kmask, other=0.0)
            v = (v.to(tl.float32) * vsc[:, None]).to(q.dtype)
        if IEEE:
            acc = acc * alpha[:, None] + tl.dot(p.to(v.dtype), v, input_precision='ieee')
        else:
            acc = acc * alpha[:, None] + tl.dot(p.to(v.dtype), v)
        m_i = m_new
    out = acc / l_i[:, None]
    o_off = bh * stride_oh + rm[:, None] * stride_ot + rd[None, :]
    tl.store(o_ptr + o_off, out.to(o_ptr.dtype.element_ty), mask=q_ok[:, None])


def _attn_rows_alike(a: torch.Tensor, b: torch.Tensor) -> bool:
    """
    Whether a and b ([B, KV, L, ...]) can be addressed by one set of strides with the batch folded into the heads:
    the same layout, and a batch stride of KV head strides -- true of contiguous tensors and of slices along L of them.
    """

    return a.stride() == b.stride() and (a.shape[0] == 1 or a.stride(0) == a.shape[1] * a.stride(1))


def attn_prefill(
        q: torch.Tensor,
        k: torch.Tensor,
        v: torch.Tensor,
        scale: float,
        past: int,
        num_warps: int = 4,
        ks: torch.Tensor | None = None,
        vs: torch.Tensor | None = None,
        window: int = 0,
) -> torch.Tensor:
    """
    Ops.sdpa for prefill on the flash-attention kernel: q [B, H, T, D], k / v [B, KV, past + T, D] -> [B, H, T, D],
    query i attending keys <= past + i (and with window > 0, > past + i - window). Requires D a power of two (<= 256).
    With ks / vs ([B, KV, past + T] float32) k / v are fp8 e4m3 codes with per-position scales. k / v (and ks / vs) are
    read where they are when they are the first past + T positions of larger buffers (a prefill into reserved KV:
    Ops.kv_reserve) -- the kernel takes the head and position strides -- and copied only when their layout is something
    else.
    """

    B, H, T, D = q.shape
    KV = k.shape[1]
    G = H // KV
    if D & (D - 1):
        raise ValueError(f'head_dim {D} must be a power of two')
    q = q.contiguous()
    if not (_attn_rows_alike(k, v) and k.stride(3) == 1):
        k = k.contiguous()
        v = v.contiguous()
    out = torch.empty_like(q)
    fp8 = ks is not None
    if fp8:
        ks = check.not_none(ks)
        vs = check.not_none(vs)
        if not (_attn_rows_alike(ks, vs) and ks.stride(2) == 1):
            ks = ks.contiguous()
            vs = vs.contiguous()
    else:
        ks = vs = out  # unread
    # batch and head folded: q / out [B*H, T, D]; k / v [B*KV, L, D]; kv row of head bh is bh // G because
    # (b*H + h) // G == b*KV + h // G when H == KV*G
    ensure_kernels()

    def launch(block_m_: int, block_n_: int, num_stages: int) -> None:
        _attn_prefill_jit[(triton.cdiv(T, block_m_), B * H)](
            q,
            k,
            v,
            ks,
            vs,
            out,
            q.stride(1),
            q.stride(2),
            k.stride(1),
            k.stride(2),
            out.stride(1),
            out.stride(2),
            ks.stride(1) if fp8 else 0,
            T,
            past,
            G,
            BLOCK_M=block_m_,
            BLOCK_N=block_n_,
            D=D,
            IEEE=(q.dtype == torch.float32),
            SCALE=float(scale),
            FP8=fp8,
            WINDOW=window,
            num_warps=num_warps,
            num_stages=num_stages,
        )

    cfg = _ATTN_CFG.get(('prefill', D, q.dtype, fp8))
    if cfg is None:
        _resolve_attn('prefill', (D, q.dtype, fp8), launch)
    else:
        launch(*cfg)
    return out


# The jitted kernels, module globals so that torch.compile sees plain `JITFunction` objects when it traces the wrappers
# below (it then lowers `kernel[grid](...)` as a user-defined Triton kernel; anything less direct -- a factory call, an
# attribute of a namespace -- it traces as Python and recompiles per shape). None until `ensure_kernels`, which TorchOps
# calls when it is constructed with Triton on, so importing this module still imports neither triton nor torch.
_qlinear_jit: ta.Any = None
_fma_jit: ta.Any = None
_mlinear_jit: ta.Any = None
_mgemv_jit: ta.Any = None
_experts_jit: ta.Any = None
_fp8_experts_jit: ta.Any = None
_mexperts_jit: ta.Any = None
_mexperts_tiered_jit: ta.Any = None
_pack_expert_groups_jit: ta.Any = None
_mexperts_tiered_grouped_jit: ta.Any = None
_dequant_jit: ta.Any = None
_fp8_dequant_jit: ta.Any = None
_mdequant_jit: ta.Any = None
_attn_jit: ta.Any = None
_attn_window_decode_jit: ta.Any = None
_attn_prefill_jit: ta.Any = None


def ensure_kernels() -> None:
    """
    Jit the kernels (once). `triton.jit` is applied here rather than as decorators so the kernel bodies above are plain
    functions until this runs. Triton resolves `tl` through the kernel function's globals and wants the real
    `triton.language` module there (the interpreter checks identity), so the proxies are replaced by the modules at this
    point.
    """

    global _qlinear_jit, _fma_jit, _mlinear_jit, _mgemv_jit
    global _experts_jit, _fp8_experts_jit, _dequant_jit, _fp8_dequant_jit
    global _attn_jit, _attn_window_decode_jit, _attn_prefill_jit
    global _mexperts_jit, _mexperts_tiered_jit, _pack_expert_groups_jit, _mexperts_tiered_grouped_jit, _mdequant_jit

    if _qlinear_jit is not None:
        return
    import importlib

    g = globals()
    g['triton'] = importlib.import_module('triton')
    g['tl'] = importlib.import_module('triton.language')
    # Triton compiles a variant of a kernel per combination of its integer arguments' properties -- "is 1" and "is a
    # multiple of 16" -- so arguments that follow the prompt's length (rows, tokens, positions, the strides that scale
    # with them) would compile new variants mid-request, a second or two each, the first time a machine sees a 16-token
    # prompt or a resume at an odd position. Those arguments are pinned: no alignment variants for the GEMV's rows and
    # the DeltaNet's token count (their "is 1" variant is the decode step's, compiled by any warm-up), none at all for
    # the prefill attention's.
    _fma_jit = triton.jit(_qgemv_fma_kernel, do_not_specialize_on_alignment=['M'])
    _mlinear_jit = triton.jit(_mlinear_kernel, do_not_specialize_on_alignment=['M'])
    _mgemv_jit = triton.jit(_mgemv_linear_kernel)
    _experts_jit = triton.jit(_qgemv_experts_kernel)
    _fp8_experts_jit = triton.jit(_fp8_block_gemv_experts_kernel)
    _mexperts_jit = triton.jit(_mgemv_experts_kernel)
    _mexperts_tiered_jit = triton.jit(_mgemv_experts_tiered_kernel)
    _pack_expert_groups_jit = triton.jit(_pack_expert_groups_kernel, do_not_specialize=['R'])
    _mexperts_tiered_grouped_jit = triton.jit(_mgemv_experts_tiered_grouped_kernel)
    _mdequant_jit = triton.jit(_mdequant_kernel, do_not_specialize_on_alignment=['N'])
    _fp8_dequant_jit = triton.jit(_fp8_block_dequant_kernel, do_not_specialize_on_alignment=['N'])
    _attn_jit = triton.jit(_attn_decode_kernel, do_not_specialize_on_alignment=['T', 'RB'])
    _attn_window_decode_jit = triton.jit(
        _attn_window_decode_kernel,
        do_not_specialize_on_alignment=['T', 'RB', 'SLOTS'],
    )
    _attn_prefill_jit = triton.jit(_attn_prefill_kernel, do_not_specialize=['stride_sh', 'T', 'past'])
    _dequant_jit = triton.jit(_dequant_kernel, do_not_specialize_on_alignment=['N'])
    _qlinear_jit = triton.jit(  # last: it is the "built" flag
        _qlinear_kernel,
        do_not_specialize_on_alignment=['M'],
    )


# attention launch configurations that fit the GPU's shared memory, resolved per (kind, head_dim, dtype) on first use:
# the tiles are [BLOCK, D] and D = 256 is big, so the first choice can exceed consumer Blackwell's 99 KB
_ATTN_CFG: dict[tuple[ta.Any, ...], tuple[int, int, int]] = {}
_ATTN_LADDER: dict[str, tuple[tuple[int, int, int], ...]] = {
    # (block_m, block_n, num_stages), largest first
    'decode': ((32, 64, 2), (32, 32, 2), (32, 32, 1), (32, 16, 1)),
    'prefill': ((64, 64, 2), (64, 32, 2), (32, 32, 2), (32, 32, 1), (32, 16, 1)),
}


def kernel_variants(name: str) -> int:
    """
    How many variants Triton has compiled of one of this module's kernels ('gemv', 'gemv_fma', 'gemv_experts',
    'gemv_microscaled_experts', 'gemv_microscaled_experts_tiered', 'gemv_microscaled_experts_tiered_grouped',
    'dequant', 'dequant_microscaled', 'attn_decode', 'attn_prefill') in this process: what a test counts to see that
    prompt lengths do not multiply them (see ensure_kernels). 0 before the kernel is first launched, and under the
    interpreter, which compiles nothing.
    """

    jit = {
        'gemv': _qlinear_jit,
        'gemv_fma': _fma_jit,
        'gemv_microscaled': _mgemv_jit,
        'linear_microscaled': _mlinear_jit,
        'gemv_experts': _experts_jit,
        'gemv_fp8_block_experts': _fp8_experts_jit,
        'gemv_microscaled_experts': _mexperts_jit,
        'gemv_microscaled_experts_tiered': _mexperts_tiered_jit,
        'gemv_microscaled_experts_tiered_grouped': _mexperts_tiered_grouped_jit,
        'dequant': _dequant_jit,
        'dequant_fp8_block': _fp8_dequant_jit,
        'dequant_microscaled': _mdequant_jit,
        'attn_decode': _attn_jit,
        'attn_window_decode': _attn_window_decode_jit,
        'attn_prefill': _attn_prefill_jit,
    }[name]
    return sum(len(caches[0]) for caches in getattr(jit, 'device_caches', {}).values())


def _resolve_attn(
        kind: str,
        key: tuple[ta.Any, ...],
        launch: ta.Callable[[int, int, int], None],
) -> tuple[int, int, int]:
    """
    First use of an attention kernel for (head_dim, dtype): walk the ladder until a configuration launches (the
    successful attempt does the work), remember it. try/except lives here, off the hot path torch.compile traces (by
    then the entry exists: TorchOps.compile_fn runs every step once eagerly before compiling).
    """

    for cfg in _ATTN_LADDER[kind]:
        try:
            launch(*cfg)
        except triton.runtime.errors.OutOfResources:
            continue
        _ATTN_CFG[(kind, *key)] = cfg
        return cfg
    raise RuntimeError(f'no {kind} attention configuration fits this GPU for head_dim {key[0]}')


def _qgemv_fma_kernel(
        x_ptr,
        q_ptr,
        s_ptr,
        b_ptr,
        y_ptr,
        M,
        N,
        K,
        stride_xm,
        stride_ym,
        BITS: tl.constexpr,
        GROUP: tl.constexpr,
        BLOCK_M: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
        SPLIT_K: tl.constexpr,
):
    """
    The same GEMV as _qlinear_kernel without tensor cores: for M <= BLOCK_M (<= 8) rows the products are plain FMAs
    reduced along K in registers, so the dequantized weight tile never goes through shared memory -- what every int4
    GEMV in llama.cpp / exllama does for small M. Which formulation streams faster on a given GPU is for the tuner to
    decide (GemvConfig.fma). Rows are accumulated into a [BLOCK_M, BLOCK_N] tile with a masked add per row (Triton has
    no row assignment; a per-row list does not survive its loops).
    """

    pid_n = tl.program_id(0)
    pid_s = tl.program_id(1)
    rm = tl.arange(0, BLOCK_M)
    rn = pid_n * BLOCK_N + tl.arange(0, BLOCK_N)
    n_mask = rn < N
    n_groups = K // GROUP
    k_lo = pid_s * (K // SPLIT_K)
    k_hi = k_lo + K // SPLIT_K
    G: tl.constexpr = BLOCK_K // GROUP
    rg = tl.arange(0, G)
    acc = tl.zeros((BLOCK_M, BLOCK_N), dtype=tl.float32)
    if BITS == 4:
        KB: tl.constexpr = BLOCK_K // 2
        GB: tl.constexpr = GROUP // 2
        rb = tl.arange(0, KB)
        for k0 in range(k_lo, k_hi, BLOCK_K):
            kb = k0 // 2 + rb
            ke = k0 + 2 * rb
            gcol = k0 // GROUP + rg
            q = tl.load(q_ptr + rn[:, None] * (K // 2) + kb[None, :], mask=n_mask[:, None], other=0)
            s = tl.load(s_ptr + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            b = tl.load(b_ptr + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            s = s.to(tl.float32)[:, :, None]
            b = b.to(tl.float32)[:, :, None]
            lo = tl.reshape(tl.reshape((q & 0xF).to(tl.float32), (BLOCK_N, G, GB)) * s + b, (BLOCK_N, KB))
            hi = tl.reshape(tl.reshape((q >> 4).to(tl.float32), (BLOCK_N, G, GB)) * s + b, (BLOCK_N, KB))
            for mi in tl.static_range(BLOCK_M):
                # Rows past M are skipped by a branch, not masked into the loads. With M == 1 (Triton specializes it to
                # a constant) the branch folds away at compile time, as the old `(ke < K) & (mi < M)` mask did; a
                # mask that cannot fold, like `ke < tl.where(mi < M, K, 0)`, keeps all BLOCK_M rows' loads and FMAs and
                # made M == 1 3x slower. And the old mask itself fails under Triton's interpreter since 3.9: comparison
                # results are tagged with the operands' dtype (int32, not int1), so splatting the scalar `mi < M` into
                # the `&` produced an int32 mask, which its load now rejects ("mask has unsupported dtype").
                if mi < M:
                    xm = ke < K
                    xe = tl.load(x_ptr + mi * stride_xm + ke, mask=xm, other=0.0).to(tl.float32)
                    xo = tl.load(x_ptr + mi * stride_xm + ke + 1, mask=xm, other=0.0).to(tl.float32)
                    row = tl.sum(lo * xe[None, :], 1) + tl.sum(hi * xo[None, :], 1)  # [BLOCK_N]
                    acc += tl.where(rm[:, None] == mi, row[None, :], 0.0)
    else:
        rk0 = tl.arange(0, BLOCK_K)
        for k0 in range(k_lo, k_hi, BLOCK_K):
            rk = k0 + rk0
            gcol = k0 // GROUP + rg
            q = tl.load(q_ptr + rn[:, None] * K + rk[None, :], mask=n_mask[:, None], other=0)
            s = tl.load(s_ptr + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            b = tl.load(b_ptr + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            s = s.to(tl.float32)[:, :, None]
            b = b.to(tl.float32)[:, :, None]
            w = tl.reshape(tl.reshape(q.to(tl.float32), (BLOCK_N, G, GROUP)) * s + b, (BLOCK_N, BLOCK_K))
            for mi in tl.static_range(BLOCK_M):
                if mi < M:  # a branch, not a mask term: see the int4 loop above
                    xt = tl.load(x_ptr + mi * stride_xm + rk, mask=rk < K, other=0.0).to(tl.float32)
                    row = tl.sum(w * xt[None, :], 1)
                    acc += tl.where(rm[:, None] == mi, row[None, :], 0.0)
    y_base = y_ptr + pid_s * M * stride_ym
    y = acc.to(y_ptr.dtype.element_ty)
    tl.store(y_base + rm[:, None] * stride_ym + rn[None, :], y, mask=(rm[:, None] < M) & n_mask[None, :])


def _qgemv_experts_kernel(
        x_ptr,
        e_ptr,
        q_ptr,
        s_ptr,
        b_ptr,
        y_ptr,
        N,
        K,
        stride_x,
        stride_y,
        stride_qe,
        stride_se,
        BITS: tl.constexpr,
        GROUP: tl.constexpr,
        X_DIV: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
):
    """
    One GEMV per row r against expert e_ptr[r] of a stack of quantized weights ([E, N, K] as codes [E, N, K / per
    byte] and per-group scale / bias [E, N, K / GROUP]): row r reads input row r // X_DIV (a token's k expert slots
    share its input; X_DIV = 1 when each slot has its own). The FMA formulation of _qgemv_fma_kernel with one row and
    the expert's base offset: the program grid is (N blocks, rows), so a decode step's k experts per token fill the
    GPU, and only the selected experts' weights are read.
    """

    pid_n = tl.program_id(0)
    r = tl.program_id(1)
    e = tl.load(e_ptr + r).to(tl.int64)
    xrow = x_ptr + (r // X_DIV) * stride_x
    qb = q_ptr + e * stride_qe
    sb = s_ptr + e * stride_se
    bb = b_ptr + e * stride_se

    rn = pid_n * BLOCK_N + tl.arange(0, BLOCK_N)
    n_mask = rn < N
    n_groups = K // GROUP
    G: tl.constexpr = BLOCK_K // GROUP
    rg = tl.arange(0, G)
    if BITS == 4:
        KB: tl.constexpr = BLOCK_K // 2
        GB: tl.constexpr = GROUP // 2
        rb = tl.arange(0, KB)
        acc2 = tl.zeros((BLOCK_N, KB), dtype=tl.float32)
        for k0 in range(0, K, BLOCK_K):
            kb = k0 // 2 + rb
            ke = k0 + 2 * rb
            gcol = k0 // GROUP + rg
            q = tl.load(qb + rn[:, None] * (K // 2) + kb[None, :], mask=n_mask[:, None], other=0)
            s = tl.load(sb + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            b = tl.load(bb + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            s = s.to(tl.float32)[:, :, None]
            b = b.to(tl.float32)[:, :, None]
            lo = tl.reshape(tl.reshape((q & 0xF).to(tl.float32), (BLOCK_N, G, GB)) * s + b, (BLOCK_N, KB))
            hi = tl.reshape(tl.reshape((q >> 4).to(tl.float32), (BLOCK_N, G, GB)) * s + b, (BLOCK_N, KB))
            xe = tl.load(xrow + ke).to(tl.float32)
            xo = tl.load(xrow + ke + 1).to(tl.float32)
            acc2 += lo * xe[None, :] + hi * xo[None, :]
        acc = tl.sum(acc2, 1)
    else:
        rk0 = tl.arange(0, BLOCK_K)
        acc1 = tl.zeros((BLOCK_N, BLOCK_K), dtype=tl.float32)
        for k0 in range(0, K, BLOCK_K):
            rk = k0 + rk0
            gcol = k0 // GROUP + rg
            q = tl.load(qb + rn[:, None] * K + rk[None, :], mask=n_mask[:, None], other=0)
            s = tl.load(sb + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            b = tl.load(bb + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
            s = s.to(tl.float32)[:, :, None]
            b = b.to(tl.float32)[:, :, None]
            w = tl.reshape(tl.reshape(q.to(tl.float32), (BLOCK_N, G, GROUP)) * s + b, (BLOCK_N, BLOCK_K))
            xt = tl.load(xrow + rk).to(tl.float32)
            acc1 += w * xt[None, :]
        acc = tl.sum(acc1, 1)
    tl.store(y_ptr + r * stride_y + rn, acc.to(y_ptr.dtype.element_ty), mask=n_mask)


def qgemv_experts(
        x: torch.Tensor,
        eids: torch.Tensor,
        q: torch.Tensor,
        scale: torch.Tensor,
        bias: torch.Tensor,
        bits: int,
        group: int,
        shape: tuple[int, int],
        x_div: int = 1,
        block_n: int = 32,
) -> torch.Tensor:
    """
    y [R, N]: row r = x[r // x_div] @ w[eids[r]].T, w a stack of quantized weights (codes q [E, N, K / per byte],
    scale / bias [E, N, K / group]). K must be a multiple of the block (128, or 64).
    """

    ensure_kernels()
    n, k = shape
    bk = 128 if k % 128 == 0 else 64
    if k % bk or bk % group:
        raise ValueError(f'expert GEMV needs K ({k}) a multiple of {bk} and of the group ({group})')
    x2 = x if x.stride(-1) == 1 else x.contiguous()
    r = eids.shape[0]
    y = torch.empty((r, n), dtype=x.dtype, device=x.device)
    _experts_jit[(triton.cdiv(n, block_n), r)](
        x2,
        eids,
        q,
        scale,
        bias,
        y,
        n,
        k,
        x2.stride(0),
        y.stride(0),
        q.stride(0),
        scale.stride(0),
        BITS=bits,
        GROUP=group,
        X_DIV=x_div,
        BLOCK_N=block_n,
        BLOCK_K=bk,
        num_warps=4,
    )
    return y


def _fp8_block_gemv_experts_kernel(
        x_ptr,
        e_ptr,
        c_ptr,
        s_ptr,
        y_ptr,
        N,
        K,
        stride_x,
        stride_y,
        stride_ce,
        stride_se,
        n_kb,
        SCALE_BN: tl.constexpr,
        SCALE_BK: tl.constexpr,
        X_DIV: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
        MASK_K: tl.constexpr,
        SCALAR_BN: tl.constexpr,
):
    """
    Per-row GEMV over native 2-D block-scaled FP8 E4M3 experts (`codes` float8_e4m3fn [E, N, K], `scale_inv` float32
    [E, ceil(N / SCALE_BN), ceil(K / SCALE_BK)]). When `BLOCK_N` divides `SCALE_BN` and `BLOCK_K` divides `SCALE_BK`
    (the standard 128x128 case), every element of a `[BLOCK_N, BLOCK_K]` tile shares a single scalar scale, which is
    folded into the 1-D input vector `xt * sc` before the hardware FP8-to-FP32 FMA tile accumulation.
    """

    pid_n = tl.program_id(0)
    r = tl.program_id(1)
    e = tl.load(e_ptr + r).to(tl.int64)
    xrow = x_ptr + (r // X_DIV) * stride_x
    cb = c_ptr + e * stride_ce
    sb = s_ptr + e * stride_se

    rn = pid_n * BLOCK_N + tl.arange(0, BLOCK_N)
    n_mask = rn < N
    rk0 = tl.arange(0, BLOCK_K)
    acc1 = tl.zeros((BLOCK_N, BLOCK_K), dtype=tl.float32)

    if SCALAR_BN:
        sn = (pid_n * BLOCK_N) // SCALE_BN
        for k0 in range(0, K, BLOCK_K):
            rk = k0 + rk0
            sc = tl.load(sb + sn * n_kb + (k0 // SCALE_BK))
            if MASK_K:
                km = rk < K
                c = tl.load(cb + rn[:, None] * K + rk[None, :], mask=n_mask[:, None] & km[None, :], other=0.0)
                xt = tl.load(xrow + rk, mask=km, other=0.0).to(tl.float32) * sc
            else:
                c = tl.load(cb + rn[:, None] * K + rk[None, :], mask=n_mask[:, None], other=0.0)
                xt = tl.load(xrow + rk).to(tl.float32) * sc
            acc1 += c.to(tl.float32) * xt[None, :]
    else:
        sn_v = rn // SCALE_BN
        for k0 in range(0, K, BLOCK_K):
            rk = k0 + rk0
            sc_v = tl.load(sb + sn_v * n_kb + (k0 // SCALE_BK), mask=n_mask, other=0.0)
            if MASK_K:
                km = rk < K
                c = tl.load(cb + rn[:, None] * K + rk[None, :], mask=n_mask[:, None] & km[None, :], other=0.0)
                xt = tl.load(xrow + rk, mask=km, other=0.0).to(tl.float32)
            else:
                c = tl.load(cb + rn[:, None] * K + rk[None, :], mask=n_mask[:, None], other=0.0)
                xt = tl.load(xrow + rk).to(tl.float32)
            acc1 += (c.to(tl.float32) * sc_v[:, None]) * xt[None, :]

    acc = tl.sum(acc1, 1)
    tl.store(y_ptr + r * stride_y + rn, acc.to(y_ptr.dtype.element_ty), mask=n_mask)


def _fp8_block_tile_k(scale_bk: int) -> int:
    for c in (128, 64, 32, 16):
        if scale_bk % c == 0:
            return c
    raise ValueError(f'block-FP8 scale_bk ({scale_bk}) must be a multiple of 16')


def fp8_block_gemv_experts(
        x: torch.Tensor,
        eids: torch.Tensor,
        codes: torch.Tensor,
        scale_inv: torch.Tensor,
        scale_bn: int,
        scale_bk: int,
        shape: tuple[int, int],
        x_div: int = 1,
        block_n: int | None = None,
) -> torch.Tensor:
    """
    y [R, N]: row r = x[r // x_div] @ w[eids[r]].T, w a stack of 2-D block-scaled FP8 E4M3 experts (`codes`
    float8_e4m3fn [E, N, K], `scale_inv` float32 [E, ceil(N / scale_bn), ceil(K / scale_bk)]).
    """

    ensure_kernels()
    n, k = shape
    bk = _fp8_block_tile_k(scale_bk)
    x2 = x if x.stride(-1) == 1 else x.contiguous()
    r = eids.shape[0]
    if block_n is None:
        bn = 16 if r <= 8 else 32
        if scale_bn < bn and (scale_bn & (scale_bn - 1)) == 0 and scale_bn >= 16:
            bn = scale_bn
    else:
        bn = block_n
    y = torch.empty((r, n), dtype=x.dtype, device=x.device)
    _fp8_experts_jit[(triton.cdiv(n, bn), r)](
        x2,
        eids,
        codes,
        scale_inv,
        y,
        n,
        k,
        x2.stride(0),
        y.stride(0),
        codes.stride(0),
        scale_inv.stride(0),
        scale_inv.shape[2],
        SCALE_BN=scale_bn,
        SCALE_BK=scale_bk,
        X_DIV=x_div,
        BLOCK_N=bn,
        BLOCK_K=bk,
        MASK_K=(k % bk) != 0,
        SCALAR_BN=(scale_bn % bn) == 0,
        num_warps=4,
    )
    return y


def _fp8_block_dequant_kernel(
        c_ptr,
        s_ptr,
        w_ptr,
        N,
        K,
        stride_ce,
        stride_se,
        stride_we,
        n_kb,
        SCALE_BN: tl.constexpr,
        SCALE_BK: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
        SCALAR_BN: tl.constexpr,
):
    """
    Dequantize one (`stack = 1`) or a stack of 2-D block-scaled FP8 E4M3 matrices into dense `[E, N, K]` in one
    launch. Grid is `(cdiv(N, BLOCK_N), cdiv(K, BLOCK_K), E)`.
    """

    pid_n = tl.program_id(0)
    pid_k = tl.program_id(1)
    e = tl.program_id(2)
    rn = pid_n * BLOCK_N + tl.arange(0, BLOCK_N)
    rk = pid_k * BLOCK_K + tl.arange(0, BLOCK_K)
    nm = rn < N
    km = rk < K
    c = tl.load(
        c_ptr + e * stride_ce + rn[:, None].to(tl.int64) * K + rk[None, :],
        mask=nm[:, None] & km[None, :],
        other=0.0,
    )
    sb = s_ptr + e * stride_se
    sk = (pid_k * BLOCK_K) // SCALE_BK
    if SCALAR_BN:
        sc = tl.load(sb + ((pid_n * BLOCK_N) // SCALE_BN) * n_kb + sk)
        w = c.to(tl.float32) * sc
    else:
        sc_v = tl.load(sb + (rn // SCALE_BN) * n_kb + sk, mask=nm, other=0.0)
        w = c.to(tl.float32) * sc_v[:, None]
    tl.store(
        w_ptr + e * stride_we + rn[:, None].to(tl.int64) * K + rk[None, :],
        w.to(w_ptr.dtype.element_ty),
        mask=nm[:, None] & km[None, :],
    )


def fp8_block_dequantize(
        codes: torch.Tensor,
        scale_inv: torch.Tensor,
        scale_bn: int,
        scale_bk: int,
        shape: tuple[int, int],
        dtype: torch.dtype,
        block_n: int = 32,
) -> torch.Tensor:
    """
    Dense weight(s) of 2-D block-scaled FP8 E4M3 codes + scale_inv, in `dtype`: `[N, K]` for a 2-D input or
    `[E, N, K]` for a 3-D stack, in one launch.
    """

    ensure_kernels()
    n, k = shape
    bk = _fp8_block_tile_k(scale_bk)
    is_3d = codes.dim() == 3
    stack = codes.shape[0] if is_3d else 1
    w = torch.empty((stack, n, k), dtype=dtype, device=codes.device)
    _fp8_dequant_jit[(triton.cdiv(n, block_n), triton.cdiv(k, bk), stack)](
        codes,
        scale_inv,
        w,
        n,
        k,
        codes.stride(0) if is_3d else 0,
        scale_inv.stride(0) if is_3d else 0,
        w.stride(0),
        scale_inv.shape[-1],
        SCALE_BN=scale_bn,
        SCALE_BK=scale_bk,
        BLOCK_N=block_n,
        BLOCK_K=bk,
        SCALAR_BN=(scale_bn % block_n) == 0,
        num_warps=4,
    )
    return w if is_3d else w[0]


def _mgemv_linear_kernel(
        x_ptr,
        c_ptr,
        s_ptr,
        o_ptr,
        cv_ptr,
        sv_ptr,
        y_ptr,
        N,
        K,
        NIBBLES: tl.constexpr,
        HAS_OUTER: tl.constexpr,
        FP8_SCALE: tl.constexpr,
        BLOCK: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
        SPLIT_K: tl.constexpr,
):
    """
    Single-row (M == 1) GEMV y [N] = x [K] @ dequant(w).T for a 2-D microscaled matrix (NVFP4 or MXFP8), with split-K
    parallelism across SMs. Loads x contiguously, decodes NVFP4 E2M1 nibbles in registers via compact IEEE-754 bit
    construction, reduces each `BLOCK`-element scale group before applying the FP8 E4M3 scale to keep register
    pressure low, and marks streaming weight loads `evict_first` so x stays hot in cache.
    """

    pid_n = tl.program_id(0)
    pid_s = tl.program_id(1)
    rn = pid_n * BLOCK_N + tl.arange(0, BLOCK_N)
    n_mask = rn < N
    n_blocks = K // BLOCK
    k_per = tl.cdiv(K // BLOCK_K, SPLIT_K) * BLOCK_K
    k_lo = pid_s * k_per
    k_hi = tl.minimum(k_lo + k_per, K)
    G: tl.constexpr = BLOCK_K // BLOCK
    rg = tl.arange(0, G)
    rk0 = tl.arange(0, BLOCK_K)
    acc = tl.zeros((BLOCK_N,), dtype=tl.float32)

    if NIBBLES:
        KB: tl.constexpr = BLOCK_K // 2
        GB: tl.constexpr = BLOCK // 2
        rb = tl.arange(0, KB)
        for k0 in range(k_lo, k_hi, BLOCK_K):
            kb = k0 // 2 + rb
            gcol = k0 // BLOCK + rg
            c = tl.load(
                c_ptr + rn[:, None].to(tl.int64) * (K // 2) + kb[None, :],
                mask=n_mask[:, None],
                other=0,
                eviction_policy='evict_first',
            )
            if FP8_SCALE:
                sc = tl.load(
                    s_ptr + rn[:, None].to(tl.int64) * n_blocks + gcol[None, :],
                    mask=n_mask[:, None],
                    other=0.0,
                    eviction_policy='evict_first',
                )
                sv = sc.to(tl.float32)
            else:
                sc = tl.load(
                    s_ptr + rn[:, None].to(tl.int64) * n_blocks + gcol[None, :],
                    mask=n_mask[:, None],
                    other=0,
                    eviction_policy='evict_first',
                )
                sv = tl.load(sv_ptr + sc.to(tl.int32))
            xv = tl.load(x_ptr + k0 + rk0).to(tl.float32)
            xe, xo = tl.split(tl.reshape(xv, (KB, 2)))
            u0 = (c & 0xF).to(tl.uint32)
            m0 = u0 & 7
            b0 = tl.where(m0 < 2, m0 * 0x3F000000, (m0 << 22) + 0x3F000000) | ((u0 & 8) << 28)
            w0 = b0.to(tl.float32, bitcast=True)
            u1 = (c >> 4).to(tl.uint32)
            m1 = u1 & 7
            b1 = tl.where(m1 < 2, m1 * 0x3F000000, (m1 << 22) + 0x3F000000) | ((u1 & 8) << 28)
            w1 = b1.to(tl.float32, bitcast=True)
            dot = w0 * xe[None, :] + w1 * xo[None, :]
            grp = tl.sum(tl.reshape(dot, (BLOCK_N, G, GB)), axis=2)
            acc += tl.sum(grp * sv, axis=1)
        if HAS_OUTER:
            acc = acc * tl.load(o_ptr)
    else:
        for k0 in range(k_lo, k_hi, BLOCK_K):
            rk = k0 + rk0
            gcol = k0 // BLOCK + rg
            c = tl.load(
                c_ptr + rn[:, None].to(tl.int64) * K + rk[None, :],
                mask=n_mask[:, None],
                other=0,
                eviction_policy='evict_first',
            )
            sc = tl.load(
                s_ptr + rn[:, None].to(tl.int64) * n_blocks + gcol[None, :],
                mask=n_mask[:, None],
                other=0,
                eviction_policy='evict_first',
            )
            sv = tl.load(sv_ptr + sc.to(tl.int32))
            xt = tl.load(x_ptr + rk).to(tl.float32)
            w = tl.load(cv_ptr + c.to(tl.int32)) * xt[None, :]
            grp = tl.sum(tl.reshape(w, (BLOCK_N, G, BLOCK)), axis=2)
            acc += tl.sum(grp * sv, axis=1)
    tl.store(y_ptr + pid_s * N + rn, acc.to(y_ptr.dtype.element_ty), mask=n_mask)


def _mlinear_kernel(
        x_ptr,
        c_ptr,
        s_ptr,
        o_ptr,
        cv_ptr,
        sv_ptr,
        y_ptr,
        M,
        N,
        K,
        stride_xm,
        stride_ym,
        NIBBLES: tl.constexpr,
        HAS_OUTER: tl.constexpr,
        FP8_SCALE: tl.constexpr,
        BLOCK: tl.constexpr,
        BLOCK_M: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
        SPLIT_K: tl.constexpr,
        IEEE: tl.constexpr,
):
    """
    Multi-row (M = 1..16+) tensor-core linear y [M, N] = x [M, K] @ dequant(w).T for a 2-D microscaled matrix (NVFP4 or
    MXFP8), with split-K parallelism. For NVFP4, loads x contiguously, splits even/odd planes, decodes E2M1 nibbles in
    registers, and issues two `tl.dot` calls per K tile, applying the per-matrix outer scale once at the end.
    """

    pid_n = tl.program_id(0)
    pid_m = tl.program_id(1)
    pid_s = tl.program_id(2)
    rm = pid_m * BLOCK_M + tl.arange(0, BLOCK_M)
    rn = pid_n * BLOCK_N + tl.arange(0, BLOCK_N)
    m_mask = rm < M
    n_mask = rn < N
    n_blocks = K // BLOCK
    k_per = tl.cdiv(K // BLOCK_K, SPLIT_K) * BLOCK_K
    k_lo = pid_s * k_per
    k_hi = tl.minimum(k_lo + k_per, K)
    G: tl.constexpr = BLOCK_K // BLOCK
    rg = tl.arange(0, G)
    rk0 = tl.arange(0, BLOCK_K)
    acc = tl.zeros((BLOCK_M, BLOCK_N), dtype=tl.float32)

    if NIBBLES:
        KB: tl.constexpr = BLOCK_K // 2
        GB: tl.constexpr = BLOCK // 2
        rb = tl.arange(0, KB)
        for k0 in range(k_lo, k_hi, BLOCK_K):
            kb = k0 // 2 + rb
            gcol = k0 // BLOCK + rg
            c = tl.load(
                c_ptr + rn[:, None].to(tl.int64) * (K // 2) + kb[None, :],
                mask=n_mask[:, None],
                other=0,
                eviction_policy='evict_first',
            )
            if FP8_SCALE:
                sc = tl.load(
                    s_ptr + rn[:, None].to(tl.int64) * n_blocks + gcol[None, :],
                    mask=n_mask[:, None],
                    other=0.0,
                    eviction_policy='evict_first',
                )
                sv = sc.to(tl.float32)[:, :, None]
            else:
                sc = tl.load(
                    s_ptr + rn[:, None].to(tl.int64) * n_blocks + gcol[None, :],
                    mask=n_mask[:, None],
                    other=0,
                    eviction_policy='evict_first',
                )
                sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
            xv = tl.load(x_ptr + rm[:, None] * stride_xm + (k0 + rk0)[None, :], mask=m_mask[:, None], other=0.0)
            xe, xo = tl.split(tl.reshape(xv, (BLOCK_M, KB, 2)))
            u0 = (c & 0xF).to(tl.uint32)
            m0 = u0 & 7
            b0 = tl.where(m0 < 2, m0 * 0x3F000000, (m0 << 22) + 0x3F000000) | ((u0 & 8) << 28)
            f0 = b0.to(tl.float32, bitcast=True)
            w0 = tl.reshape(tl.reshape(f0, (BLOCK_N, G, GB)) * sv, (BLOCK_N, KB)).to(xe.dtype)
            u1 = (c >> 4).to(tl.uint32)
            m1 = u1 & 7
            b1 = tl.where(m1 < 2, m1 * 0x3F000000, (m1 << 22) + 0x3F000000) | ((u1 & 8) << 28)
            f1 = b1.to(tl.float32, bitcast=True)
            w1 = tl.reshape(tl.reshape(f1, (BLOCK_N, G, GB)) * sv, (BLOCK_N, KB)).to(xo.dtype)
            if IEEE:
                acc += tl.dot(xe, tl.trans(w0), input_precision='ieee')
                acc += tl.dot(xo, tl.trans(w1), input_precision='ieee')
            else:
                acc += tl.dot(xe, tl.trans(w0))
                acc += tl.dot(xo, tl.trans(w1))
        if HAS_OUTER:
            acc = acc * tl.load(o_ptr)
    else:
        for k0 in range(k_lo, k_hi, BLOCK_K):
            rk = k0 + rk0
            gcol = k0 // BLOCK + rg
            c = tl.load(
                c_ptr + rn[:, None].to(tl.int64) * K + rk[None, :],
                mask=n_mask[:, None],
                other=0,
                eviction_policy='evict_first',
            )
            sc = tl.load(
                s_ptr + rn[:, None].to(tl.int64) * n_blocks + gcol[None, :],
                mask=n_mask[:, None],
                other=0,
                eviction_policy='evict_first',
            )
            sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
            xt = tl.load(x_ptr + rm[:, None] * stride_xm + rk[None, :], mask=m_mask[:, None], other=0.0)
            w_raw = tl.load(cv_ptr + c.to(tl.int32))
            w = tl.reshape(tl.reshape(w_raw, (BLOCK_N, G, BLOCK)) * sv, (BLOCK_N, BLOCK_K)).to(xt.dtype)
            if IEEE:
                acc += tl.dot(xt, tl.trans(w), input_precision='ieee')
            else:
                acc += tl.dot(xt, tl.trans(w))

    y = acc.to(y_ptr.dtype.element_ty)
    y_base = y_ptr + pid_s * M * stride_ym
    tl.store(y_base + rm[:, None] * stride_ym + rn[None, :], y, mask=m_mask[:, None] & n_mask[None, :])


def mlinear(
        x: torch.Tensor,
        codes: torch.Tensor,
        scales: torch.Tensor,
        outer: torch.Tensor | None,
        code_values: torch.Tensor,
        scale_values: torch.Tensor,
        block: int,
        shape: tuple[int, int],
        *,
        scales_fp8: torch.Tensor | None = None,
) -> torch.Tensor:
    """
    y [..., N] = x [..., K] @ dequant(w).T for a 2-D microscaled matrix (NVFP4 or MXFP8), keeping packed weights in
    HBM and dequantizing in registers. Deterministic launch parameters from (N, K, block) require no shared lookup
    table on traced steps.
    """

    ensure_kernels()
    n, k = shape
    x2 = x.reshape(-1, k)
    if x2.stride(1) != 1:
        x2 = x2.contiguous()
    m = x2.shape[0]
    nibbles = codes.shape[-1] == k // 2
    has_outer = outer is not None
    fp8_scale = has_outer and scales_fp8 is not None and x2.is_cuda and not os.environ.get('TRITON_INTERPRET')
    s_arg = scales_fp8 if fp8_scale else scales
    o_arg = outer if outer is not None else scale_values

    if m == 1:
        if nibbles and k % 512 == 0:
            bk = 512
        elif nibbles and k % 256 == 0:
            bk = 256
        else:
            bk = _microscaled_block_k(k, block)
        bn = 8 if nibbles else 16
        if nibbles and n <= 8192 and k <= 4096:
            bn = 4
        split = 8 if (k >= 16384 and n <= 16384 and k // bk >= 8) else 1
        y = torch.empty((split, n), dtype=torch.float32 if split > 1 else x.dtype, device=x.device)
        _mgemv_jit[(triton.cdiv(n, bn), split)](
            x2,
            codes,
            s_arg,
            o_arg,
            code_values,
            scale_values,
            y,
            n,
            k,
            NIBBLES=nibbles,
            HAS_OUTER=has_outer,
            FP8_SCALE=fp8_scale,
            BLOCK=block,
            BLOCK_N=bn,
            BLOCK_K=bk,
            SPLIT_K=split,
            num_warps=4,
            num_stages=2,
        )
        out = y.sum(0).to(x.dtype) if split > 1 else y[0]
        return out.reshape(*x.shape[:-1], n)

    if nibbles and n <= 16384 and k <= 8192 and k % 256 == 0:
        bk = 256
    else:
        bk = _microscaled_block_k(k, block)
    bn = 64 if n > 65536 else 32
    split = 4 if (n <= 65536 and n * k >= 100_000_000 and k // bk >= 4) else 1
    y = torch.empty((split, m, n), dtype=torch.float32 if split > 1 else x.dtype, device=x.device)
    _mlinear_jit[(triton.cdiv(n, bn), triton.cdiv(m, 16), split)](
        x2,
        codes,
        s_arg,
        o_arg,
        code_values,
        scale_values,
        y,
        m,
        n,
        k,
        x2.stride(0),
        y.stride(1),
        NIBBLES=nibbles,
        HAS_OUTER=has_outer,
        FP8_SCALE=fp8_scale,
        BLOCK=block,
        BLOCK_M=16,
        BLOCK_N=bn,
        BLOCK_K=bk,
        SPLIT_K=split,
        IEEE=(x.dtype == torch.float32),
        num_warps=4,
        num_stages=2 if x.dtype == torch.float32 else 3,
    )
    out = y.sum(0).to(x.dtype) if split > 1 else y[0]
    return out.reshape(*x.shape[:-1], n)


def _mgemv_experts_kernel(
        x_ptr,
        e_ptr,
        c_ptr,
        s_ptr,
        o_ptr,
        cv_ptr,
        sv_ptr,
        y_ptr,
        N,
        K,
        stride_x,
        stride_y,
        stride_ce,
        stride_se,
        NIBBLES: tl.constexpr,
        HAS_OUTER: tl.constexpr,
        BLOCK: tl.constexpr,
        X_DIV: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
):
    """
    `_qgemv_experts_kernel` for experts stored in a microscaled float format (ops/microscaled.py), read as the
    checkpoint holds them: codes [E, N, K / 2] (NIBBLES: two 4-bit codes a byte, the low one the even column) or
    [E, N, K] bytes, a scale byte per BLOCK inputs of a row [E, N, K / BLOCK], and with NIBBLES one float32 factor per
    expert. A code's and a scale byte's value come from the tables cv / sv (16 or 256 entries, 256), so the kernel
    does not know the encodings; a weight is code value * scale value (* the expert's factor, applied to the row's
    sum). Row r is input row r // X_DIV against expert e_ptr[r]; the grid is (N blocks, rows).

    The products are accumulated as a tile, column by column of the tile, and summed along it once at the end: a sum
    along a tile's axis is work across a program's threads, and one for every tile of the input axis was a tenth to a
    quarter of the kernel's time. (The kernel is bound by its instructions a weight, not by the bytes it reads: a
    step's rows share experts -- eight tokens of Inkling 2 Mini select 30 between them, not 64 -- and reading each
    expert once for all its rows changed nothing; nor did a tensor-core product per expert, 3.5 times slower for
    what it takes to lay the decoded tiles out, or a table of every byte's contribution, 8 times slower for its
    gathers.)
    """

    pid_n = tl.program_id(0)
    r = tl.program_id(1)
    e = tl.load(e_ptr + r).to(tl.int64)
    xrow = x_ptr + (r // X_DIV) * stride_x
    cb = c_ptr + e * stride_ce
    sb = s_ptr + e * stride_se

    rn = pid_n * BLOCK_N + tl.arange(0, BLOCK_N)
    n_mask = rn < N
    n_blocks = K // BLOCK
    G: tl.constexpr = BLOCK_K // BLOCK
    rg = tl.arange(0, G)
    if NIBBLES:
        KB: tl.constexpr = BLOCK_K // 2
        GB: tl.constexpr = BLOCK // 2
        rb = tl.arange(0, KB)
        acc2 = tl.zeros((BLOCK_N, KB), dtype=tl.float32)
        for k0 in range(0, K, BLOCK_K):
            kb = k0 // 2 + rb
            ke = k0 + 2 * rb
            gcol = k0 // BLOCK + rg
            c = tl.load(cb + rn[:, None] * (K // 2) + kb[None, :], mask=n_mask[:, None], other=0)
            sc = tl.load(sb + rn[:, None] * n_blocks + gcol[None, :], mask=n_mask[:, None], other=0)
            sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
            xe = tl.load(xrow + ke).to(tl.float32)
            xo = tl.load(xrow + ke + 1).to(tl.float32)
            lo = tl.load(cv_ptr + (c & 0xF).to(tl.int32)) * xe[None, :]
            hi = tl.load(cv_ptr + (c >> 4).to(tl.int32)) * xo[None, :]
            acc2 += tl.reshape(tl.reshape(lo + hi, (BLOCK_N, G, GB)) * sv, (BLOCK_N, KB))
        acc = tl.sum(acc2, 1)
        if HAS_OUTER:
            acc = acc * tl.load(o_ptr + e)
    else:
        rk0 = tl.arange(0, BLOCK_K)
        acc1 = tl.zeros((BLOCK_N, BLOCK_K), dtype=tl.float32)
        for k0 in range(0, K, BLOCK_K):
            rk = k0 + rk0
            gcol = k0 // BLOCK + rg
            c = tl.load(cb + rn[:, None] * K + rk[None, :], mask=n_mask[:, None], other=0)
            sc = tl.load(sb + rn[:, None] * n_blocks + gcol[None, :], mask=n_mask[:, None], other=0)
            sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
            xt = tl.load(xrow + rk).to(tl.float32)
            w = tl.load(cv_ptr + c.to(tl.int32)) * xt[None, :]
            acc1 += tl.reshape(tl.reshape(w, (BLOCK_N, G, BLOCK)) * sv, (BLOCK_N, BLOCK_K))
        acc = tl.sum(acc1, 1)
    tl.store(y_ptr + r * stride_y + rn, acc.to(y_ptr.dtype.element_ty), mask=n_mask)


def _microscaled_block_k(k: int, block: int) -> int:
    bk = next((c for c in (128, 64, 32) if k % c == 0 and c % block == 0), 0)
    if not bk:
        raise ValueError(f'microscaled experts need K ({k}) a multiple of 32 and of the scale block ({block})')
    return bk


def mgemv_experts(
        x: torch.Tensor,
        eids: torch.Tensor,
        codes: torch.Tensor,
        scales: torch.Tensor,
        outer: torch.Tensor | None,
        code_values: torch.Tensor,
        scale_values: torch.Tensor,
        block: int,
        shape: tuple[int, int],
        x_div: int = 1,
        block_n: int | None = None,
) -> torch.Tensor:
    """
    y [R, N]: row r = x[r // x_div] @ w[eids[r]].T, w a stack of experts in a microscaled format as stored (codes
    [E, N, K / 2] with `outer` [E], or [E, N, K] without; scales [E, N, K / block]; the value tables flat float32).
    `block_n`: the output rows a program, by default 16 for a token's few rows and 32 for more (measured on
    Inkling 2 Mini's NVFP4 experts, cold in a captured step: a visit's two products 34 us at 16 and 39 at 32 for
    one token's 8 rows, 243 and 213 for eight tokens' 64).
    """

    ensure_kernels()
    n, k = shape
    bk = _microscaled_block_k(k, block)
    x2 = x if x.stride(-1) == 1 else x.contiguous()
    r = eids.shape[0]
    if block_n is None:
        block_n = 16 if r <= 8 else 32
    y = torch.empty((r, n), dtype=x.dtype, device=x.device)
    _mexperts_jit[(triton.cdiv(n, block_n), r)](
        x2,
        eids,
        codes,
        scales,
        outer if outer is not None else scale_values,  # (unread without NIBBLES)
        code_values,
        scale_values,
        y,
        n,
        k,
        x2.stride(0),
        y.stride(0),
        codes.stride(0),
        scales.stride(0),
        NIBBLES=codes.shape[-1] == k // 2,
        HAS_OUTER=outer is not None,
        BLOCK=block,
        X_DIV=x_div,
        BLOCK_N=block_n,
        BLOCK_K=bk,
        num_warps=4,
    )
    return y


def _mgemv_experts_tiered_kernel(
        x_ptr,
        e_ptr,
        e2s_ptr,
        sc_ptr,
        ss_ptr,
        o_ptr,
        hptrs_ptr,
        hits_ptr,
        cv_ptr,
        sv_ptr,
        y_ptr,
        N,
        K,
        stride_x,
        stride_y,
        stride_ce,
        stride_se,
        NIBBLES: tl.constexpr,
        HAS_OUTER: tl.constexpr,
        BLOCK: tl.constexpr,
        X_DIV: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
        MASK_K: tl.constexpr,
        RECORD_HITS: tl.constexpr,
):
    """
    Tiered VRAM + zero-copy mapped host RAM microscaled expert GEMV. For each row `r`, looks up expert `e = e_ptr[r]`
    in the GPU residency table `e2s_ptr[e]`:
      - `slot >= 0` (hot): reads packed codes/scales from GPU cache slot `sc_ptr[slot]` / `ss_ptr[slot]` at full HBM
        bandwidth;
      - `slot < 0` (cold): reads packed codes/scales directly over PCIe from the UVA-mapped host device pointers stored
        in `hptrs_ptr[0..1]` (`cudaHostRegisterPortable | cudaHostRegisterMapped`) with `eviction_policy='evict_first'`
        so cold traffic never evicts hot weights from L2.

    Because routing lookup, hot/cold dispatch, and optional hit counting (`tl.atomic_add(hits_ptr + e, 1)`) happen
    entirely on the GPU with zero host synchronization, a full 48-layer decode or verify step captures into a single
    CUDA graph per device and traces whole under `torch.compile(dynamic=False)`.
    """

    pid_n = tl.program_id(0)
    r = tl.program_id(1)
    e = tl.load(e_ptr + r).to(tl.int64)
    slot = tl.load(e2s_ptr + e).to(tl.int64)
    if RECORD_HITS:
        if pid_n == 0:
            tl.atomic_add(hits_ptr + e, 1)

    xrow = x_ptr + (r // X_DIV) * stride_x
    rn = pid_n * BLOCK_N + tl.arange(0, BLOCK_N)
    n_mask = rn < N
    n_blocks = K // BLOCK
    G: tl.constexpr = BLOCK_K // BLOCK
    KB: tl.constexpr = BLOCK_K // 2
    GB: tl.constexpr = BLOCK // 2
    rg = tl.arange(0, G)

    if slot >= 0:
        cb = sc_ptr + slot * stride_ce
        sb = ss_ptr + slot * stride_se
        if NIBBLES:
            rb = tl.arange(0, KB)
            acc2 = tl.zeros((BLOCK_N, KB), dtype=tl.float32)
            for k0 in range(0, K, BLOCK_K):
                kb = k0 // 2 + rb
                ke = k0 + 2 * rb
                gcol = k0 // BLOCK + rg
                if MASK_K:
                    kb_mask = kb < (K // 2)
                    g_mask = gcol < n_blocks
                    c = tl.load(
                        cb + rn[:, None] * (K // 2) + kb[None, :],
                        mask=n_mask[:, None] & kb_mask[None, :],
                        other=0,
                    )
                    sc = tl.load(
                        sb + rn[:, None] * n_blocks + gcol[None, :],
                        mask=n_mask[:, None] & g_mask[None, :],
                        other=0,
                    )
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    xe = tl.load(xrow + ke, mask=ke < K, other=0.0).to(tl.float32)
                    xo = tl.load(xrow + ke + 1, mask=(ke + 1) < K, other=0.0).to(tl.float32)
                else:
                    c = tl.load(cb + rn[:, None] * (K // 2) + kb[None, :], mask=n_mask[:, None], other=0)
                    sc = tl.load(sb + rn[:, None] * n_blocks + gcol[None, :], mask=n_mask[:, None], other=0)
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    xe = tl.load(xrow + ke).to(tl.float32)
                    xo = tl.load(xrow + ke + 1).to(tl.float32)
                lo = tl.load(cv_ptr + (c & 0xF).to(tl.int32)) * xe[None, :]
                hi = tl.load(cv_ptr + (c >> 4).to(tl.int32)) * xo[None, :]
                acc2 += tl.reshape(tl.reshape(lo + hi, (BLOCK_N, G, GB)) * sv, (BLOCK_N, KB))
            acc = tl.sum(acc2, 1)
            if HAS_OUTER:
                acc = acc * tl.load(o_ptr + e)
        else:
            rk0 = tl.arange(0, BLOCK_K)
            acc1 = tl.zeros((BLOCK_N, BLOCK_K), dtype=tl.float32)
            for k0 in range(0, K, BLOCK_K):
                rk = k0 + rk0
                gcol = k0 // BLOCK + rg
                if MASK_K:
                    k_mask = rk < K
                    g_mask = gcol < n_blocks
                    c = tl.load(
                        cb + rn[:, None] * K + rk[None, :],
                        mask=n_mask[:, None] & k_mask[None, :],
                        other=0,
                    )
                    sc = tl.load(
                        sb + rn[:, None] * n_blocks + gcol[None, :],
                        mask=n_mask[:, None] & g_mask[None, :],
                        other=0,
                    )
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    xt = tl.load(xrow + rk, mask=k_mask, other=0.0).to(tl.float32)
                else:
                    c = tl.load(cb + rn[:, None] * K + rk[None, :], mask=n_mask[:, None], other=0)
                    sc = tl.load(sb + rn[:, None] * n_blocks + gcol[None, :], mask=n_mask[:, None], other=0)
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    xt = tl.load(xrow + rk).to(tl.float32)
                w = tl.load(cv_ptr + c.to(tl.int32)) * xt[None, :]
                acc1 += tl.reshape(tl.reshape(w, (BLOCK_N, G, BLOCK)) * sv, (BLOCK_N, BLOCK_K))
            acc = tl.sum(acc1, 1)
    else:
        hc_ptr = tl.load(hptrs_ptr + 0).to(tl.pointer_type(tl.uint8))
        hs_ptr = tl.load(hptrs_ptr + 1).to(tl.pointer_type(tl.uint8))
        cb = hc_ptr + e * stride_ce
        sb = hs_ptr + e * stride_se
        if NIBBLES:
            rb = tl.arange(0, KB)
            acc2 = tl.zeros((BLOCK_N, KB), dtype=tl.float32)
            for k0 in range(0, K, BLOCK_K):
                kb = k0 // 2 + rb
                ke = k0 + 2 * rb
                gcol = k0 // BLOCK + rg
                if MASK_K:
                    kb_mask = kb < (K // 2)
                    g_mask = gcol < n_blocks
                    c = tl.load(
                        cb + rn[:, None] * (K // 2) + kb[None, :],
                        mask=n_mask[:, None] & kb_mask[None, :],
                        other=0,
                        eviction_policy='evict_first',
                    )
                    sc = tl.load(
                        sb + rn[:, None] * n_blocks + gcol[None, :],
                        mask=n_mask[:, None] & g_mask[None, :],
                        other=0,
                        eviction_policy='evict_first',
                    )
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    xe = tl.load(xrow + ke, mask=ke < K, other=0.0).to(tl.float32)
                    xo = tl.load(xrow + ke + 1, mask=(ke + 1) < K, other=0.0).to(tl.float32)
                else:
                    c = tl.load(
                        cb + rn[:, None] * (K // 2) + kb[None, :],
                        mask=n_mask[:, None],
                        other=0,
                        eviction_policy='evict_first',
                    )
                    sc = tl.load(
                        sb + rn[:, None] * n_blocks + gcol[None, :],
                        mask=n_mask[:, None],
                        other=0,
                        eviction_policy='evict_first',
                    )
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    xe = tl.load(xrow + ke).to(tl.float32)
                    xo = tl.load(xrow + ke + 1).to(tl.float32)
                lo = tl.load(cv_ptr + (c & 0xF).to(tl.int32)) * xe[None, :]
                hi = tl.load(cv_ptr + (c >> 4).to(tl.int32)) * xo[None, :]
                acc2 += tl.reshape(tl.reshape(lo + hi, (BLOCK_N, G, GB)) * sv, (BLOCK_N, KB))
            acc = tl.sum(acc2, 1)
            if HAS_OUTER:
                acc = acc * tl.load(o_ptr + e)
        else:
            rk0 = tl.arange(0, BLOCK_K)
            acc1 = tl.zeros((BLOCK_N, BLOCK_K), dtype=tl.float32)
            for k0 in range(0, K, BLOCK_K):
                rk = k0 + rk0
                gcol = k0 // BLOCK + rg
                if MASK_K:
                    k_mask = rk < K
                    g_mask = gcol < n_blocks
                    c = tl.load(
                        cb + rn[:, None] * K + rk[None, :],
                        mask=n_mask[:, None] & k_mask[None, :],
                        other=0,
                        eviction_policy='evict_first',
                    )
                    sc = tl.load(
                        sb + rn[:, None] * n_blocks + gcol[None, :],
                        mask=n_mask[:, None] & g_mask[None, :],
                        other=0,
                        eviction_policy='evict_first',
                    )
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    xt = tl.load(xrow + rk, mask=k_mask, other=0.0).to(tl.float32)
                else:
                    c = tl.load(
                        cb + rn[:, None] * K + rk[None, :],
                        mask=n_mask[:, None],
                        other=0,
                        eviction_policy='evict_first',
                    )
                    sc = tl.load(
                        sb + rn[:, None] * n_blocks + gcol[None, :],
                        mask=n_mask[:, None],
                        other=0,
                        eviction_policy='evict_first',
                    )
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    xt = tl.load(xrow + rk).to(tl.float32)
                w = tl.load(cv_ptr + c.to(tl.int32)) * xt[None, :]
                acc1 += tl.reshape(tl.reshape(w, (BLOCK_N, G, BLOCK)) * sv, (BLOCK_N, BLOCK_K))
            acc = tl.sum(acc1, 1)

    tl.store(y_ptr + r * stride_y + rn, acc.to(y_ptr.dtype.element_ty), mask=n_mask)


def _pack_expert_groups_kernel(
        se_ptr,
        geid_ptr,
        gstart_ptr,
        gend_ptr,
        R,
        BR: tl.constexpr,
):
    """
    Zero-atomic, single-CTA run-length packer for sorted expert ids `se_ptr[0..R-1]` (`R <= BR <= 2048`). Writes
    `(geid[g], gstart[g], gend[g])` for each unique expert group `0..U-1` and zeroes `gstart`/`gend` for `g >= U`
    so a fixed-grid CUDA graph can skip empty groups in one branch with zero host syncs.
    """

    ri = tl.arange(0, BR)
    rm = ri < R
    se = tl.load(se_ptr + ri, mask=rm, other=-1)
    prev = tl.load(se_ptr + tl.maximum(ri - 1, 0), mask=rm, other=-1)
    nxt = tl.load(se_ptr + tl.minimum(ri + 1, R - 1), mask=rm, other=-1)
    is_head = rm & ((ri == 0) | (se != prev))
    is_tail = rm & ((ri == R - 1) | (se != nxt))
    gid = tl.cumsum(is_head.to(tl.int32), 0) - 1
    num_g = tl.sum(is_head.to(tl.int32), 0)
    tl.store(geid_ptr + gid, se, mask=is_head)
    tl.store(gstart_ptr + gid, ri.to(tl.int32), mask=is_head)
    tl.store(gend_ptr + gid, (ri + 1).to(tl.int32), mask=is_tail)
    unused = rm & (ri >= num_g)
    tl.store(gstart_ptr + ri, 0, mask=unused)
    tl.store(gend_ptr + ri, 0, mask=unused)


def _mgemv_experts_tiered_grouped_kernel(
        x_ptr,
        order_ptr,
        geid_ptr,
        gstart_ptr,
        gend_ptr,
        e2s_ptr,
        sc_ptr,
        ss_ptr,
        o_ptr,
        hptrs_ptr,
        hits_ptr,
        cv_ptr,
        sv_ptr,
        y_ptr,
        N,
        K,
        stride_x,
        stride_y,
        stride_ce,
        stride_se,
        NIBBLES: tl.constexpr,
        HAS_OUTER: tl.constexpr,
        BLOCK: tl.constexpr,
        X_DIV: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
        MASK_K: tl.constexpr,
        MAX_M: tl.constexpr,
        RECORD_HITS: tl.constexpr,
):
    """
    Deduplicated multi-token variant of `_mgemv_experts_tiered_kernel` for speculative verify / multi-row steps
    (`T > 1`): each program `(pid_n, g)` serves all rows sharing unique expert `geid[g]` in one pass over the
    expert's weights (reading each hot VRAM or cold zero-copy PCIe expert ONCE for all `1..T` matching tokens).
    Separate hot/cold loops and sequential low/high-nibble decode keep register pressure low so PCIe concurrency
    stays near hardware peak (~1.9x faster at T=4 and ~2.8x faster at T=8 on Flash-Next shapes).
    """

    pid_n = tl.program_id(0)
    g = tl.program_id(1)
    gstart = tl.load(gstart_ptr + g)
    gend = tl.load(gend_ptr + g)
    glen = gend - gstart
    if glen <= 0:
        return

    e = tl.load(geid_ptr + g).to(tl.int64)
    slot = tl.load(e2s_ptr + e).to(tl.int64)
    if RECORD_HITS:
        if pid_n == 0:
            tl.atomic_add(hits_ptr + e, glen)

    rn = pid_n * BLOCK_N + tl.arange(0, BLOCK_N)
    n_mask = rn < N
    n_blocks = K // BLOCK
    G: tl.constexpr = BLOCK_K // BLOCK
    KB: tl.constexpr = BLOCK_K // 2
    GB: tl.constexpr = BLOCK // 2
    rg = tl.arange(0, G)
    rm = tl.arange(0, MAX_M)

    if slot >= 0:
        cb = sc_ptr + slot * stride_ce
        sb = ss_ptr + slot * stride_se
        if NIBBLES:
            rb = tl.arange(0, KB)
            if HAS_OUTER:
                ov = tl.load(o_ptr + e)
            for m0 in range(0, glen, MAX_M):
                chunk = tl.minimum(glen - m0, MAX_M)
                acc = tl.zeros((BLOCK_N, MAX_M), dtype=tl.float32)
                for k0 in range(0, K, BLOCK_K):
                    kb = k0 // 2 + rb
                    ke = k0 + 2 * rb
                    gcol = k0 // BLOCK + rg
                    if MASK_K:
                        c = tl.load(
                            cb + rn[:, None] * (K // 2) + kb[None, :],
                            mask=n_mask[:, None] & (kb[None, :] < (K // 2)),
                            other=0,
                        )
                        sc = tl.load(
                            sb + rn[:, None] * n_blocks + gcol[None, :],
                            mask=n_mask[:, None] & (gcol[None, :] < n_blocks),
                            other=0,
                        )
                    else:
                        c = tl.load(cb + rn[:, None] * (K // 2) + kb[None, :], mask=n_mask[:, None], other=0)
                        sc = tl.load(sb + rn[:, None] * n_blocks + gcol[None, :], mask=n_mask[:, None], other=0)
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    w_lo = tl.reshape(
                        tl.reshape(tl.load(cv_ptr + (c & 0xF).to(tl.int32)), (BLOCK_N, G, GB)) * sv,
                        (BLOCK_N, KB),
                    )
                    for mi in range(chunk):
                        r_row = tl.load(order_ptr + gstart + m0 + mi).to(tl.int64)
                        xrow = x_ptr + (r_row // X_DIV) * stride_x
                        xe = (
                            tl.load(xrow + ke, mask=ke < K, other=0.0).to(tl.float32)
                            if MASK_K else
                            tl.load(xrow + ke).to(tl.float32)
                        )
                        acc += tl.where(rm[None, :] == mi, tl.sum(w_lo * xe[None, :], 1)[:, None], 0.0)
                    w_hi = tl.reshape(
                        tl.reshape(tl.load(cv_ptr + (c >> 4).to(tl.int32)), (BLOCK_N, G, GB)) * sv,
                        (BLOCK_N, KB),
                    )
                    for mi in range(chunk):
                        r_row = tl.load(order_ptr + gstart + m0 + mi).to(tl.int64)
                        xrow = x_ptr + (r_row // X_DIV) * stride_x
                        xo = (
                            tl.load(xrow + ke + 1, mask=(ke + 1) < K, other=0.0).to(tl.float32)
                            if MASK_K else
                            tl.load(xrow + ke + 1).to(tl.float32)
                        )
                        acc += tl.where(rm[None, :] == mi, tl.sum(w_hi * xo[None, :], 1)[:, None], 0.0)
                if HAS_OUTER:
                    acc = acc * ov
                mm = rm < chunk
                rows_m = tl.load(order_ptr + gstart + m0 + rm, mask=mm, other=0).to(tl.int64)
                tl.store(
                    y_ptr + rows_m[None, :] * stride_y + rn[:, None],
                    acc.to(y_ptr.dtype.element_ty),
                    mask=n_mask[:, None] & mm[None, :],
                )
        else:
            rk0 = tl.arange(0, BLOCK_K)
            for m0 in range(0, glen, MAX_M):
                chunk = tl.minimum(glen - m0, MAX_M)
                acc = tl.zeros((BLOCK_N, MAX_M), dtype=tl.float32)
                for k0 in range(0, K, BLOCK_K):
                    rk = k0 + rk0
                    gcol = k0 // BLOCK + rg
                    if MASK_K:
                        c = tl.load(
                            cb + rn[:, None] * K + rk[None, :],
                            mask=n_mask[:, None] & (rk[None, :] < K),
                            other=0,
                        )
                        sc = tl.load(
                            sb + rn[:, None] * n_blocks + gcol[None, :],
                            mask=n_mask[:, None] & (gcol[None, :] < n_blocks),
                            other=0,
                        )
                    else:
                        c = tl.load(cb + rn[:, None] * K + rk[None, :], mask=n_mask[:, None], other=0)
                        sc = tl.load(sb + rn[:, None] * n_blocks + gcol[None, :], mask=n_mask[:, None], other=0)
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    w = tl.reshape(
                        tl.reshape(tl.load(cv_ptr + c.to(tl.int32)), (BLOCK_N, G, BLOCK)) * sv,
                        (BLOCK_N, BLOCK_K),
                    )
                    for mi in range(chunk):
                        r_row = tl.load(order_ptr + gstart + m0 + mi).to(tl.int64)
                        xrow = x_ptr + (r_row // X_DIV) * stride_x
                        xt = (
                            tl.load(xrow + rk, mask=rk < K, other=0.0).to(tl.float32)
                            if MASK_K else
                            tl.load(xrow + rk).to(tl.float32)
                        )
                        acc += tl.where(rm[None, :] == mi, tl.sum(w * xt[None, :], 1)[:, None], 0.0)
                mm = rm < chunk
                rows_m = tl.load(order_ptr + gstart + m0 + rm, mask=mm, other=0).to(tl.int64)
                tl.store(
                    y_ptr + rows_m[None, :] * stride_y + rn[:, None],
                    acc.to(y_ptr.dtype.element_ty),
                    mask=n_mask[:, None] & mm[None, :],
                )
    else:
        hc_ptr = tl.load(hptrs_ptr + 0).to(tl.pointer_type(tl.uint8))
        hs_ptr = tl.load(hptrs_ptr + 1).to(tl.pointer_type(tl.uint8))
        cb = hc_ptr + e * stride_ce
        sb = hs_ptr + e * stride_se
        if NIBBLES:
            rb = tl.arange(0, KB)
            if HAS_OUTER:
                ov = tl.load(o_ptr + e)
            for m0 in range(0, glen, MAX_M):
                chunk = tl.minimum(glen - m0, MAX_M)
                acc = tl.zeros((BLOCK_N, MAX_M), dtype=tl.float32)
                for k0 in range(0, K, BLOCK_K):
                    kb = k0 // 2 + rb
                    ke = k0 + 2 * rb
                    gcol = k0 // BLOCK + rg
                    if MASK_K:
                        c = tl.load(
                            cb + rn[:, None] * (K // 2) + kb[None, :],
                            mask=n_mask[:, None] & (kb[None, :] < (K // 2)),
                            other=0,
                            eviction_policy='evict_first',
                        )
                        sc = tl.load(
                            sb + rn[:, None] * n_blocks + gcol[None, :],
                            mask=n_mask[:, None] & (gcol[None, :] < n_blocks),
                            other=0,
                            eviction_policy='evict_first',
                        )
                    else:
                        c = tl.load(
                            cb + rn[:, None] * (K // 2) + kb[None, :],
                            mask=n_mask[:, None],
                            other=0,
                            eviction_policy='evict_first',
                        )
                        sc = tl.load(
                            sb + rn[:, None] * n_blocks + gcol[None, :],
                            mask=n_mask[:, None],
                            other=0,
                            eviction_policy='evict_first',
                        )
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    w_lo = tl.reshape(
                        tl.reshape(tl.load(cv_ptr + (c & 0xF).to(tl.int32)), (BLOCK_N, G, GB)) * sv,
                        (BLOCK_N, KB),
                    )
                    for mi in range(chunk):
                        r_row = tl.load(order_ptr + gstart + m0 + mi).to(tl.int64)
                        xrow = x_ptr + (r_row // X_DIV) * stride_x
                        xe = (
                            tl.load(xrow + ke, mask=ke < K, other=0.0).to(tl.float32)
                            if MASK_K else
                            tl.load(xrow + ke).to(tl.float32)
                        )
                        acc += tl.where(rm[None, :] == mi, tl.sum(w_lo * xe[None, :], 1)[:, None], 0.0)
                    w_hi = tl.reshape(
                        tl.reshape(tl.load(cv_ptr + (c >> 4).to(tl.int32)), (BLOCK_N, G, GB)) * sv,
                        (BLOCK_N, KB),
                    )
                    for mi in range(chunk):
                        r_row = tl.load(order_ptr + gstart + m0 + mi).to(tl.int64)
                        xrow = x_ptr + (r_row // X_DIV) * stride_x
                        xo = (
                            tl.load(xrow + ke + 1, mask=(ke + 1) < K, other=0.0).to(tl.float32)
                            if MASK_K else
                            tl.load(xrow + ke + 1).to(tl.float32)
                        )
                        acc += tl.where(rm[None, :] == mi, tl.sum(w_hi * xo[None, :], 1)[:, None], 0.0)
                if HAS_OUTER:
                    acc = acc * ov
                mm = rm < chunk
                rows_m = tl.load(order_ptr + gstart + m0 + rm, mask=mm, other=0).to(tl.int64)
                tl.store(
                    y_ptr + rows_m[None, :] * stride_y + rn[:, None],
                    acc.to(y_ptr.dtype.element_ty),
                    mask=n_mask[:, None] & mm[None, :],
                )
        else:
            rk0 = tl.arange(0, BLOCK_K)
            for m0 in range(0, glen, MAX_M):
                chunk = tl.minimum(glen - m0, MAX_M)
                acc = tl.zeros((BLOCK_N, MAX_M), dtype=tl.float32)
                for k0 in range(0, K, BLOCK_K):
                    rk = k0 + rk0
                    gcol = k0 // BLOCK + rg
                    if MASK_K:
                        c = tl.load(
                            cb + rn[:, None] * K + rk[None, :],
                            mask=n_mask[:, None] & (rk[None, :] < K),
                            other=0,
                            eviction_policy='evict_first',
                        )
                        sc = tl.load(
                            sb + rn[:, None] * n_blocks + gcol[None, :],
                            mask=n_mask[:, None] & (gcol[None, :] < n_blocks),
                            other=0,
                            eviction_policy='evict_first',
                        )
                    else:
                        c = tl.load(
                            cb + rn[:, None] * K + rk[None, :],
                            mask=n_mask[:, None],
                            other=0,
                            eviction_policy='evict_first',
                        )
                        sc = tl.load(
                            sb + rn[:, None] * n_blocks + gcol[None, :],
                            mask=n_mask[:, None],
                            other=0,
                            eviction_policy='evict_first',
                        )
                    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
                    w = tl.reshape(
                        tl.reshape(tl.load(cv_ptr + c.to(tl.int32)), (BLOCK_N, G, BLOCK)) * sv,
                        (BLOCK_N, BLOCK_K),
                    )
                    for mi in range(chunk):
                        r_row = tl.load(order_ptr + gstart + m0 + mi).to(tl.int64)
                        xrow = x_ptr + (r_row // X_DIV) * stride_x
                        xt = (
                            tl.load(xrow + rk, mask=rk < K, other=0.0).to(tl.float32)
                            if MASK_K else
                            tl.load(xrow + rk).to(tl.float32)
                        )
                        acc += tl.where(rm[None, :] == mi, tl.sum(w * xt[None, :], 1)[:, None], 0.0)
                mm = rm < chunk
                rows_m = tl.load(order_ptr + gstart + m0 + rm, mask=mm, other=0).to(tl.int64)
                tl.store(
                    y_ptr + rows_m[None, :] * stride_y + rn[:, None],
                    acc.to(y_ptr.dtype.element_ty),
                    mask=n_mask[:, None] & mm[None, :],
                )


def mgemv_experts_tiered(
        x: torch.Tensor,
        eids: torch.Tensor,
        e2s: torch.Tensor,
        slot_codes: torch.Tensor,
        slot_scales: torch.Tensor,
        outer: torch.Tensor | None,
        host_ptrs: torch.Tensor,
        code_values: torch.Tensor,
        scale_values: torch.Tensor,
        block: int,
        shape: tuple[int, int],
        *,
        hits: torch.Tensor | None = None,
        x_div: int = 1,
        block_n: int | None = None,
        block_k: int | None = None,
        num_warps: int | None = None,
        grouped: bool | None = None,
) -> torch.Tensor:
    """
    y [R, N]: row r = x[r // x_div] @ w[eids[r]].T, dispatching per row on GPU between VRAM cache slots (`e2s[e] >= 0`)
    and UVA-mapped host RAM (`host_ptrs[0..1]`). For multi-token verify batches (`16 <= R <= 256`, or `grouped=True`),
    deduplicates expert ids on-GPU (`_mgemv_experts_tiered_grouped_kernel`) so each distinct hot/cold expert is read
    once across all matching tokens in the batch.
    """

    ensure_kernels()
    n, k = shape
    x2 = x if x.stride(-1) == 1 else x.contiguous()
    r = eids.shape[0]
    nibbles = slot_codes.shape[-1] == k // 2
    has_outer = outer is not None
    if block_k is not None:
        bk = block_k
        mask_k = (k % bk) != 0
        bn = (16 if r <= 16 else 32) if block_n is None else block_n
        nw = (8 if bk >= 256 else 4) if num_warps is None else num_warps
    elif nibbles and k % 512 == 0 and 512 % block == 0:
        # 256B contiguous PCIe bursts + high CTA count saturate PCIe 4.0 x16 (20-22+ GB/s) on cold experts while
        # keeping all-hot HBM latency down to ~13.6 us (10x [1280, 2560]).
        bk = 512
        mask_k = False
        bn = 16 if block_n is None else block_n
        nw = 4 if num_warps is None else num_warps
    elif nibbles and k > 256 and k % block == 0:
        # 128B PCIe bursts with BN=32, nw=4 hit ~20.9 GB/s cold and ~8.9 us hot on down [2560, 640].
        bk = 256
        mask_k = (k % bk) != 0
        bn = 32 if block_n is None else block_n
        nw = 4 if num_warps is None else num_warps
    else:
        bk = _microscaled_block_k(k, block)
        mask_k = False
        bn = (16 if r <= 8 else 32) if block_n is None else block_n
        nw = 4 if num_warps is None else num_warps
    y = torch.empty((r, n), dtype=x.dtype, device=x.device)
    use_grouped = (16 <= r <= 2048) if grouped is None else (grouped and 1 <= r <= 2048)
    if use_grouped:
        if num_warps is None and nibbles and k <= 1024 and bn >= 32:
            nw = 8
        order = torch.argsort(eids).to(torch.int32)
        se = eids.index_select(0, order.to(torch.int64))
        geid = torch.empty((r,), dtype=torch.int32, device=x.device)
        gstart = torch.empty((r,), dtype=torch.int32, device=x.device)
        gend = torch.empty((r,), dtype=torch.int32, device=x.device)
        br = max(16, 1 << (r - 1).bit_length())
        _pack_expert_groups_jit[(1,)](se, geid, gstart, gend, r, BR=br, num_warps=4 if br >= 512 else 2)
        _mexperts_tiered_grouped_jit[(triton.cdiv(n, bn), min(r, e2s.shape[0]))](
            x2,
            order,
            geid,
            gstart,
            gend,
            e2s,
            slot_codes,
            slot_scales,
            outer if outer is not None else scale_values,  # (unread without HAS_OUTER)
            host_ptrs,
            hits if hits is not None else e2s,  # (unread without RECORD_HITS)
            code_values,
            scale_values,
            y,
            n,
            k,
            x2.stride(0),
            y.stride(0),
            slot_codes.stride(0),
            slot_scales.stride(0),
            NIBBLES=nibbles,
            HAS_OUTER=has_outer,
            BLOCK=block,
            X_DIV=x_div,
            BLOCK_N=bn,
            BLOCK_K=bk,
            MASK_K=mask_k,
            MAX_M=8,
            RECORD_HITS=hits is not None,
            num_warps=nw,
        )
        return y
    _mexperts_tiered_jit[(triton.cdiv(n, bn), r)](
        x2,
        eids,
        e2s,
        slot_codes,
        slot_scales,
        outer if outer is not None else scale_values,  # (unread without HAS_OUTER)
        host_ptrs,
        hits if hits is not None else e2s,  # (unread without RECORD_HITS)
        code_values,
        scale_values,
        y,
        n,
        k,
        x2.stride(0),
        y.stride(0),
        slot_codes.stride(0),
        slot_scales.stride(0),
        NIBBLES=nibbles,
        HAS_OUTER=has_outer,
        BLOCK=block,
        X_DIV=x_div,
        BLOCK_N=bn,
        BLOCK_K=bk,
        MASK_K=mask_k,
        RECORD_HITS=hits is not None,
        num_warps=nw,
    )
    return y


def _mdequant_kernel(
        c_ptr,
        s_ptr,
        o_ptr,
        cv_ptr,
        sv_ptr,
        w_ptr,
        N,
        K,
        PER,
        NIBBLES: tl.constexpr,
        HAS_OUTER: tl.constexpr,
        BLOCK: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
):
    """
    Microscaled matrices written out dense, one pass: a program stores a [BLOCK_N, BLOCK_K] tile of code value *
    scale value (* with HAS_OUTER the factor at o_ptr of the matrix the row is in, every PER rows another's),
    computed in float32, in the output's dtype. What a prefill's matmul against an expert needs (`_dequant_kernel`,
    for these formats) -- for one, or for a run of them stacked along the rows.
    """

    rn = tl.program_id(0) * BLOCK_N + tl.arange(0, BLOCK_N)
    k0 = tl.program_id(1) * BLOCK_K
    n_mask = rn < N
    n_blocks = K // BLOCK
    G: tl.constexpr = BLOCK_K // BLOCK
    gcol = k0 // BLOCK + tl.arange(0, G)
    sc = tl.load(s_ptr + rn[:, None] * n_blocks + gcol[None, :], mask=n_mask[:, None], other=0)
    sv = tl.load(sv_ptr + sc.to(tl.int32))[:, :, None]
    w_row = w_ptr + rn[:, None].to(tl.int64) * K
    if NIBBLES:
        if HAS_OUTER:
            sv = sv * tl.load(o_ptr + rn // PER, mask=n_mask, other=0.0)[:, None, None]
        KB: tl.constexpr = BLOCK_K // 2
        GB: tl.constexpr = BLOCK // 2
        rb = tl.arange(0, KB)
        c_off = rn[:, None].to(tl.int64) * (K // 2) + (k0 // 2 + rb)[None, :]
        c = tl.load(c_ptr + c_off, mask=n_mask[:, None], other=0)
        lo = tl.reshape(tl.reshape(tl.load(cv_ptr + (c & 0xF).to(tl.int32)), (BLOCK_N, G, GB)) * sv, (BLOCK_N, KB))
        hi = tl.reshape(tl.reshape(tl.load(cv_ptr + (c >> 4).to(tl.int32)), (BLOCK_N, G, GB)) * sv, (BLOCK_N, KB))
        ke = (k0 + 2 * rb)[None, :]  # the low nibble is the even column
        tl.store(w_row + ke, lo.to(w_ptr.dtype.element_ty), mask=n_mask[:, None])
        tl.store(w_row + ke + 1, hi.to(w_ptr.dtype.element_ty), mask=n_mask[:, None])
    else:
        rk = (k0 + tl.arange(0, BLOCK_K))[None, :]
        c = tl.load(c_ptr + rn[:, None].to(tl.int64) * K + rk, mask=n_mask[:, None], other=0)
        w = tl.reshape(tl.reshape(tl.load(cv_ptr + c.to(tl.int32)), (BLOCK_N, G, BLOCK)) * sv, (BLOCK_N, BLOCK_K))
        tl.store(w_row + rk, w.to(w_ptr.dtype.element_ty), mask=n_mask[:, None])


def mdequantize(
        codes: torch.Tensor,
        scales: torch.Tensor,
        outer: torch.Tensor | None,
        code_values: torch.Tensor,
        scale_values: torch.Tensor,
        block: int,
        shape: tuple[int, int],
        dtype: torch.dtype,
        block_n: int = 16,
) -> torch.Tensor:
    """
    The dense weight of microscaled matrices, in `dtype` (see _mdequant_kernel): [N, K] for one (codes [N, K / 2]
    for 4-bit formats or [N, K] for 8-bit; scales [N, K / block]; optional `outer`), or [E, N, K] for a stack of E.
    """

    ensure_kernels()
    n, k = shape
    bk = _microscaled_block_k(k, block)
    stack = codes.shape[0] if codes.dim() == 3 else 1
    w = torch.empty((stack * n, k), dtype=dtype, device=codes.device)
    _mdequant_jit[(triton.cdiv(stack * n, block_n), k // bk)](
        codes,
        scales,
        outer if outer is not None else scale_values,  # (unread without HAS_OUTER)
        code_values,
        scale_values,
        w,
        stack * n,
        k,
        n,
        NIBBLES=codes.shape[-1] == k // 2,
        HAS_OUTER=outer is not None,
        BLOCK=block,
        BLOCK_N=block_n,
        BLOCK_K=bk,
        num_warps=4,
    )
    return w if codes.dim() == 2 else w.reshape(stack, n, k)


def _dequant_kernel(
        q_ptr,
        s_ptr,
        b_ptr,
        w_ptr,
        N,
        K,
        stride_qe,
        stride_se,
        stride_we,
        BITS: tl.constexpr,
        GROUP: tl.constexpr,
        BLOCK_N: tl.constexpr,
        BLOCK_K: tl.constexpr,
):
    """
    A quantized weight (or a stack of E expert weights) written out dense, one pass: a program reads a
    `[BLOCK_N, BLOCK_K]` tile of codes with its per-group scales and biases and stores `code * scale + bias`, computed
    in float32 as the GEMV kernels compute it, in the output's dtype. Grid is `(cdiv(N, BLOCK_N), K // BLOCK_K, E)`.
    """

    rn = tl.program_id(0) * BLOCK_N + tl.arange(0, BLOCK_N)
    k0 = tl.program_id(1) * BLOCK_K
    e = tl.program_id(2)
    n_mask = rn < N
    n_groups = K // GROUP
    G: tl.constexpr = BLOCK_K // GROUP
    gcol = k0 // GROUP + tl.arange(0, G)
    qb = q_ptr + e * stride_qe
    sb = s_ptr + e * stride_se
    bb = b_ptr + e * stride_se
    s = tl.load(sb + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
    b = tl.load(bb + rn[:, None] * n_groups + gcol[None, :], mask=n_mask[:, None], other=0.0)
    s = s.to(tl.float32)[:, :, None]
    b = b.to(tl.float32)[:, :, None]
    w_row = w_ptr + e * stride_we + rn[:, None].to(tl.int64) * K
    if BITS == 4:
        KB: tl.constexpr = BLOCK_K // 2
        GB: tl.constexpr = GROUP // 2
        rb = tl.arange(0, KB)
        q_off = rn[:, None].to(tl.int64) * (K // 2) + (k0 // 2 + rb)[None, :]
        q = tl.load(qb + q_off, mask=n_mask[:, None], other=0)
        lo = tl.reshape(tl.reshape((q & 0xF).to(tl.float32), (BLOCK_N, G, GB)) * s + b, (BLOCK_N, KB))
        hi = tl.reshape(tl.reshape((q >> 4).to(tl.float32), (BLOCK_N, G, GB)) * s + b, (BLOCK_N, KB))
        ke = (k0 + 2 * rb)[None, :]  # the low nibble is the even column
        tl.store(w_row + ke, lo.to(w_ptr.dtype.element_ty), mask=n_mask[:, None])
        tl.store(w_row + ke + 1, hi.to(w_ptr.dtype.element_ty), mask=n_mask[:, None])
    else:
        rk = (k0 + tl.arange(0, BLOCK_K))[None, :]
        q = tl.load(qb + rn[:, None].to(tl.int64) * K + rk, mask=n_mask[:, None], other=0)
        w = tl.reshape(tl.reshape(q.to(tl.float32), (BLOCK_N, G, GROUP)) * s + b, (BLOCK_N, BLOCK_K))
        tl.store(w_row + rk, w.to(w_ptr.dtype.element_ty), mask=n_mask[:, None])


def dequantize(
        q: torch.Tensor,
        scale: torch.Tensor,
        bias: torch.Tensor,
        bits: int,
        group: int,
        shape: tuple[int, int],
        dtype: torch.dtype,
        block_n: int = 16,
) -> torch.Tensor:
    """
    The dense weight of packed codes q with per-group scale / bias: `[N, K]` for a 2-D input or `[E, N, K]` for a 3-D
    expert stack, in `dtype` (see _dequant_kernel). K must be a multiple of the tile (256, 128 or 64 columns,
    whichever divides it) -- it is one of the group, 64, for anything the quantizer made.
    """

    ensure_kernels()
    n, k = shape
    bk = next((c for c in (256, 128, 64) if k % c == 0 and c % group == 0), 0)
    if not bk:
        raise ValueError(f'dequantize needs K ({k}) a multiple of 64 and of the group ({group})')
    is_3d = q.dim() == 3
    stack = q.shape[0] if is_3d else 1
    w = torch.empty((stack, n, k), dtype=dtype, device=q.device)
    _dequant_jit[(triton.cdiv(n, block_n), k // bk, stack)](
        q,
        scale,
        bias,
        w,
        n,
        k,
        q.stride(0) if is_3d else 0,
        scale.stride(0) if is_3d else 0,
        w.stride(0),
        BITS=bits,
        GROUP=group,
        BLOCK_N=block_n,
        BLOCK_K=bk,
        num_warps=4,
    )
    return w if is_3d else w[0]


def _block_k(k: int, cap: int = 128) -> int:
    for bk in (256, 128, 64):
        if bk <= cap and k % bk == 0:
            return bk
    raise ValueError(f'K={k} is not a multiple of 64')


##
# !!! STDLIB DATACLASSES ONLY FOR ANYTHING BUILT INSIDE A torch.compile'D STEP !!!
#
# `GemvConfig` is a *stdlib* frozen dataclass, and `dc` in this module is the stdlib module, on purpose. `qlinear`
# builds a config (`default_config`) and `replace`s one (the block_n override) inside the decode / verify steps, which
# `TorchOps.compile_fn` hands to torch.compile, and torch's tracer (dynamo) cannot construct an omcore *frozen*
# dataclass:
#
#   - omcore's generated frozen `__init__` assigns fields through `object.__setattr__`, bound ahead of time into the
#     generated function's globals. Plain Python runs that exactly like stdlib's `object.__setattr__(self, ...)`: the C
#     slot, bypassing the class's own (raising) `__setattr__`. omcore is correct here.
#   - dynamo special-cases `object.__setattr__` only when it sees that attribute lookup happen inside the traced code
#     (`BuiltinVariable.call_method` in torch/_dynamo/variables/builtin.py). A slot wrapper that arrives already bound,
#     from a function's globals, is traced as an ordinary setattr, which resolves to the class's frozen `__setattr__`,
#     so the trace raises FrozenInstanceError.
#   - Nothing in the traced function catches that, so dynamo gives up on the WHOLE frame and runs it eagerly. There is
#     no error: `--compile` just stops fusing anything in the step, and the only symptom is "hit
#     config.recompile_limit" warnings about unrelated small functions (`TorchOps.reshape`, Triton's launcher lambda)
#     that dynamo then compiles one at a time. On the 27B with no tuned GEMV table this went unnoticed and cost ~4% of
#     every decode round.
#
# Non-frozen omcore dataclasses (TorchQWeight, Qwen35Config) trace fine and stay as they are. omcore is not bent around
# this dynamo quirk; code that runs inside a compiled step uses stdlib dataclasses instead. (A second, smaller trap:
# `omcore.dataclasses.replace` is a self-patching proxy until its first call, and that first call assigns into
# `globals()`, which dynamo cannot trace for any dataclass, frozen or not. Hence stdlib `dc` for the whole module, not
# just the class.)
#
# Both directions are pinned by real torch.compile runs in tests/test_tracing.py:
#
#   - test_compiled_steps_trace_whole compiles the model's real steps (Triton kernels, this module's default-config and
#     block_n paths) under `torch._dynamo.error_on_graph_break(True)`, so an omcore frozen dataclass dragged into a
#     compiled path fails there loudly instead of quietly costing speed.
#   - test_dynamo_still_cannot_trace_omcore_frozen_dataclasses is a canary that FAILS once torch learns to trace them.
#     When it does, this rule (and the stdlib dataclasses it forced) can go.


@dc.dataclass(frozen=True)
class GemvConfig:
    block_n: int = 32
    block_k: int = 128
    num_warps: int = 4
    num_stages: int = 3
    split_k: int = 1
    fma: bool = False  # _qgemv_fma_kernel (registers, M <= 8) instead of the tensor-core _qlinear_kernel


# (N, K, bits) -> config: what `tune` measured and `load_tuned` reads back; a TorchOps holds one (`gemv_tuned`), and
# `resolve_launch` consults it before the heuristics. Configuration, so never a module global: two TorchOps in one
# process may run with different tables (or none).
GemvTable: ta.TypeAlias = ta.Mapping[tuple[int, int, int], GemvConfig]


def default_config(n: int, k: int, bits: int, dtype: torch.dtype) -> GemvConfig:
    """
    Heuristic when nothing is tuned: enough programs to fill the GPU. Narrow outputs (N=5120 at block_n=32 is 160
    programs) get split-K so the K loop is shared across several programs. For int8 in half/bfloat16, the register FMA
    kernel (`fma=True`, `block_n=32`) beats the tensor-core kernel by 15-26% on M <= 8 decode/verify steps while
    falling back automatically to tensor cores for larger M.
    """

    if bits == 8 and dtype != torch.float32:
        block_n = 32
        bk = _block_k(k)
        programs = triton.cdiv(n, block_n)
        split = 1
        while programs * split < 320 and split < 8 and k % (bk * split * 2) == 0:
            split *= 2
        return GemvConfig(
            block_n,
            bk,
            4,
            3,
            split,
            fma=True,
        )

    block_n = 32 if n <= 8192 else 64
    programs = triton.cdiv(n, block_n)
    split = 1
    while programs * split < 512 and split < 8 and k % (_block_k(k) * split * 2) == 0:
        split *= 2
    return GemvConfig(
        block_n,
        _block_k(k),
        4,
        2 if dtype == torch.float32 else 3,
        split,
    )


def load_tuned(path: str) -> dict[tuple[int, int, int], GemvConfig]:
    """Read a table written by `save_tuned` (empty when the file does not exist)."""

    path = os.path.expanduser(path)
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return {(e['n'], e['k'], e['bits']): GemvConfig(**e['config']) for e in json.load(f)}


def save_tuned(path: str, tuned: GemvTable) -> None:
    path = os.path.expanduser(path)
    if d := os.path.dirname(path):
        os.makedirs(d, exist_ok=True)
    with open(path, 'w') as f:
        json.dump(
            [{'n': n, 'k': k, 'bits': b, 'config': dc.asdict(c)} for (n, k, b), c in sorted(tuned.items())],
            f,
            indent=1,
        )


@dc.dataclass(frozen=True)
class Launch:
    """A weight's resolved GEMV launch: the configuration and what of it fit the GPU (see `_resolve`)."""

    cfg: GemvConfig
    block_k: int
    num_stages: int
    split_k: int


def resolve_launch(
        x: torch.Tensor,
        q: torch.Tensor,
        scale: torch.Tensor,
        bias: torch.Tensor,
        bits: int,
        group: int,
        shape: tuple[int, int],
        config: GemvConfig | None = None,
        block_n: int | None = None,
        tuned: GemvTable | None = None,
) -> Launch:
    """
    The launch for a weight of `shape` and activations of x's dtype: `config`, else `tuned[(N, K, bits)]` (see `tune`),
    else `default_config`, with `block_n` overriding that one field; then shrunk until it fits this GPU (`_resolve`,
    remembered per device).

    Call it eagerly, not from a compiled step: it reads and fills a module-level memo, and torch.compile guards on what
    a traced function reads -- a compiled step that looked up `_RESOLVED` is invalidated (and recompiled, ~20 s on the
    27B) by every later resolution of any other shape. TorchOps.linear resolves each weight once, on its first (eager)
    call, keeps the result on the weight and hands it to `qlinear`, so the traced path reads no shared table.
    """

    n, k = shape
    cfg = config or (tuned or {}).get((n, k, bits)) or default_config(n, k, bits, x.dtype)
    if block_n is not None:
        cfg = dc.replace(cfg, block_n=block_n)
    key = (n, k, bits, x.dtype, x.device, cfg)
    resolved = _RESOLVED.get(key)
    if resolved is None:
        x2 = x.reshape(-1, k)
        if x2.stride(1) != 1:
            x2 = x2.contiguous()
        resolved = _RESOLVED[key] = _resolve(
            x2,
            q,
            scale,
            bias,
            bits,
            group,
            n,
            k,
            cfg,
        )
    bk, num_stages, split = resolved
    return Launch(cfg, bk, num_stages, split)


def qlinear(
        x: torch.Tensor,
        q: torch.Tensor,
        scale: torch.Tensor,
        bias: torch.Tensor,
        bits: int,
        group: int,
        shape: tuple[int, int],
        config: GemvConfig | None = None,
        block_n: int | None = None,
        launch: Launch | None = None,
) -> torch.Tensor:
    """
    x [..., K] @ w.T -> [..., N] in x's dtype, w given as packed codes + per-group scale/bias.

    The launch is `launch` when given (the only form to use inside a compiled step -- see `resolve_launch`), else
    resolved here from `config` / `block_n`. split_k > 1 runs the K loop on several programs and sums float32 partials
    (one extra tiny kernel); it is what makes the narrow projections (o_proj, down_proj, out_proj: N=5120) fill the GPU.
    """

    if not HAVE_TRITON:
        raise RuntimeError('triton is not installed')
    ensure_kernels()
    n, k = shape
    if launch is None:
        launch = resolve_launch(
            x,
            q,
            scale,
            bias,
            bits,
            group,
            shape,
            config=config,
            block_n=block_n,
        )
    cfg = launch.cfg
    x2 = x.reshape(-1, k)
    if x2.stride(1) != 1:
        x2 = x2.contiguous()
    m = x2.shape[0]
    bk = launch.block_k
    num_stages = launch.num_stages
    split = launch.split_k
    y = torch.empty((split, m, n), dtype=torch.float32 if split > 1 else x.dtype, device=x.device)
    if cfg.fma and (m <= 1 if bits == 8 else m <= 8):
        grid = (triton.cdiv(n, cfg.block_n), split)
        _fma_jit[grid](
            x2,
            q,
            scale,
            bias,
            y,
            m,
            n,
            k,
            x2.stride(0),
            y.stride(1),
            BITS=bits,
            GROUP=group,
            BLOCK_M=8,
            BLOCK_N=cfg.block_n,
            BLOCK_K=bk,
            SPLIT_K=split,
            num_warps=cfg.num_warps,
            num_stages=num_stages,
        )
        out = y.sum(0).to(x.dtype) if split > 1 else y[0]
        return out.reshape(*x.shape[:-1], n)
    grid = (  # type: ignore[assignment]
        triton.cdiv(n, cfg.block_n),
        triton.cdiv(m, 16),
        split,
    )
    _qlinear_jit[grid](
        x2,
        q,
        scale,
        bias,
        y,
        m,
        n,
        k,
        x2.stride(0),
        y.stride(1),
        BITS=bits,
        GROUP=group,
        BLOCK_M=16,
        BLOCK_N=cfg.block_n,
        BLOCK_K=bk,
        SPLIT_K=split,
        IEEE=(x.dtype == torch.float32),
        num_warps=cfg.num_warps,
        num_stages=num_stages,
    )
    out = y.sum(0).to(x.dtype) if split > 1 else y[0]
    return out.reshape(*x.shape[:-1], n)


def _resolve(
        x2,
        q,
        scale,
        bias,
        bits,
        group,
        n,
        k,
        cfg: GemvConfig,
) -> tuple[int, int, int]:
    """
    Find (block_k, num_stages, split_k) for `cfg` that fits the GPU's shared memory: try as configured, shrink the K
    block, then the pipeline depth. Runs once per (shape, dtype, config).
    """

    m = x2.shape[0]
    bk = _block_k(k, cfg.block_k)
    split = cfg.split_k
    while split > 1 and k % (bk * split):
        split //= 2
    num_stages = cfg.num_stages
    while True:
        y = torch.empty((split, m, n), dtype=torch.float32 if split > 1 else x2.dtype, device=x2.device)
        grid = (triton.cdiv(n, cfg.block_n), triton.cdiv(m, 16), split)
        try:
            if cfg.fma and (m <= 1 if bits == 8 else m <= 8):
                _fma_jit[(triton.cdiv(n, cfg.block_n), split)](
                    x2,
                    q,
                    scale,
                    bias,
                    y,
                    m,
                    n,
                    k,
                    x2.stride(0),
                    y.stride(1),
                    BITS=bits,
                    GROUP=group,
                    BLOCK_M=8,
                    BLOCK_N=cfg.block_n,
                    BLOCK_K=bk,
                    SPLIT_K=split,
                    num_warps=cfg.num_warps,
                    num_stages=num_stages,
                )
                return bk, num_stages, split
            _qlinear_jit[grid](
                x2,
                q,
                scale,
                bias,
                y,
                m,
                n,
                k,
                x2.stride(0),
                y.stride(1),
                BITS=bits,
                GROUP=group,
                BLOCK_M=16,
                BLOCK_N=cfg.block_n,
                BLOCK_K=bk,
                SPLIT_K=split,
                IEEE=(x2.dtype == torch.float32),
                num_warps=cfg.num_warps,
                num_stages=num_stages,
            )
            return bk, num_stages, split
        except triton.runtime.errors.OutOfResources:
            if bk > 64 and k % (bk // 2) == 0:
                bk //= 2
            elif num_stages > 1:
                num_stages -= 1
            else:
                raise


def time_graphed(fn: ta.Callable[[int], ta.Any], reps: int = 10, iters: int = 5) -> float:
    """
    Seconds per call of `fn(i)`, measured as CUDA-graph replays: `reps` calls are captured into one graph and the graph
    is replayed `iters` times between CUDA events. An eager Triton launch costs ~40-50 us of Python and launcher
    overhead, which is more than most of these kernels take -- timing eagerly makes every small shape look identical
    (and penalises split-K for its extra reduction launch). Inside a graph only the GPU time is left, which is also how
    the kernels run in the decode step. `fn` gets the rep index so the caller can rotate through several copies of the
    weight: a weight smaller than the L2 cache (96 MB on a 5090) that is timed on its own is served from L2 after the
    first pass and reports bandwidth the decode step, which streams every weight once from DRAM, will never see.
    """

    fn(0)
    fn(1 % reps)
    torch.cuda.synchronize()
    s = torch.cuda.Stream()
    s.wait_stream(torch.cuda.current_stream())
    with torch.cuda.stream(s):
        fn(0)
    torch.cuda.current_stream().wait_stream(s)
    g = torch.cuda.CUDAGraph()
    with torch.cuda.graph(g):
        for i in range(reps):
            fn(i)
    g.replay()
    torch.cuda.synchronize()
    start = torch.cuda.Event(enable_timing=True)
    end = torch.cuda.Event(enable_timing=True)
    start.record()
    for _ in range(iters):
        g.replay()
    end.record()
    torch.cuda.synchronize()
    return start.elapsed_time(end) / 1000.0 / (reps * iters)


def tune(
        shapes: ta.Iterable[tuple[int, int]],
        bits: int,
        dtype: ta.Any = None,
        m: int = 1,
        group: int = 64,
        device: str = 'cuda',
        log: ta.Callable[[str], None] | None = print,
) -> dict[tuple[int, int, int], GemvConfig]:
    """
    Sweep launch configurations per (N, K) on the current GPU and return the fastest of each (`save_tuned`). Prints
    achieved GB/s of packed-weight traffic per shape (the number to compare against the card's bandwidth). Timing is by
    CUDA-graph replay (see `time_graphed`), so it reflects what the decode graph sees. Each configuration is a Triton
    compile (~1 s), so the sweep is kept to ~16-64 per shape: a few minutes for the ~9 distinct shapes of a model.
    """

    if dtype is None:
        dtype = torch.bfloat16
    import itertools

    out: dict[tuple[int, int, int], GemvConfig] = {}
    from .torch import TorchOps

    ops = TorchOps(device, quant_native=True)
    for n, k in shapes:
        w = torch.randn(n, k, device=device) * 0.05
        qw = ops.quantize(w.cpu().numpy(), bits, group, dtype, search=False)
        x = torch.randn(m, k, device=device, dtype=dtype)
        ref = None
        best: tuple[float, GemvConfig] | None = None
        nbytes = qw.q.numel() + qw.scale.numel() * qw.scale.element_size() * 2
        # enough distinct copies of the weight to exceed L2 across the captured reps (see time_graphed)
        n_copies = max(1, min(16, -(-256 * 2**20 // nbytes)))
        copies = [qw] + [
            dc.replace(
                qw,
                q=qw.q.clone(),
                scale=qw.scale.clone(),
                bias=qw.bias.clone(),
            )
            for _ in range(n_copies - 1)
        ]
        reps = max(10, n_copies)
        bns = (16, 32) if n <= 2048 else (32, 64) if n <= 16384 else (64, 128)
        bks = tuple(b for b in (128, 256) if k % b == 0) or (64,)
        sks = (1, 2, 4, 8) if n <= 16384 else (1,)
        for (
                fma,
                bn,
                bk,
                nw,
                ns,
                sk,
        ) in itertools.product(
            (False, True),
            bns,
            bks,
            (4, 8),
            (2, 3),
            sks,
        ):
            if k % (bk * sk):
                continue
            if fma and (bn > 64 or bk > 128 or (m > 1 if bits == 8 else m > 8)):
                continue  # the FMA tile lives in registers: [bn, bk] f32 per plane
            cfg = GemvConfig(
                bn,
                bk,
                nw,
                ns,
                sk,
                fma,
            )
            try:
                y = qlinear(
                    x,
                    qw.q,
                    qw.scale,
                    qw.bias,
                    bits,
                    group,
                    (n, k),
                    config=cfg,
                )
                torch.cuda.synchronize()
                if ref is None:
                    ref = (x.float() @ qw.dequant(torch.float32).T)
                if ((y.float() - ref).abs().max() / ref.abs().max()).item() > 3e-2:
                    if log:
                        log(f'  !! N={n} K={k} {cfg} computes wrong results; skipped')
                    continue
                dt = time_graphed(
                    lambda i: qlinear(
                        x,
                        copies[i % n_copies].q,
                        copies[i % n_copies].scale,
                        copies[i % n_copies].bias,
                        bits,
                        group,
                        (n, k),
                        config=cfg,
                    ),
                    reps=reps,
                )
            except triton.runtime.errors.OutOfResources:
                continue
            if best is None or dt < best[0]:
                best = (dt, cfg)
        if best is None:
            raise RuntimeError(f'no working configuration for N={n} K={k}')
        dt, cfg = best
        out[(n, k, bits)] = cfg
        if log:
            log(f'N={n:7d} K={k:6d} int{bits}: {dt * 1e6:7.1f} us  {nbytes / dt / 1e9:7.0f} GB/s  {cfg}')
    return out
