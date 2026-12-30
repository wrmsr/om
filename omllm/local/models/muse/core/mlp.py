# ruff: noqa: N803 N806
import typing as ta

from ....core.mixing import FeedForward
from ....ops.base import Array
from ....ops.base import Ops
from ....ops.base import Weight


##


class MuseMLP(FeedForward):
    """Dense SwiGLU feed-forward: `down_proj(silu(gate_proj(x)) * up_proj(x))`."""

    def __init__(self, p: ta.Mapping[str, Weight], intermediate_size: int) -> None:
        super().__init__()

        self._w_gate_up = p.get('gate_up_proj')
        self._w_gate = p.get('gate_proj')
        self._w_up = p.get('up_proj')
        self._w_down = p['down_proj']
        self._intermediate = intermediate_size

    def __call__(self, ops: Ops, x: Array) -> Array:
        if self._w_gate_up is not None:
            g, u = ops.split(ops.linear(x, self._w_gate_up), [self._intermediate, self._intermediate], -1)
        else:
            g = ops.linear(x, self._w_gate)
            u = ops.linear(x, self._w_up)
        return ops.linear(ops.silu(g) * u, self._w_down)
