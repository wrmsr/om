# ruff: noqa: N803 N806
import typing as ta

from ...ops.base import Array
from ...ops.base import Ops
from ...ops.base import Weight
from .config import DFlashConfig


##


class DFlashSpan(ta.NamedTuple):
    """
    A layer's past context slice attended by a draft block: keys and values `[1, KV, L, D]` and the active range
    `lo <= index < hi` (0-d int arrays), with `ar = arange(L)`. Plain NamedTuple so captured/compiled steps build it
    without graph breaks.
    """

    k: Array
    v: Array
    lo: Array
    hi: Array
    ar: Array


class DFlashGroupedConv:
    """
    Two-tap grouped dynamic causal convolution wrapping a DFlash-2 sublayer (attention or MLP). From the normalized
    sublayer input `u [T, H]`, projects per-group dynamic deltas added to the static `base_kernel [2, 2, H]` to form
    both the pre-sublayer (`side 0`) and post-sublayer (`side 1`) two-tap causal kernels:

        conv(x, k)_t = k[t, 0] * x[t] + k[t, 1] * x[t - 1]     (with x[-1] = 0)
    """

    def __init__(
            self,
            *,
            base_kernel: Array,
            kernel_proj: Weight,
            group_size: int,
    ) -> None:
        super().__init__()

        self._base = base_kernel  # [2, 2, H] float32
        self._proj = kernel_proj  # [2 * 2 * (H // group_size), H]
        self._group = group_size

    def kernels(self, ops: Ops, u: Array) -> tuple[Array, Array]:
        """u [T, H] -> (k_pre [T, 2, H], k_post [T, 2, H]) in float32."""

        T, H = u.shape
        G = H // self._group
        delta = ops.reshape(ops.f32(ops.linear(u, self._proj)), (T, 2, 2, G))
        delta = ops.repeat(delta, self._group, -1)
        k = self._base[None] + delta
        return k[:, 0], k[:, 1]

    @staticmethod
    def apply(ops: Ops, x: Array, k: Array, out_dtype: ta.Any) -> Array:
        """Apply two-tap causal kernel `k [T, 2, H]` (float32) to `x [T, H]` with zero left-padding."""

        T, H = x.shape
        f32 = ops.dtype('f32')
        xf = ops.f32(x)
        x_prev = ops.concat([ops.zeros((1, H), f32), xf[:-1]], 0)
        return ops.cast(k[:, 0] * xf + k[:, 1] * x_prev, out_dtype)


