# ruff: noqa: N803 N806
import typing as ta

from ....core.mixing import Connection
from ....core.mixing import ResidualStream
from ....ops.base import Array
from ....ops.base import Ops


##


def unit_rms_norm(ops: Ops, x: Array, eps: float) -> Array:
    """Weightless RMSNorm in float32, returned in x's dtype."""

    xf = ops.f32(x)
    ms = ops.mean(xf * xf, -1, keepdims=True) + eps
    return ops.cast(xf / ops.sqrt(ms), x.dtype)


class NormedPlainResidual(ResidualStream):
    """
    Single residual vector entered via weightless RMSNorm on the raw token embeddings and exited via the final
    (non-centered) RMSNorm. Keeping the embedding norm on the stream rather than fused into `model.embed` lets draft
    models borrow the unnormed embedding table directly.
    """

    def __init__(self, *, norm: Array, eps: float, embed_eps: float | None = None) -> None:
        super().__init__()

        self._norm = norm
        self._eps = eps
        self._embed_eps = eps if embed_eps is None else embed_eps

    def enter(self, ops: Ops, x: Array) -> Array:
        return unit_rms_norm(ops, x, self._embed_eps)

    def exit(self, ops: Ops, r: Array) -> Array:
        return ops.rms_norm(r, self._norm, self._eps)


class SandwichConnection(Connection):
    """
    Pre- and post-sublayer RMSNorm around a residual add (`r + rms_norm(sublayer(rms_norm(r)))`), with separate
    epsilons for the pre- and post-norms. Effective weights (with the checkpoint's `+1` offset folded in at load).
    """

    def __init__(
            self,
            *,
            pre_norm: Array,
            pre_eps: float,
            post_norm: Array,
            post_eps: float,
    ) -> None:
        super().__init__()

        self._pre_norm = pre_norm
        self._pre_eps = pre_eps
        self._post_norm = post_norm
        self._post_eps = post_eps

    def read(self, ops: Ops, r: Array) -> tuple[Array, ta.Any]:
        return ops.rms_norm(r, self._pre_norm, self._pre_eps), None

    def write(self, ops: Ops, r: Array, y: Array, carry: ta.Any) -> Array:
        return r + ops.rms_norm(y, self._post_norm, self._post_eps)
