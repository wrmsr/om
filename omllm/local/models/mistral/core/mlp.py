# ruff: noqa: N803 N806
"""Clamped Squared-ReLU feed-forward used by Mistral 5 dense FFNs, shared experts, and routed experts."""
from ....core.mixing import FeedForward
from ....ops.base import Array
from ....ops.base import Ops
from ....ops.base import Weight
from ..ops.backends import mistral_ops


##


def clamped_squared_relu(ops: Ops, x: Array, clamp: float) -> Array:
    """`(clamp * tanh(relu(x) / clamp))^2` computed in float32 and cast back to `x.dtype`."""

    return mistral_ops(ops).clamped_squared_relu(x, clamp)


class SquaredReluMLP(FeedForward):
    """Non-gated clamped Squared-ReLU MLP: `w2(clamped_squared_relu(w1(x)))`."""

    def __init__(self, w1: Weight, w2: Weight, *, clamp_scale: float = 16.0) -> None:
        super().__init__()

        self._w1 = w1
        self._w2 = w2
        self._clamp = clamp_scale

    def __call__(self, ops: Ops, x: Array) -> Array:
        return ops.linear(clamped_squared_relu(ops, ops.linear(x, self._w1), self._clamp), self._w2)
