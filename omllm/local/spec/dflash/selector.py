# ruff: noqa: N803 N806
import typing as ta

from ...ops.base import Array
from ...ops.base import Ops
from ...ops.base import Weight


##


class DFlashCandidateSelector:
    """
    Low-rank bilinear predecessor-conditioned path selector over top-K candidate tokens per draft slot:

        score_j(prev, cand) = unary_j(cand) + <pred_codebook[prev] * hidden_proj(y_j), succ_codebook[cand]>

    Runs over the top-K (`selector_top_k`, typically 16) candidates at each of the `B - 1` draft positions, walking
    left-to-right from the verified anchor token to trace a coherent path (greedy or temperature-sampled) with
    negligible latency (~0.15 ms for 15 slots).
    """

    def __init__(
            self,
            *,
            hidden_proj: Weight,
            pred_codebook: Weight,
            succ_codebook: Weight,
            top_k: int,
            dtype: ta.Any,
    ) -> None:
        super().__init__()

        self._hidden_proj = hidden_proj  # [rank, H]
        self._pred_codebook = pred_codebook  # [V, rank]
        self._succ_codebook = succ_codebook  # [V, rank]
        self._top_k = top_k
        self._dtype = dtype

    @property
    def top_k(self) -> int:
        return self._top_k

    def prepare(self, ops: Ops, y: Array, logits: Array) -> tuple[Array, Array, Array, Array]:
        """
        Precompute per-slot top-K unary scores, candidate ids, hidden gates, and successor vectors in parallel:
        `y [n, H]`, `logits [n, V]` float32 -> `(unary [n, K], cids [n, K] i32, h_gate [n, R] f32, succ [n, K, R] f32)`.
        """

        n = int(logits.shape[0])
        K = self._top_k
        unary, cids = ops.topk(logits, K)
        h_gate = ops.f32(ops.linear(y, self._hidden_proj))
        R = int(h_gate.shape[-1])
        succ = ops.reshape(ops.f32(ops.embedding(ops.reshape(cids, (n * K,)), self._succ_codebook, self._dtype)), (n, K, R))  # noqa: E501
        return ops.f32(unary), cids, h_gate, succ

    def step_scores(
            self,
            ops: Ops,
            prev: Array,
            unary_j: Array,
            h_gate_j: Array,
            succ_j: Array,
    ) -> Array:
        """
        Score the `K` candidates at one slot given predecessor token `prev [1]` (int):
        `unary_j [K]`, `h_gate_j [R]`, `succ_j [K, R]` -> `scores [1, K]` float32.
        """

        pv = ops.f32(ops.embedding(prev, self._pred_codebook, self._dtype))[0]  # [R]
        query = pv * h_gate_j  # [R]
        trans = ops.sum(succ_j * query[None, :], -1)  # [K]
        return ops.reshape(unary_j + trans, (1, self._top_k))
