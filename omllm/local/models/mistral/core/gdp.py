# ruff: noqa: N803 N806 N812
"""
Mistral 5 Gated DeltaProduct (GDP) linear-attention mixer:

  1. Project `q` [H*dk], `k` [H*nh*dk], `v` [H*nh*dv] (fused `wqkv` when provided), run causal depthwise `conv1d`
     (K=4) + `SiLU` over `[q | k | v]` (one concatenated conv history `[B, conv_dim, K-1]`).
  2. Project `a` [H], `b` [H*nh], `og` [H*dv] (fused `w_abg` when provided).
  3. Run the `nh`-step Gated DeltaProduct recurrence via `MistralOps.gdp_step` (fused register-resident Triton kernel
     on CUDA for decode, verify, and prefill):
       g = -exp(A_log) * softplus(a + dt_bias)
       S = S * exp(g)
       for j in 0..nh-1:
           beta_j = sigmoid(b_j)
           k_j    = l2_norm(k_j)
           S      = S + k_j @ (beta_j * (v_j - k_j^T S))^T
       y = (l2_norm(q) * dk**-0.5)^T S
  4. Mamba-2 gated per-head RMSNorm: `wo(rms_norm(y * silu(og), o_norm.reshape(H, dv)))`.
"""
import typing as ta

from ....core.mixing import Mixer
from ....core.mixing import StateLayout
from ....core.mixing import StepContext
from ....ops.base import Array
from ....ops.base import Ops
from ....ops.base import Weight
from ..ops.backends import mistral_ops
from .config import Mistral5Config


##


class GdpStateLayout(StateLayout):
    """Fixed-size GDP recurrent state: `(conv_hist [B, conv_dim, K-1] f32, S [B, H, dk, dv] f32)`."""

    def __init__(
            self,
            *,
            conv_dim: int,
            conv_kernel: int,
            num_heads: int,
            qk_head_dim: int,
            v_head_dim: int,
    ) -> None:
        super().__init__()

        self._conv_dim = conv_dim
        self._conv_kernel = conv_kernel
        self._num_heads = num_heads
        self._qk_head_dim = qk_head_dim
        self._v_head_dim = v_head_dim

    def arity(self, ops: Ops) -> int:
        return 2

    def empty(self, ops: Ops, dtype: ta.Any) -> tuple[Array, ...]:
        f32 = ops.dtype('f32')
        return (
            ops.zeros((1, self._conv_dim, self._conv_kernel - 1), f32),
            ops.zeros((1, self._num_heads, self._qk_head_dim, self._v_head_dim), f32),
        )

    def adapt(self, ops: Ops, state: tuple[Array, ...], dtype: ta.Any) -> tuple[Array, ...]:
        return state

    def pad(self, ops: Ops, state: tuple[Array, ...], capacity: int) -> tuple[Array, ...]:
        return tuple(ops.copy(a) for a in state)

    def export(self, ops: Ops, state: tuple[Array, ...], seq_len: int) -> tuple[Array, ...]:
        return tuple(ops.copy(a) for a in state)

    def commit(self, ops: Ops, state: tuple[Array, ...], n: Array, stacked: bool) -> tuple[Array, ...]:
        if not stacked:
            return state
        idx = n - 1
        return tuple(ops.select_at(a, idx) for a in state)

    def commit_into(
            self,
            ops: Ops,
            state: tuple[Array, ...],
            dst: tuple[Array, ...],
            n: Array,
            stacked: bool,
    ) -> tuple[Array, ...]:
        if not stacked:
            return state
        idx = n - 1
        return tuple(ops.select_at_into(d, a, idx) for d, a in zip(dst, state))

    def capacity(self, ops: Ops, state: tuple[Array, ...]) -> int | None:
        return None


