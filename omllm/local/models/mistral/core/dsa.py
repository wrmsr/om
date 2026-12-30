# ruff: noqa: N803 N806
"""
Mistral 5 DeepSeek-style Sparse Attention (DSA) with NoPE MQA (16Q / 1KV, D=256) and a token-level Lightning Indexer
(`topk=2048`, `4` indexer heads of dim `128`).

Below the budget (`L <= topk`), every causal token fits in top-k, so DSA reduces identically to dense causal NoPE MQA
without running the indexer query path. Above the budget (`L > topk`), each query scores all causal positions via
`sum_h iw[t, h] * relu(iq[t, h] . ik[s])` and attends over its top-`topk` positions through `Ops.sdpa_gathered`
(supporting both BF16 and FP8 KV caches with zero dense dequantize).
"""
import math
import typing as ta

from ....core.kvstates import KvStateLayout
from ....core.kvstates import extend_kv
from ....core.mixing import Mixer
from ....core.mixing import StateLayout
from ....core.mixing import StepContext
from ....ops.base import Array
from ....ops.base import Ops
from ....ops.base import Weight
from ..ops.backends import mistral_ops
from .config import Mistral5Config


##


class DsaKvStateLayout(StateLayout):
    """KV state (`KvStateLayout`, BF16 or FP8) followed by the LayerNorm'd indexer keys `[B, 1, L, dsa_head_dim]`."""

    def __init__(self, kv: KvStateLayout, index_head_dim: int) -> None:
        super().__init__()

        self._kv = kv
        self._index_head_dim = index_head_dim

    def arity(self, ops: Ops) -> int:
        return self._kv.arity(ops) + 1

    def empty(self, ops: Ops, dtype: ta.Any) -> tuple[Array, ...]:
        return (
            *self._kv.empty(ops, dtype),
            ops.zeros((1, 1, 0, self._index_head_dim), dtype),
        )

    def adapt(self, ops: Ops, state: tuple[Array, ...], dtype: ta.Any) -> tuple[Array, ...]:
        return (*self._kv.adapt(ops, state[:-1], dtype), state[-1])

    @staticmethod
    def _pad_buf(ops: Ops, buf: Array, target: int) -> Array:
        n = buf.shape[2]
        if n < target:
            B, H, _, D = buf.shape
            return ops.concat([buf, ops.zeros((B, H, target - n, D), buf.dtype)], 2)
        if n > target:
            return ops.copy(buf[:, :, :target])
        return buf

    @staticmethod
    def _reserve_buf(ops: Ops, buf: Array, target: int, into: Array | None) -> Array:
        n = buf.shape[2]
        if (
                into is not None and
                into.shape[2] == target and
                into.dtype == buf.dtype and
                into.shape[:2] == buf.shape[:2] and
                into.shape[3:] == buf.shape[3:]
        ):
            if n:
                ops.assign(into[:, :, :n], buf)
            return into
        if n >= target:
            return buf
        B, H, _, D = buf.shape
        out = ops.zeros((B, H, target, D), buf.dtype)
        if n:
            ops.assign(out[:, :, :n], buf)
        return out

    def pad(self, ops: Ops, state: tuple[Array, ...], capacity: int) -> tuple[Array, ...]:
        return (
            *self._kv.pad(ops, state[:-1], capacity),
            self._pad_buf(ops, state[-1], capacity),
        )

    def reserve(
            self,
            ops: Ops,
            state: tuple[Array, ...],
            capacity: int,
            into: tuple[Array, ...] | None = None,
    ) -> tuple[Array, ...]:
        if not ops.kv_in_place:
            return state
        kv_into = None if into is None else tuple(into[:-1])
        k_into = None if into is None else into[-1]
        return (
            *self._kv.reserve(ops, state[:-1], capacity, kv_into),
            self._reserve_buf(ops, state[-1], capacity, k_into),
        )

    def export(self, ops: Ops, state: tuple[Array, ...], seq_len: int) -> tuple[Array, ...]:
        return (
            *self._kv.export(ops, state[:-1], seq_len),
            ops.copy(state[-1][:, :, :seq_len]),
        )

    def needs_commit(self) -> bool:
        return False

    def commit(self, ops: Ops, state: tuple[Array, ...], n: Array, stacked: bool) -> tuple[Array, ...]:
        return state

    def capacity(self, ops: Ops, state: tuple[Array, ...]) -> int | None:
        return self._kv.capacity(ops, state[:-1])


