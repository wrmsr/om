# ruff: noqa: N803 N806
"""
Mistral 5 Shortcut Latent Mixture of Experts:

- Routed path: takes `x_routed` (from `shortcut_moe_reader` + `shortcut_moe_pre_norm`), selects `top_k` (10) of
  `num_experts` (512) via score-space biased normalized sigmoid (`NORMALIZED_SIGMOID` + `router_biases`), compresses
  `x_routed` through `routed_expert_down_proj` (`3072 -> 768`), evaluates each active MXFP4 clamped Squared-ReLU
  expert (`768 -> 4096 -> 768`) via `Ops.expert_linear`, accumulates their weighted sum in float32, applies
  `routed_expert_norm` (`[768]`) to the latent sum, and projects back up through `routed_expert_up_proj`
  (`768 -> 3072`).
- Shared path: takes `x_shared` (from `ffn_connection.reader` + `ffn_norm`) through a full-width clamped Squared-ReLU
  MLP (`3072 -> 4096 -> 3072`).
- Output: `y_shared + y_routed`.
"""
import typing as ta

from ....core.mixing import EmptyStateLayout
from ....core.mixing import Mixer
from ....core.mixing import StateLayout
from ....core.mixing import StepContext
from ....ops.base import Array
from ....ops.base import Ops
from ....ops.base import Weight
from ..ops.backends import mistral_ops
from .mlp import SquaredReluMLP
from .mlp import clamped_squared_relu


##


class ShortcutLatentMoE(Mixer):
    """
    Stateless Mixer taking `(x_shared, x_routed)` (or a single tensor when both share an input) and returning
    `y_shared + y_routed`. Implemented as a `Mixer` with `EmptyStateLayout` so `SublayerBlock` passes the paired
    shortcut inputs straight from `ShortcutMoEConnection.read`.
    """

    def __init__(
            self,
            *,
            gate: Weight,
            router_biases: Array,
            down_proj: Weight,
            latent_norm: Array | None,
            up_proj: Weight,
            experts_w1: Weight,
            experts_w2: Weight,
            shared: SquaredReluMLP,
            latent_dim: int,
            top_k: int,
            routed_scale: float,
            clamp_scale: float,
            rms_eps: float,
    ) -> None:
        super().__init__()

        self._state = EmptyStateLayout()
        self._gate = gate
        self._router_biases = router_biases
        self._down_proj = down_proj
        self._latent_norm = latent_norm
        self._up_proj = up_proj
        self._experts_w1 = experts_w1
        self._experts_w2 = experts_w2
        self._shared = shared
        self._latent_dim = latent_dim
        self._top_k = top_k
        self._routed_scale = routed_scale
        self._clamp = clamp_scale
        self._eps = rms_eps

    @property
    def state(self) -> StateLayout:
        return self._state

    def forward_pair(self, ops: Ops, x_shared: Array, x_routed: Array) -> Array:
        B, T, H = x_routed.shape
        N = B * T
        k = self._top_k
        d_lat = self._latent_dim

        y_sh = self._shared(ops, x_shared)

        xr2 = ops.reshape(x_routed, (N, H))
        logits = ops.linear(ops.f32(xr2), self._gate)
        idx, w = mistral_ops(ops).sigmoid_route(
            logits,
            self._router_biases,
            k,
            scale=self._routed_scale if self._latent_norm is None else 1.0,
        )
        eids = ops.reshape(idx, (N * k,))

        z = ops.linear(xr2, self._down_proj)  # [N, latent_dim]
        eh = ops.expert_linear(z, self._experts_w1, eids, k)  # [N*k, expert_hidden_dim]
        eh = clamped_squared_relu(ops, eh, self._clamp)
        ey = ops.expert_linear(eh, self._experts_w2, eids)  # [N*k, latent_dim]
        z_out = ops.sum(ops.f32(ops.reshape(ey, (N, k, d_lat))) * w[..., None], 1)  # [N, latent_dim] f32

        if self._latent_norm is not None:
            z_out = ops.rms_norm(z_out, self._latent_norm, self._eps)
        y_rt = ops.linear(ops.cast(z_out, x_routed.dtype), self._up_proj)
        return y_sh + ops.reshape(y_rt, (B, T, H))

    def __call__(
            self,
            ops: Ops,
            x: ta.Any,
            pos: int,
            state: tuple[Array, ...] | None,
    ) -> tuple[Array, tuple[Array, ...]]:
        x_shared, x_routed = x
        return self.forward_pair(ops, x_shared, x_routed), ()

    def step(
            self,
            ops: Ops,
            x: ta.Any,
            ctx: StepContext,
            state: tuple[Array, ...],
    ) -> tuple[Array, tuple[Array, ...]]:
        x_shared, x_routed = x
        return self.forward_pair(ops, x_shared, x_routed), ()
