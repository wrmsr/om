# ruff: noqa: N803 N806
import math
import typing as ta

from ....core.kvspans import RunningKvStateLayout
from ....core.kvspans import SlidingKvStateLayout
from ....core.kvstates import KvStateLayout
from ....core.kvstates import extend_kv
from ....core.mixing import Mixer
from ....core.mixing import StateLayout
from ....core.mixing import StepContext
from ....ops.base import Array
from ....ops.base import Ops
from ....ops.base import Weight
from .config import MuseConfig
from .residual import unit_rms_norm


##


class MuseAttention(Mixer):
    """
    Muse Glimmer grouped-query attention: weightless Q/K RMSNorm with `qk_scale_factor` on queries, optional NeoX RoPE
    (local layers only; global layers are NoPE), either full causal KV or sliding-window KV (`RunningKvStateLayout` on
    in-place backends, `SlidingKvStateLayout` otherwise), and an elementwise sigmoid gate on the attention output
    before `o_proj`.
    """

    WINDOW_ROOM_MIN: ta.ClassVar[int] = 16

    def __init__(
            self,
            cfg: MuseConfig,
            p: ta.Mapping[str, Weight],
            *,
            window: int | None,
            use_rope: bool,
            in_place: bool,
    ) -> None:
        super().__init__()

        self._cfg = cfg
        self._window = window
        self._use_rope = use_rope
        self._in_place = in_place and window is not None
        self._scale = 1.0 / math.sqrt(cfg.head_dim)
        self._qk_scale = cfg.qk_scale_factor

        if window is None:
            self._state: StateLayout = KvStateLayout(
                num_kv_heads=cfg.num_key_value_heads,
                head_dim=cfg.head_dim,
            )
        elif in_place:
            self._state = RunningKvStateLayout(
                num_kv_heads=cfg.num_key_value_heads,
                head_dim=cfg.head_dim,
                window=window,
                room=max(window - 1, self.WINDOW_ROOM_MIN),
            )
        else:
            self._state = SlidingKvStateLayout(
                num_kv_heads=cfg.num_key_value_heads,
                head_dim=cfg.head_dim,
                window=window,
            )

        self._wqkvg = p.get('qkvg_proj')
        self._wq = p.get('q_proj')
        self._wk = p.get('k_proj')
        self._wv = p.get('v_proj')
        self._wgate = p.get('gate_proj')
        self._wo = p['o_proj']

    @property
    def state(self) -> StateLayout:
        return self._state

    def _project(self, ops: Ops, x: Array) -> tuple[Array, Array, Array, Array]:
        c = self._cfg
        if self._wqkvg is not None:
            nq = c.num_attention_heads * c.head_dim
            nkv = c.num_key_value_heads * c.head_dim
            q, k, v, gate = ops.split(ops.linear(x, self._wqkvg), [nq, nkv, nkv, nq], -1)
            return q, k, v, gate

        return (
            ops.linear(x, self._wq),
            ops.linear(x, self._wk),
            ops.linear(x, self._wv),
            ops.linear(x, self._wgate),
        )

    def _heads(self, ops: Ops, x: Array) -> tuple[Array, Array, Array, Array]:
        """Project and apply weightless Q/K RMSNorm + query scale (before RoPE)."""

        c = self._cfg
        B, T, _ = x.shape
        H = c.num_attention_heads
        KV = c.num_key_value_heads
        D = c.head_dim

        q, k, v, gate = self._project(ops, x)
        q = ops.transpose(ops.reshape(q, (B, T, H, D)), (0, 2, 1, 3))
        k = ops.transpose(ops.reshape(k, (B, T, KV, D)), (0, 2, 1, 3))
        v = ops.transpose(ops.reshape(v, (B, T, KV, D)), (0, 2, 1, 3))

        q = ops.cast(ops.f32(unit_rms_norm(ops, q, c.rms_norm_eps)) * self._qk_scale, q.dtype)
        k = unit_rms_norm(ops, k, c.rms_norm_eps)
        return q, k, v, gate

    def _out(self, ops: Ops, o: Array, gate: Array) -> Array:
        B, H, T, D = o.shape
        o = ops.reshape(ops.transpose(o, (0, 2, 1, 3)), (B, T, H * D))
        o = o * ops.cast(ops.sigmoid(ops.f32(gate)), o.dtype)
        return ops.linear(o, self._wo)

    def __call__(
            self,
            ops: Ops,
            x: Array,
            pos: int,
            state: tuple[Array, ...] | None,
    ) -> tuple[Array, tuple[Array, ...]]:
        c = self._cfg
        q, k, v, gate = self._heads(ops, x)
        if self._use_rope:
            q = ops.rope(q, pos, c.head_dim, c.rope_theta)
            k = ops.rope(k, pos, c.head_dim, c.rope_theta)

        if self._window is None:
            state, seen, past = extend_kv(ops, state, pos, k, v)
            o = ops.sdpa_state(q, seen, self._scale, past)
            return self._out(ops, o, gate), state

        T = k.shape[2]
        kept = self._window - 1
        kv_prev = None if state is None else (tuple(state[:-1]) if self._in_place else state)
        if kv_prev is None:
            past = 0
            seen = ops.kv_new(k, v)
        else:
            kv_prev = ops.kv_adapt(kv_prev)
            past = ops.kv_len(kv_prev)
            seen = ops.kv_concat(kv_prev, k, v)
        if past != min(pos, kept):
            raise ValueError(f'a sliding window of {past} positions at position {pos}')

        kd, vd = ops.kv_dense(seen, q.dtype)
        o = ops.sdpa_window_causal(q, kd, vd, self._scale, past, self._window)
        n_seen = past + T
        next_kv = ops.kv_range(seen, n_seen - min(n_seen, kept), n_seen)
        next_state = (*next_kv, ops.scalar(0)) if self._in_place else next_kv
        return self._out(ops, o, gate), next_state

    def step(
            self,
            ops: Ops,
            x: Array,
            ctx: StepContext,
            state: tuple[Array, ...],
    ) -> tuple[Array, tuple[Array, ...]]:
        q, k, v, gate = self._heads(ops, x)
        if self._use_rope:
            q = ops.rope_with(q, ctx.cos, ctx.sin)
            k = ops.rope_with(k, ctx.cos, ctx.sin)

        if self._window is None:
            state = ops.kv_write_tokens(state, ctx.pos, k, v)
            if ctx.bucket and ctx.bucket < ops.kv_len(state):
                o = ops.sdpa_static_state(
                    q,
                    ops.kv_window(state, ctx.bucket),
                    ctx.pos,
                    ctx.ar[:ctx.bucket],
                    self._scale,
                )
            else:
                o = ops.sdpa_static_state(q, state, ctx.pos, ctx.ar, self._scale)
            return self._out(ops, o, gate), state

        T = k.shape[2]
        kept = self._window - 1
        if self._in_place:
            used = state[-1]
            kv = ops.kv_write_tokens(tuple(state[:-1]), used, k, v)
            o = ops.sdpa_window_at(q, kv, used - kept, kept + T, ctx.pos, scale=self._scale, window=self._window)
            return self._out(ops, o, gate), (*kv, used if ctx.all_states else used + T)

        seen = ops.kv_concat(state, k, v)
        kd, vd = ops.kv_dense(seen, q.dtype)
        o = ops.sdpa_window(q, kd, vd, ctx.pos, scale=self._scale, window=self._window)
        return self._out(ops, o, gate), (seen if ctx.all_states else ops.kv_range(seen, T, T + kept))
