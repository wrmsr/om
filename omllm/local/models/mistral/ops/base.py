# ruff: noqa: N803 N806
"""
Mistral 5 / NemoChonk operations (`MistralOps`):

- `gdp_step`: Gated DeltaProduct recurrence with `num_householder` generalized Householder updates per token
  (composed reference on `Ops`, overridden by a single register-resident Triton kernel on CUDA).
- `dsa_scores`: DeepSeek-style Sparse Attention token-level Lightning Indexer scores
  `I_{t,s} = sum_h iw[t, h] * relu(iq[h, t] . ik[s]) * scale` masked to `-1e30` for `s > qpos[t]`.
"""
from ....ops.base import Array
from ....ops.base import OpsExtension


##


class MistralOps(OpsExtension):
    def l2_norm(self, x: Array, eps: float = 1e-6) -> Array:
        return x * self.ops.rsqrt(self.ops.sum(x * x, -1, keepdims=True) + eps)

    # Up to this many tokens the model calls `gdp_step` directly; backends with a Triton kernel raise it to handle
    # full prefill chunks too so prefill and decode are bitwise identical.
    gdp_fused_max_t: int = 1 << 30

    def gdp_step(
            self,
            q: Array,
            k: Array,
            v: Array,
            a: Array,
            b: Array,
            A: Array,
            dt_bias: Array,
            state: Array,
            all_states: bool,
            *,
            eps: float = 1e-6,
            beta_scale: float = 1.0,
    ) -> tuple[Array, Array]:
        """
        Gated DeltaProduct step over `T` tokens:

          q:       [B, T, H, dk]
          k:       [B, T, H, nh, dk]
          v:       [B, T, H, nh, dv]
          a:       [B, T, H]
          b:       [B, T, H, nh]
          A:       [H]          == -exp(A_log), float32
          dt_bias: [H]          float32
          state:   [B, H, dk, dv] float32

        Returns `(out [B, T, H, dv] f32, state)` where `state` is `[B, H, dk, dv]` or `[T, B, H, dk, dv]` when
        `all_states` is True.
        """

        ops = self.ops
        B, T, H, dk = q.shape
        nh = k.shape[3]
        qn = self.l2_norm(ops.f32(q), eps) * (dk**-0.5)
        kn = self.l2_norm(ops.f32(k), eps)
        vf = ops.f32(v)
        beta = ops.sigmoid(ops.f32(b))
        if beta_scale != 1.0:
            beta = beta * beta_scale
        g = A[None, None, :] * ops.softplus(ops.f32(a) + dt_bias[None, None, :])  # [B, T, H] <= 0

        S = ops.f32(state)
        outs: list[Array] = []
        states: list[Array] = []
        for t in range(T):
            S = S * ops.exp(g[:, t])[:, :, None, None]
            for j in range(nh):
                kj = kn[:, t, :, j]  # [B, H, dk]
                vj = vf[:, t, :, j]  # [B, H, dv]
                bj = beta[:, t, :, j]  # [B, H]
                mem = ops.sum(S * kj[..., None], -2)  # [B, H, dv]
                delta = (vj - mem) * bj[..., None]
                S = S + kj[..., None] * delta[..., None, :]
            qt = qn[:, t]  # [B, H, dk]
            outs.append(ops.sum(S * qt[..., None], -2))  # [B, H, dv]
            if all_states:
                states.append(S)

        out = ops.stack(outs, 1)  # [B, T, H, dv]
        if all_states:
            return out, ops.stack(states, 0)  # [T, B, H, dk, dv]
        return out, S

    dsa_fused_gather: bool = False

    def dsa_scores(
            self,
            iq: Array,
            ik: Array,
            iw: Array,
            qpos: Array,
            ar: Array,
            scale: float = 1.0,
    ) -> Array:
        """
        Lightning Indexer token scores `[B, T, L]` float32:

          iq:   [B, IH, T, D]
          ik:   [B, 1, L, D]
          iw:   [B, T, IH]
          qpos: [T] int positions of the queries
          ar:   [L] int `arange(L)`

        Computes `sum_h iw[b, t, h] * relu(iq[b, h, t] . ik[b, 0, s]) * scale`, masked to `-1e30` for `s > qpos[t]`.
        """

        ops = self.ops
        f32 = ops.dtype('f32')
        L = ik.shape[2]
        dots = ops.f32(iq) @ ops.transpose(ops.f32(ik), (0, 1, 3, 2))  # [B, IH, T, L]
        rel = ops.maximum(dots, 0.0)
        w = ops.transpose(ops.f32(iw), (0, 2, 1))[..., None]  # [B, IH, T, 1]
        s = ops.sum(rel * w, 1)  # [B, T, L]
        if scale != 1.0:
            s = s * scale
        valid = ops.cast(ar[None, :L] <= qpos[:, None], f32)  # [T, L]
        return s + (1.0 - valid)[None] * -1e30

    def layer_norm(self, x: Array, w: Array, b: Array, eps: float) -> Array:
        """Standard LayerNorm over the last axis in float32, returned in `x.dtype`."""

        ops = self.ops
        xf = ops.f32(x)
        mean = ops.mean(xf, -1, keepdims=True)
        diff = xf - mean
        var = ops.mean(diff * diff, -1, keepdims=True)
        y = diff * ops.rsqrt(var + eps) * ops.f32(w) + ops.f32(b)
        return ops.cast(y, x.dtype)

    def sigmoid_route(
            self,
            logits: Array,
            bias: Array,
            top_k: int,
            *,
            scale: float = 1.0,
    ) -> tuple[Array, Array]:
        """
        Score-space biased normalized-sigmoid MoE routing:

          s = sigmoid(logits)                           [N, E] f32
          idx = topk(s + bias, top_k).indices           [N, k]
          w = s[idx] / (sum(s[idx]) + 1e-20) * scale    [N, k] f32
        """

        ops = self.ops
        scores = ops.sigmoid(ops.f32(logits))
        _, idx = ops.topk(scores + ops.f32(bias)[None, :], top_k)
        # Gather `scores` at `idx` using composed indexing for non-torch backends.
        N, E = scores.shape
        flat_s = ops.reshape(scores, (N * E,))
        base = ops.arange(N)[:, None] * E
        w = ops.reshape(flat_s[ops.reshape(base + idx, (N * top_k,))], (N, top_k))
        w = w / (ops.sum(w, -1, keepdims=True) + 1e-20)
        if scale != 1.0:
            w = w * scale
        return idx, w

    def clamped_squared_relu(self, x: Array, clamp: float) -> Array:
        """`(clamp * tanh(relu(x) / clamp))^2` computed in float32 and cast back to `x.dtype`."""

        ops = self.ops
        pos = ops.maximum(ops.f32(x), 0.0)
        if clamp > 0.0:
            pos = ops.tanh(pos * (1.0 / clamp)) * clamp
        return ops.cast(pos * pos, x.dtype)