class DFlashLayer:
    """
    One layer of a DFlash / DFlash-2 block drafter:
      - Context injection: projects target context features `ctx [T, H]` through the layer's own `k_proj`/`v_proj` +
        `k_norm` + RoPE to build cached past keys/values (shared weights with block self-attention).
      - Block forward: pre-norm -> optional `attention_conv` (pre) -> non-causal GQA over `[ctx_kv, block_kv]` ->
        `o_proj` -> optional `attention_conv` (post) -> float32 residual -> pre-norm -> optional `mlp_conv` (pre) ->
        SwiGLU MLP -> optional `mlp_conv` (post) -> float32 residual.
    """

    def __init__(
            self,
            *,
            cfg: DFlashConfig,
            window: int | None,
            attn_norm: Array,
            mlp_norm: Array,
            q_norm: Array,
            k_norm: Array,
            wq: Weight,
            wkv: Weight | None,
            wk: Weight | None,
            wv: Weight | None,
            wo: Weight,
            w_gate_up: Weight | None,
            w_gate: Weight | None,
            w_up: Weight | None,
            w_down: Weight,
            attn_conv: DFlashGroupedConv | None,
            mlp_conv: DFlashGroupedConv | None,
            dtype: ta.Any,
    ) -> None:
        super().__init__()

        self._cfg = cfg
        self.window = window
        self._attn_norm = attn_norm
        self._mlp_norm = mlp_norm
        self._q_norm = q_norm
        self._k_norm = k_norm
        self._wq = wq
        self._wkv = wkv
        self._wk = wk
        self._wv = wv
        self._wo = wo
        self._w_gate_up = w_gate_up
        self._w_gate = w_gate
        self._w_up = w_up
        self._w_down = w_down
        self._attn_conv = attn_conv
        self._mlp_conv = mlp_conv
        self._dtype = dtype
        self._scale = cfg.head_dim ** -0.5

    def _kv_proj(self, ops: Ops, x: Array) -> tuple[Array, Array]:
        c = self._cfg
        nkv = c.num_key_value_heads * c.head_dim
        if self._wkv is not None:
            k, v = ops.split(ops.linear(x, self._wkv), [nkv, nkv], -1)
            return k, v
        return ops.linear(x, self._wk), ops.linear(x, self._wv)

    def context(
            self,
            ops: Ops,
            ctx: Array,
            cos: Array,
            sin: Array,
    ) -> tuple[Array, Array]:
        """Project target context `ctx [T, H]` at positions with rotary tables `cos, sin [T, D]` -> `(k, v)`."""

        c = self._cfg
        T = ctx.shape[0]
        KV = c.num_key_value_heads
        D = c.head_dim

        k, v = self._kv_proj(ops, ctx)
        k = ops.transpose(ops.reshape(k, (1, T, KV, D)), (0, 2, 1, 3))
        v = ops.transpose(ops.reshape(v, (1, T, KV, D)), (0, 2, 1, 3))
        k = ops.cast(ops.rope_with(ops.rms_norm(ops.f32(k), self._k_norm, c.rms_norm_eps), cos, sin), self._dtype)
        return k, ops.cast(v, self._dtype)

    def __call__(
            self,
            ops: Ops,
            h: Array,
            cos: Array,
            sin: Array,
            span: DFlashSpan,
    ) -> Array:
        """Advance block residual `h [T, H]` float32 by one DFlash layer over past context `span`."""

        c = self._cfg
        T = h.shape[0]
        H = c.num_attention_heads
        KV = c.num_key_value_heads
        D = c.head_dim
        eps = c.rms_norm_eps
        dtype = self._dtype
        f32 = ops.dtype('f32')

        # Attention sublayer
        u = ops.cast(ops.rms_norm(h, self._attn_norm, eps), dtype)
        if self._attn_conv is not None:
            k_pre, k_post = self._attn_conv.kernels(ops, u)
            u_in = DFlashGroupedConv.apply(ops, u, k_pre, dtype)
        else:
            k_post = None
            u_in = u

        q = ops.transpose(ops.reshape(ops.linear(u_in, self._wq), (1, T, H, D)), (0, 2, 1, 3))
        kb, vb = self._kv_proj(ops, u_in)
        kb = ops.transpose(ops.reshape(kb, (1, T, KV, D)), (0, 2, 1, 3))
        vb = ops.transpose(ops.reshape(vb, (1, T, KV, D)), (0, 2, 1, 3))

        q = ops.cast(ops.rope_with(ops.rms_norm(ops.f32(q), self._q_norm, eps), cos, sin), dtype)
        kb = ops.cast(ops.rope_with(ops.rms_norm(ops.f32(kb), self._k_norm, eps), cos, sin), dtype)

        a = ops.sdpa_merge(
            [
                ops.sdpa_span_partials(q, span.k, span.v, span.lo, span.hi, span.ar, self._scale),
                ops.sdpa_partials(q, kb, vb, self._scale),
            ],
            None,
            dtype,
        )
        a = ops.reshape(ops.transpose(a, (0, 2, 1, 3)), (T, H * D))
        ao = ops.linear(a, self._wo)
        if k_post is not None:
            h = h + DFlashGroupedConv.apply(ops, ao, k_post, f32)
        else:
            h = h + ops.f32(ao)

        # MLP sublayer
        m = ops.cast(ops.rms_norm(h, self._mlp_norm, eps), dtype)
        if self._mlp_conv is not None:
            mk_pre, mk_post = self._mlp_conv.kernels(ops, m)
            m_in = DFlashGroupedConv.apply(ops, m, mk_pre, dtype)
        else:
            mk_post = None
            m_in = m

        if self._w_gate_up is not None:
            g, up = ops.split(ops.linear(m_in, self._w_gate_up), [c.intermediate_size, c.intermediate_size], -1)
        else:
            g = ops.linear(m_in, self._w_gate)
            up = ops.linear(m_in, self._w_up)
        mo = ops.linear(ops.cast(ops.silu(ops.f32(g)) * ops.f32(up), dtype), self._w_down)
        if mk_post is not None:
            return h + DFlashGroupedConv.apply(ops, mo, mk_post, f32)
        return h + ops.f32(mo)
