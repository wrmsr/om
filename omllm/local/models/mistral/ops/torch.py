# ruff: noqa: N803 N812
"""Torch backend implementation of `MistralOps` (`gdp_step` and `dsa_scores` Triton kernels + native LayerNorm)."""
import typing as ta

from omcore import check
from omcore import lang

from ....backends.torch import TorchOps
from ....backends.torch_fused import is_pow2
from ....ops.base import Ops
from . import torchkernels
from .base import MistralOps


if ta.TYPE_CHECKING:
    import torch  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import torch.nn.functional as F  # type: ignore[import-not-found,import-untyped,unused-ignore]
else:
    torch = lang.proxy_import('torch')
    F = lang.proxy_import('torch.nn.functional')


##


class TorchMistralOps(MistralOps):
    def __init__(self, ops: Ops) -> None:
        super().__init__(ops)

        self._torch = check.isinstance(ops, TorchOps)
        self.gdp_block_dv = 16
        self.gdp_num_warps = 1
        self.dsa_fused_gather = bool(self._torch.fused)

        if self._torch.triton:
            self.gdp_fused_max_t = 1 << 30
            torchkernels.ensure_mistral_kernels()

    @classmethod
    def serves(cls, ops: Ops) -> bool:
        return isinstance(ops, TorchOps)

    def gdp_step(
            self,
            q,
            k,
            v,
            a,
            b,
            A,
            dt_bias,
            state,
            all_states,
            *,
            eps=1e-6,
            beta_scale=1.0,
    ):
        if self._torch.triton and q.is_cuda and is_pow2(q.shape[-1]) and is_pow2(v.shape[-1]):
            return torchkernels.gdp_step(
                q,
                k,
                v,
                a,
                b,
                A,
                dt_bias,
                state,
                all_states,
                eps=eps,
                beta_scale=beta_scale,
                block_dv=self.gdp_block_dv,
                num_warps=self.gdp_num_warps,
            )
        return super().gdp_step(
            q,
            k,
            v,
            a,
            b,
            A,
            dt_bias,
            state,
            all_states,
            eps=eps,
            beta_scale=beta_scale,
        )

    def dsa_scores(self, iq, ik, iw, qpos, ar, scale=1.0):
        if (
                self._torch.fused and
                iq.is_cuda and
                iq.shape[0] == 1 and
                ik.shape[1] == 1 and
                iq.shape[1] <= 16 and
                iq.shape[-1] >= 16 and
                is_pow2(iq.shape[-1])
        ):
            return torchkernels.dsa_scores(iq, ik, iw, qpos, scale=scale)
        return super().dsa_scores(iq, ik, iw, qpos, ar, scale=scale)

    def layer_norm(self, x, w, b, eps):
        return F.layer_norm(x.float(), (x.shape[-1],), w.float(), b.float(), eps).to(x.dtype)

    def sigmoid_route(self, logits, bias, top_k, *, scale=1.0):
        scores = torch.sigmoid(logits.float())
        _, idx = torch.topk(scores + bias.float().unsqueeze(0), top_k, dim=-1)
        w = scores.gather(-1, idx)
        w = w / (w.sum(-1, keepdim=True) + 1e-20)
        if scale != 1.0:
            w = w * scale
        return idx, w

    def clamped_squared_relu(self, x, clamp):
        if self._torch.triton and x.is_cuda and not torch.compiler.is_compiling():
            return torchkernels.clamped_sq_relu(x, clamp)
        return super().clamped_squared_relu(x, clamp)
