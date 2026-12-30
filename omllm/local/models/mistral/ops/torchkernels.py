# ruff: noqa: N803 N806
"""
Triton kernels for Mistral 5 / NemoChonk (`MistralOps`):

- `gdp_step`: register-resident Gated DeltaProduct recurrence for any `T` (decode `T=1`, speculative verify with
  `all_states=True`, and prefill chunks). Each thread block holds a `[DK, BLOCK_DV]` tile of one head's state `S` in
  registers for the entire run, executing the decay + `NH` unrolled Householder updates + query readout per token with
  zero intermediate global memory traffic.
- `dsa_scores`: fused Lightning Indexer token scoring (`sum_h iw[t, h] * relu(iq[h, t] . ik[s]) * scale`) with causal
  early-skip past `qpos`, split into register-accumulator decode (`T < 16`) and Tensor-Core prefill (`T >= 16`).
"""
import importlib
import typing as ta

from omcore import lang

from ....backends.torch_triton import HAVE_TRITON


if ta.TYPE_CHECKING:
    import torch  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import triton  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import triton.language as tl  # type: ignore[import-not-found,import-untyped,unused-ignore]
else:
    torch = lang.proxy_import('torch')
    triton = lang.proxy_import('triton')
    tl = lang.proxy_import('triton.language')


##


def _gdp_step_kernel(
        q_ptr,
        k_ptr,
        v_ptr,
        a_ptr,
        b_ptr,
        A_ptr,
        dt_ptr,
        s_in_ptr,
        out_ptr,
        s_out_ptr,
        sq_b,
        sq_t,
        sq_h,
        sk_b,
        sk_t,
        sk_h,
        sk_j,
        sv_b,
        sv_t,
        sv_h,
        sv_j,
        sa_b,
        sa_t,
        sb_b,
        sb_t,
        sb_h,
        sb_j,
        ss_b,
        ss_h,
        so_b,
        so_t,
        so_h,
        ss_out_t,
        H,
        T,
        NH: tl.constexpr,
        DK: tl.constexpr,
        DV: tl.constexpr,
        BLOCK_DV: tl.constexpr,
        ALL_STATES: tl.constexpr,
        EPS: tl.constexpr,
        QSCALE: tl.constexpr,
        BETA_SCALE: tl.constexpr,
):
    pid = tl.program_id(0)  # b * H + h
    pid_v = tl.program_id(1)
    bidx = pid // H
    h = pid % H
    rk = tl.arange(0, DK)
    rv = pid_v * BLOCK_DV + tl.arange(0, BLOCK_DV)

    s_off = bidx * ss_b + h * ss_h + rk[:, None] * DV + rv[None, :]
    S = tl.load(s_in_ptr + s_off)  # [DK, BLOCK_DV] float32 in registers
    A_h = tl.load(A_ptr + h).to(tl.float32)
    dt_h = tl.load(dt_ptr + h).to(tl.float32)

    q_p = q_ptr + bidx * sq_b + h * sq_h + rk
    k_p = k_ptr + bidx * sk_b + h * sk_h + rk
    v_p = v_ptr + bidx * sv_b + h * sv_h + rv
    a_p = a_ptr + bidx * sa_b + h
    b_p = b_ptr + bidx * sb_b + h * sb_h
    o_p = out_ptr + bidx * so_b + h * so_h + rv
    st_p = s_out_ptr + s_off

    for _ in range(T):
        a_t = tl.load(a_p).to(tl.float32)
        xg = a_t + dt_h
        sp = tl.where(xg > 20.0, xg, tl.log(1.0 + tl.exp(tl.minimum(xg, 20.0))))
        S = S * tl.exp(A_h * sp)

        for j in tl.static_range(0, NH):
            kv = tl.load(k_p + j * sk_j).to(tl.float32)
            kn = kv * tl.rsqrt(tl.sum(kv * kv, 0) + EPS)
            vt = tl.load(v_p + j * sv_j).to(tl.float32)
            bt = tl.load(b_p + j * sb_j).to(tl.float32)
            beta = tl.sigmoid(bt) * BETA_SCALE
            mem = tl.sum(S * kn[:, None], 0)
            delta = (vt - mem) * beta
            S = S + kn[:, None] * delta[None, :]

        qv = tl.load(q_p).to(tl.float32)
        qn = qv * tl.rsqrt(tl.sum(qv * qv, 0) + EPS) * QSCALE
        o = tl.sum(S * qn[:, None], 0)
        tl.store(o_p, o)
        if ALL_STATES:
            tl.store(st_p, S)
            st_p += ss_out_t

        q_p += sq_t
        k_p += sk_t
        v_p += sv_t
        a_p += sa_t
        b_p += sb_t
        o_p += so_t

    if not ALL_STATES:
        tl.store(st_p, S)