class GatedDeltaProduct(Mixer):
    """Mistral 5 Gated DeltaProduct linear-attention mixer."""

    def __init__(
            self,
            cfg: Mistral5Config,
            *,
            wqkv: Weight | None,
            wq: Weight | None,
            wk: Weight | None,
            wv: Weight | None,
            w_abg: Weight | None,
            w_decay: Weight | None,
            w_beta: Weight | None,
            wo_gate: Weight | None,
            conv_w: Array,
            A: Array,
            dt_bias: Array,
            o_norm_w: Array,
            wo: Weight,
    ) -> None:
        super().__init__()

        self._cfg = cfg
        self._H = cfg.gdp_qk_heads
        self._dk = cfg.gdp_qk_head_dim
        self._dv = cfg.gdp_v_head_dim
        self._nh = cfg.gdp_num_householder
        self._K = cfg.gdp_conv_kernel
        self._q_dim = self._H * self._dk
        self._k_dim = self._H * self._nh * self._dk
        self._v_dim = self._H * self._nh * self._dv
        self._conv_dim = self._q_dim + self._k_dim + self._v_dim
        self._out_dim = self._H * self._dv

        self._state = GdpStateLayout(
            conv_dim=self._conv_dim,
            conv_kernel=self._K,
            num_heads=self._H,
            qk_head_dim=self._dk,
            v_head_dim=self._dv,
        )

        self._wqkv = wqkv
        self._wq = wq
        self._wk = wk
        self._wv = wv
        self._w_abg = w_abg
        self._w_decay = w_decay
        self._w_beta = w_beta
        self._wo_gate = wo_gate
        self._conv_w = conv_w  # [conv_dim, K] float32
        self._A = A  # [H] float32 == -exp(A_log)
        self._dt_bias = dt_bias  # [H] float32
        self._o_norm_w = o_norm_w  # [H, dv] float32
        self._wo = wo

    @property
    def state(self) -> StateLayout:
        return self._state

    def __call__(
            self,
            ops: Ops,
            x: Array,
            pos: int,
            state: tuple[Array, ...] | None,
    ) -> tuple[Array, tuple[Array, ...]]:
        return self._mix(ops, x, state, False)

    def step(
            self,
            ops: Ops,
            x: Array,
            ctx: StepContext,
            state: tuple[Array, ...],
    ) -> tuple[Array, tuple[Array, ...]]:
        return self._mix(ops, x, state, ctx.all_states)

    def _mix(
            self,
            ops: Ops,
            x: Array,
            state: tuple[Array, ...] | None,
            all_states: bool,
    ) -> tuple[Array, tuple[Array, ...]]:
        B, T, _ = x.shape
        H = self._H
        dk = self._dk
        dv = self._dv
        nh = self._nh
        K = self._K
        f32 = ops.dtype('f32')

        if self._wqkv is not None:
            qkv = ops.f32(ops.linear(x, self._wqkv))
        else:
            qkv = ops.concat([
                ops.f32(ops.linear(x, self._wq)),
                ops.f32(ops.linear(x, self._wk)),
                ops.f32(ops.linear(x, self._wv)),
            ], -1)
        qkv = ops.transpose(qkv, (0, 2, 1))  # [B, conv_dim, T]

        if self._w_abg is not None:
            a, b, og = ops.split(
                ops.f32(ops.linear(x, self._w_abg)),
                [H, H * nh, self._out_dim],
                -1,
            )
        else:
            a = ops.f32(ops.linear(x, self._w_decay))
            b = ops.f32(ops.linear(x, self._w_beta))
            og = ops.f32(ops.linear(x, self._wo_gate))

        hist = state[0] if state is not None else ops.zeros((B, self._conv_dim, K - 1), f32)
        inp = ops.concat([hist, qkv], -1)
        conv = ops.transpose(ops.silu(ops.conv1d_causal(inp, self._conv_w)), (0, 2, 1))  # [B, T, conv_dim]
        q_raw, k_raw, v_raw = ops.split(conv, [self._q_dim, self._k_dim, self._v_dim], -1)

        if all_states:
            conv_state = ops.stack([inp[..., t + 1:t + K] for t in range(T)], 0)
        else:
            conv_state = ops.copy(inp[..., -(K - 1):])

        S = state[1] if state is not None else ops.zeros((B, H, dk, dv), f32)
        out, S = mistral_ops(ops).gdp_step(
            ops.reshape(q_raw, (B, T, H, dk)),
            ops.reshape(k_raw, (B, T, H, nh, dk)),
            ops.reshape(v_raw, (B, T, H, nh, dv)),
            a,
            ops.reshape(b, (B, T, H, nh)),
            self._A,
            self._dt_bias,
            S,
            all_states,
            eps=1e-6,
            beta_scale=1.0,
        )  # out: [B, T, H, dv] f32

        # Mamba-2 gated per-head RMSNorm (norm after gate: rms_norm(y * silu(og), o_norm_w)).
        yg = out * ops.silu(ops.reshape(og, (B, T, H, dv)))
        yo = ops.rms_norm(yg, self._o_norm_w, self._cfg.rms_eps)
        y = ops.linear(ops.cast(ops.reshape(yo, (B, T, self._out_dim)), x.dtype), self._wo)
        return y, (conv_state, S)