class DsaAttention(Mixer):
    """Mistral 5 NoPE MQA with DeepSeek-style token-level Lightning Indexer."""

    def __init__(
            self,
            cfg: Mistral5Config,
            *,
            wq: Weight,
            wk: Weight,
            wv: Weight,
            wo: Weight,
            q_input_norm_w: Array,
            q_input_norm_b: Array,
            idx_wq_b: Weight,
            idx_wk: Weight,
            k_norm_w: Array,
            k_norm_b: Array,
            idx_weights_proj: Weight,
            wqkv: Weight | None = None,
            topk: int | None = None,
            idx_heads: int | None = None,
            idx_head_dim: int | None = None,
            idx_norm_eps: float | None = None,
            idx_scale: float = 1.0,
    ) -> None:
        super().__init__()

        self._num_heads = cfg.num_heads
        self._num_kv_heads = cfg.num_kv_heads
        self._head_dim = cfg.head_dim
        self._scale = 1.0 / math.sqrt(cfg.head_dim)

        self._topk = cfg.dsa_topk if topk is None else topk
        self._idx_heads = cfg.dsa_heads if idx_heads is None else idx_heads
        self._idx_head_dim = cfg.dsa_head_dim if idx_head_dim is None else idx_head_dim
        self._idx_norm_eps = cfg.dsa_norm_eps if idx_norm_eps is None else idx_norm_eps
        self._idx_scale = idx_scale

        self._kv_state = KvStateLayout(num_kv_heads=cfg.num_kv_heads, head_dim=cfg.head_dim)
        self._state = DsaKvStateLayout(self._kv_state, self._idx_head_dim)

        self._wqkv = wqkv
        self._wq = wq
        self._wk = wk
        self._wv = wv
        self._wo = wo

        self._q_input_norm_w = q_input_norm_w
        self._q_input_norm_b = q_input_norm_b
        self._idx_wq_b = idx_wq_b
        self._idx_wk = idx_wk
        self._k_norm_w = k_norm_w
        self._k_norm_b = k_norm_b
        self._idx_weights_proj = idx_weights_proj

    @property
    def state(self) -> StateLayout:
        return self._state

    def _qkv(self, ops: Ops, x: Array) -> tuple[Array, Array, Array]:
        B, T, _ = x.shape
        H = self._num_heads
        KV = self._num_kv_heads
        D = self._head_dim
        if self._wqkv is not None:
            q, k, v = ops.split(ops.linear(x, self._wqkv), [H * D, KV * D, KV * D], -1)
        else:
            q = ops.linear(x, self._wq)
            k = ops.linear(x, self._wk)
            v = ops.linear(x, self._wv)
        q = ops.transpose(ops.reshape(q, (B, T, H, D)), (0, 2, 1, 3))
        k = ops.transpose(ops.reshape(k, (B, T, KV, D)), (0, 2, 1, 3))
        v = ops.transpose(ops.reshape(v, (B, T, KV, D)), (0, 2, 1, 3))
        return q, k, v

    def _index_key(self, ops: Ops, x: Array) -> Array:
        """LayerNorm'd indexer key `[B, 1, T, idx_head_dim]`."""

        B, T, _ = x.shape
        ik = ops.linear(x, self._idx_wk)
        ik = mistral_ops(ops).layer_norm(ik, self._k_norm_w, self._k_norm_b, self._idx_norm_eps)
        return ops.reshape(ik, (B, 1, T, self._idx_head_dim))

    def _index_qw(self, ops: Ops, x: Array) -> tuple[Array, Array]:
        """Indexer queries `[B, idx_heads, T, idx_head_dim]` and head weights `[B, T, idx_heads]`."""

        B, T, _ = x.shape
        mops = mistral_ops(ops)
        qn = mops.layer_norm(x, self._q_input_norm_w, self._q_input_norm_b, self._idx_norm_eps)
        iq = ops.linear(qn, self._idx_wq_b)
        iq = ops.transpose(ops.reshape(iq, (B, T, self._idx_heads, self._idx_head_dim)), (0, 2, 1, 3))
        iw = ops.linear(x, self._idx_weights_proj)
        return iq, iw

    def _out(self, ops: Ops, o: Array) -> Array:
        B, H, T, D = o.shape
        return ops.linear(ops.reshape(ops.transpose(o, (0, 2, 1, 3)), (B, T, H * D)), self._wo)

    def _gathered(
            self,
            ops: Ops,
            q: Array,
            iq: Array,
            ik: Array,
            iw: Array,
            qpos: Array,
            kv: ta.Any,
            ar: Array,
    ) -> Array:
        f32 = ops.dtype('f32')
        L = ik.shape[2]
        if q.shape[0] != 1:
            raise ValueError('gathered DSA attention requires batch size 1')
        scores = mistral_ops(ops).dsa_scores(iq, ik, iw, qpos, ar, scale=self._idx_scale)
        k_sel = min(self._topk, L)
        vals, idx = ops.topk(scores, k_sel)  # [1, T, k_sel]
        ok = ops.cast(vals[0] > -1e29, f32)  # [T, k_sel]
        return ops.sdpa_gathered(q, kv, idx[0], ok, self._scale)

    def __call__(
            self,
            ops: Ops,
            x: Array,
            pos: int,
            state: tuple[Array, ...] | None,
    ) -> tuple[Array, tuple[Array, ...]]:
        T = x.shape[1]
        q, k, v = self._qkv(ops, x)
        ik_new = self._index_key(ops, x)

        kv_state, kv, past = extend_kv(ops, None if state is None else tuple(state[:-1]), pos, k, v)
        if state is None:
            ik_state = ik_seen = ik_new
        else:
            prev_ik = state[-1]
            if ops.kv_in_place and prev_ik.shape[2] >= pos + T:
                ops.assign(prev_ik[:, :, pos:pos + T], ik_new)
                ik_state = prev_ik
                ik_seen = ik_state[:, :, :pos + T]
            else:
                if prev_ik.shape[2] > pos:
                    prev_ik = prev_ik[:, :, :pos]
                ik_state = ik_seen = ops.concat([prev_ik, ik_new], 2)

        L = past + T
        if L <= self._topk:
            o = ops.sdpa_state(q, kv, self._scale, past)
        else:
            iq, iw = self._index_qw(ops, x)
            ar = ops.arange(L)
            if x.shape[0] == 1 and (mistral_ops(ops).dsa_fused_gather or L > 32768):
                tile = max(16, min(T, 512, (1 << 24) // max(1, L)))
                parts = [
                    self._gathered(
                        ops,
                        q[:, :, a:min(a + tile, T)],
                        iq[:, :, a:min(a + tile, T)],
                        ik_seen,
                        iw[:, a:min(a + tile, T)],
                        ops.arange(min(a + tile, T) - a) + (past + a),
                        kv,
                        ar,
                    )
                    for a in range(0, T, tile)
                ]
                o = parts[0] if len(parts) == 1 else ops.concat(parts, 2)
            else:
                kd, vd = ops.kv_dense(kv, q.dtype)
                f32 = ops.dtype('f32')
                tile = max(64, min(T, 512))
                parts = []
                for a in range(0, T, tile):
                    b_end = min(a + tile, T)
                    qpos = ops.arange(b_end - a) + (past + a)
                    scores = mistral_ops(ops).dsa_scores(
                        iq[:, :, a:b_end],
                        ik_seen,
                        iw[:, a:b_end],
                        qpos,
                        ar,
                        scale=self._idx_scale,
                    )
                    vals, idx = ops.topk(scores, min(self._topk, L))
                    keep = ops.cast(ops.index_mask(idx, vals > -1e29, L), f32)
                    parts.append(ops.sdpa_masked(q[:, :, a:b_end], kd, vd, self._scale, keep))
                o = parts[0] if len(parts) == 1 else ops.concat(parts, 2)

        return self._out(ops, o), (*kv_state, ik_state)

    def step(
            self,
            ops: Ops,
            x: Array,
            ctx: StepContext,
            state: tuple[Array, ...],
    ) -> tuple[Array, tuple[Array, ...]]:
        T = x.shape[1]
        q, k, v = self._qkv(ops, x)
        ik_new = self._index_key(ops, x)

        kv = ops.kv_write_tokens(tuple(state[:-1]), ctx.pos, k, v)
        ik_buf = state[-1]
        for i in range(T):
            ik_buf = ops.kv_write(ik_buf, ctx.pos + i, ik_new[:, :, i:i + 1])

        cap = ik_buf.shape[2]
        eff_len = ctx.bucket if (ctx.bucket and ctx.bucket < cap) else cap
        if eff_len <= self._topk:
            if eff_len < cap:
                o = ops.sdpa_static_state(q, ops.kv_window(kv, eff_len), ctx.pos, ctx.ar[:eff_len], self._scale)
            else:
                o = ops.sdpa_static_state(q, kv, ctx.pos, ctx.ar, self._scale)
        else:
            iq, iw = self._index_qw(ops, x)
            qpos = ops.reshape(ctx.pos, (1,)) + ctx.ar[:T]
            ik_view = ik_buf[:, :, :eff_len] if eff_len < cap else ik_buf
            ar_view = ctx.ar[:eff_len] if eff_len < cap else ctx.ar
            o = self._gathered(ops, q, iq, ik_view, iw, qpos, kv, ar_view)

        return self._out(ops, o), (*kv, ik_buf)