def gdp_step(
        q: torch.Tensor,
        k: torch.Tensor,
        v: torch.Tensor,
        a: torch.Tensor,
        b: torch.Tensor,
        A: torch.Tensor,
        dt_bias: torch.Tensor,
        state: torch.Tensor,
        all_states: bool,
        *,
        eps: float = 1e-6,
        beta_scale: float = 1.0,
        block_dv: int = 16,
        num_warps: int = 1,
) -> tuple[torch.Tensor, torch.Tensor]:
    """
    Fused Gated DeltaProduct step for any `T`:

      q:       [B, T, H, dk]
      k:       [B, T, H, nh, dk]
      v:       [B, T, H, nh, dv]
      a:       [B, T, H]
      b:       [B, T, H, nh]
      A:       [H] f32
      dt_bias: [H] f32
      state:   [B, H, dk, dv] f32
    """

    if not HAVE_TRITON:
        raise RuntimeError('triton is not installed')
    B, T, H, dk = q.shape
    nh = k.shape[3]
    dv = v.shape[4]
    if q.stride(-1) != 1:
        q = q.contiguous()
    if k.stride(-1) != 1:
        k = k.contiguous()
    if v.stride(-1) != 1:
        v = v.contiguous()
    a = a.contiguous()
    if b.stride(-1) != 1:
        b = b.contiguous()
    state = state.contiguous()
    out = torch.empty((B, T, H, dv), dtype=torch.float32, device=q.device)
    if all_states:
        s_out = torch.empty((T, B, H, dk, dv), dtype=torch.float32, device=q.device)
        ss_out_t = s_out.stride(0)
    else:
        s_out = torch.empty((B, H, dk, dv), dtype=torch.float32, device=q.device)
        ss_out_t = 0
    block_dv = min(block_dv, dv)
    if dv % block_dv:
        raise ValueError(f'dv={dv} is not a multiple of block_dv={block_dv}')
    grid = (B * H, dv // block_dv)
    ensure_mistral_kernels()
    _gdp_jit[grid](
        q,
        k,
        v,
        a,
        b,
        A,
        dt_bias,
        state,
        out,
        s_out,
        q.stride(0),
        q.stride(1),
        q.stride(2),
        k.stride(0),
        k.stride(1),
        k.stride(2),
        k.stride(3),
        v.stride(0),
        v.stride(1),
        v.stride(2),
        v.stride(3),
        a.stride(0),
        a.stride(1),
        b.stride(0),
        b.stride(1),
        b.stride(2),
        b.stride(3),
        state.stride(0),
        state.stride(1),
        out.stride(0),
        out.stride(1),
        out.stride(2),
        ss_out_t,
        H,
        T,
        NH=nh,
        DK=dk,
        DV=dv,
        BLOCK_DV=block_dv,
        ALL_STATES=all_states,
        EPS=eps,
        QSCALE=dk**-0.5,
        BETA_SCALE=float(beta_scale),
        num_warps=num_warps,
    )
    return out, s_out


def _dsa_scores_decode_kernel(
        iq_ptr,
        ik_ptr,
        iw_ptr,
        qpos_ptr,
        out_ptr,
        T,
        L,
        stride_ih,
        stride_it,
        stride_kl,
        stride_wt,
        stride_wh,
        stride_ot,
        SCALE: tl.constexpr,
        IH: tl.constexpr,
        D: tl.constexpr,
        BN: tl.constexpr,
):
    """Fused Lightning Indexer token scoring for decode/verify (`T < 16`, `B = 1`)."""

    pid_n = tl.program_id(0)
    t = tl.program_id(1)
    rn = pid_n * BN + tl.arange(0, BN)
    mn = rn < L

    qpos = tl.load(qpos_ptr + t)
    if pid_n * BN > qpos:
        tl.store(out_ptr + t * stride_ot + rn, -1e30, mask=mn)
        return

    rd = tl.arange(0, D)
    ik = tl.load(ik_ptr + rn[:, None] * stride_kl + rd[None, :], mask=mn[:, None], other=0.0).to(tl.float32)
    acc = tl.zeros((BN,), dtype=tl.float32)
    for h in tl.static_range(0, IH):
        iq = tl.load(iq_ptr + h * stride_ih + t * stride_it + rd).to(tl.float32)
        wt = tl.load(iw_ptr + t * stride_wt + h * stride_wh).to(tl.float32)
        dot = tl.sum(ik * iq[None, :], 1)
        acc += tl.maximum(dot, 0.0) * wt
    acc = acc * SCALE
    out = tl.where(rn <= qpos, acc, -1e30)
    tl.store(out_ptr + t * stride_ot + rn, out, mask=mn)


def _dsa_scores_prefill_kernel(
        iq_ptr,
        ik_ptr,
        iw_ptr,
        qpos_ptr,
        out_ptr,
        T,
        L,
        stride_ih,
        stride_it,
        stride_kl,
        stride_wt,
        stride_wh,
        stride_ot,
        SCALE: tl.constexpr,
        IH: tl.constexpr,
        D: tl.constexpr,
        BM: tl.constexpr,
        BN: tl.constexpr,
        IEEE: tl.constexpr,
):
    """Fused Tensor-Core Lightning Indexer token scoring for prefill (`T >= 16`, `B = 1`)."""

    pid_m = tl.program_id(0)
    pid_n = tl.program_id(1)
    rm = pid_m * BM + tl.arange(0, BM)
    rn = pid_n * BN + tl.arange(0, BN)
    mm = rm < T
    mn = rn < L

    qpos = tl.load(qpos_ptr + rm, mask=mm, other=-1)
    if pid_n * BN > tl.max(qpos, 0):
        tl.store(out_ptr + rm[:, None] * stride_ot + rn[None, :], -1e30, mask=mm[:, None] & mn[None, :])
        return

    rd = tl.arange(0, D)
    ik = tl.load(ik_ptr + rn[:, None] * stride_kl + rd[None, :], mask=mn[:, None], other=0.0)
    ik_t = tl.trans(ik.to(tl.float32) if IEEE else ik)

    acc = tl.zeros((BM, BN), dtype=tl.float32)
    for h in tl.static_range(0, IH):
        iq = tl.load(iq_ptr + h * stride_ih + rm[:, None] * stride_it + rd[None, :], mask=mm[:, None], other=0.0)
        wt = tl.load(iw_ptr + rm * stride_wt + h * stride_wh, mask=mm, other=0.0).to(tl.float32)
        if IEEE:
            dot = tl.dot(iq.to(tl.float32), ik_t, input_precision='ieee', out_dtype=tl.float32)
        else:
            dot = tl.dot(iq.to(ik_t.dtype), ik_t, out_dtype=tl.float32)
        acc += tl.maximum(dot, 0.0) * wt[:, None]

    acc = acc * SCALE
    valid = rn[None, :] <= qpos[:, None]
    out = tl.where(valid, acc, -1e30)
    tl.store(out_ptr + rm[:, None] * stride_ot + rn[None, :], out, mask=mm[:, None] & mn[None, :])


def dsa_scores(
        iq: torch.Tensor,
        ik: torch.Tensor,
        iw: torch.Tensor,
        qpos: torch.Tensor,
        scale: float = 1.0,
) -> torch.Tensor:
    """`MistralOps.dsa_scores` on CUDA for `B == 1`, `ik.shape[1] == 1`, power-of-2 `D >= 16`."""

    if not HAVE_TRITON:
        raise RuntimeError('triton is not installed')
    ensure_mistral_kernels()

    _, IH, T, D = iq.shape
    L = ik.shape[2]
    iq_c = iq if iq.stride(3) == 1 else iq.contiguous()
    ik_c = ik if ik.stride(3) == 1 else ik.contiguous()
    iw_c = iw if iw.stride(2) == 1 else iw.contiguous()
    qp_c = qpos.contiguous()
    out = torch.empty((1, T, L), dtype=torch.float32, device=iq.device)
    if L == 0:
        return out

    if T < 16:
        bn = 64
        _dsa_scores_decode_jit[(triton.cdiv(L, bn), T)](
            iq_c,
            ik_c,
            iw_c,
            qp_c,
            out,
            T,
            L,
            iq_c.stride(1),
            iq_c.stride(2),
            ik_c.stride(2),
            iw_c.stride(1),
            iw_c.stride(2),
            out.stride(1),
            SCALE=float(scale),
            IH=IH,
            D=D,
            BN=bn,
            num_warps=4,
        )
    else:
        bm = 32 if T <= 32 else 64
        bn = 64
        _dsa_scores_prefill_jit[(triton.cdiv(T, bm), triton.cdiv(L, bn))](
            iq_c,
            ik_c,
            iw_c,
            qp_c,
            out,
            T,
            L,
            iq_c.stride(1),
            iq_c.stride(2),
            ik_c.stride(2),
            iw_c.stride(1),
            iw_c.stride(2),
            out.stride(1),
            SCALE=float(scale),
            IH=IH,
            D=D,
            BM=bm,
            BN=bn,
            IEEE=(iq_c.dtype == torch.float32),
            num_warps=4,
        )
    return out


def _clamped_sq_relu_kernel(
        x_ptr,
        y_ptr,
        n_elements,
        CLAMP: tl.constexpr,
        INV_CLAMP: tl.constexpr,
        USE_CLAMP: tl.constexpr,
        BLOCK: tl.constexpr,
):
    """Fused 1-pass `(clamp * tanh(relu(x) / clamp))^2` in FP32 registers with zero intermediate buffers."""

    pid = tl.program_id(0)
    offs = pid * BLOCK + tl.arange(0, BLOCK)
    mask = offs < n_elements
    x = tl.load(x_ptr + offs, mask=mask, other=0.0).to(tl.float32)
    pos = tl.maximum(x, 0.0)
    if USE_CLAMP:
        z = pos * INV_CLAMP
        # For z >= 0, exp(-2z) is bounded in (0, 1] with zero overflow, and (1 - e) / (1 + e) == tanh(z).
        e = tl.exp(-2.0 * z)
        pos = ((1.0 - e) / (1.0 + e)) * CLAMP
    y = pos * pos
    tl.store(y_ptr + offs, y, mask=mask)


def clamped_sq_relu(x: torch.Tensor, clamp: float) -> torch.Tensor:
    """Single-pass fused Triton `clamped_squared_relu` on CUDA (avoids FP32 activation bloat in MoE prefill)."""

    if not HAVE_TRITON:
        raise RuntimeError('triton is not installed')
    ensure_mistral_kernels()
    xc = x if x.is_contiguous() else x.contiguous()
    n = xc.numel()
    out = torch.empty_like(xc)
    if n == 0:
        return out
    block = 1024
    use_clamp = clamp > 0.0
    _clamped_sq_relu_jit[(triton.cdiv(n, block),)](
        xc,
        out,
        n,
        CLAMP=float(clamp) if use_clamp else 1.0,
        INV_CLAMP=(1.0 / float(clamp)) if use_clamp else 1.0,
        USE_CLAMP=use_clamp,
        BLOCK=block,
        num_warps=4,
    )
    return out


##


_gdp_jit: ta.Any = None
_dsa_scores_decode_jit: ta.Any = None
_dsa_scores_prefill_jit: ta.Any = None
_clamped_sq_relu_jit: ta.Any = None


def ensure_mistral_kernels() -> None:
    """JIT-compile the Mistral Triton kernels once."""

    global _gdp_jit, _dsa_scores_decode_jit, _dsa_scores_prefill_jit, _clamped_sq_relu_jit

    if _gdp_jit is not None:
        return

    g = globals()
    g['triton'] = importlib.import_module('triton')
    g['tl'] = importlib.import_module('triton.language')

    _gdp_jit = triton.jit(
        _gdp_step_kernel,
        do_not_specialize_on_alignment=['sq_b', 'sk_b', 'sv_b', 'sa_b', 'sb_b', 'so_b', 'T'],
    )
    _dsa_scores_decode_jit = triton.jit(
        _dsa_scores_decode_kernel,
        do_not_specialize=['T', 'L', 'stride_ih', 'stride_it', 'stride_kl', 'stride_wt', 'stride_wh', 'stride_ot'],
    )
    _dsa_scores_prefill_jit = triton.jit(
        _dsa_scores_prefill_kernel,
        do_not_specialize=['T', 'L', 'stride_ih', 'stride_it', 'stride_kl', 'stride_wt', 'stride_wh', 'stride_ot'],
    )
    _clamped_sq_relu_jit = triton.jit(
        _clamped_sq_relu_kernel,
        do_not_specialize=['n_elements'],
    )
