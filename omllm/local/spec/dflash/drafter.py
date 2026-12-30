# ruff: noqa: N803 N806
"""
DFlash / DFlash-2 parallel block speculative drafter (`DFlashDrafter`).

Each position the target model has run on is condensed once from tapped intermediate target hidden states (`fc` ->
`hidden_norm`) into a per-layer `(k, v)` entry in the drafter's KV cache. To draft a block of `B - 1` tokens, the
drafter embeds `[anchor_token, mask_token, ..., mask_token]` via the target's unnormed embedding table, runs its
non-causal layers (with optional DFlash-2 grouped dynamic causal convolutions) attending to both cached context KV
and the block itself, projects the `B - 1` mask slots through the target's `lm_head`, and optionally refines the
draft path via `DFlashCandidateSelector`.
"""
import typing as ta

from ...core.draftheads import DraftHead
from ...core.slab import StepSlabHolder
from ...ops.base import Array
from ...ops.base import Ops
from ...ops.base import Weight
from .config import DFlashConfig
from .layers import DFlashLayer
from .layers import DFlashSpan
from .selector import DFlashCandidateSelector


##


class DFlashDrafter(StepSlabHolder, DraftHead):
    def __init__(
            self,
            *,
            cfg: DFlashConfig,
            ops: Ops,
            dtype: ta.Any,
            embed: Weight,
            lm_head: Weight,
            fc: Weight,
            hidden_norm: Array,
            layers: ta.Sequence[DFlashLayer],
            norm: Array,
            selector: DFlashCandidateSelector | None = None,
    ) -> None:
        super().__init__()

        if len(layers) != cfg.num_layers:
            raise ValueError(f'{len(layers)} layers for a DFlash drafter of {cfg.num_layers}')

        self.cfg = cfg
        self.ops = ops
        self.dtype = dtype
        self._embed = embed
        self._lm_head = lm_head
        self._fc = fc
        self._hidden_norm = hidden_norm
        self.layers = list(layers)
        self._norm = norm
        self.selector = selector

        self._mask_ids: Array | None = None
        self._tables: dict[int, tuple[Array, ...]] = {}

    def _mask_tokens(self) -> Array:
        if self._mask_ids is None:
            i32 = self.ops.dtype('i32')
            self._mask_ids = self.ops.zeros((self.cfg.drafts,), i32) + self.cfg.mask_token_id
        return self._mask_ids

    def rope_rows(self, start: int, n: int) -> tuple[Array, Array]:
        """Rotary cos / sin tables `[n, D]` float32 for positions `start .. start + n - 1`."""

        ops = self.ops
        f32 = ops.dtype('f32')
        cos, sin = ops.rope_tables(start, n, self.cfg.head_dim, self.cfg.rope_theta)
        return ops.array(cos, f32), ops.array(sin, f32)

    def tables(self, capacity: int) -> tuple[Array, ...]:
        """
        Cached `(arange(capacity), cos, sin)` for captured steps over `capacity` positions. `cos` / `sin` carry
        `block_size` extra rows past `capacity` so a draft block at the end of `capacity` never indexes past them.
        """

        if capacity not in self._tables:
            if len(self._tables) > 2:
                self._tables.clear()
            self._tables[capacity] = (
                self.ops.arange(capacity),
                *self.rope_rows(0, capacity + self.cfg.block_size),
            )
        return self._tables[capacity]

    def project_context(self, hidden: Array) -> Array:
        """Target tapped hidden states `[1, T, n * H]` -> condensed context `[T, H]` in compute dtype."""

        ops = self.ops
        c = self.cfg
        T = int(hidden.shape[1])
        x = ops.reshape(ops.cast(hidden, self.dtype), (T, int(hidden.shape[2])))
        proj = ops.linear(x, self._fc)
        return ops.cast(ops.rms_norm(ops.f32(proj), self._hidden_norm, c.rms_norm_eps), self.dtype)

    def remember(self, hidden: Array, cos: Array, sin: Array) -> list[tuple[Array, Array]]:
        """
        Condense tapped target hidden states `[1, T, n * H]` once and project per-layer `(k, v)` `[1, KV, T, D]` for
        storage in the drafter's KV cache.
        """

        ctx = self.project_context(hidden)
        return [layer.context(self.ops, ctx, cos, sin) for layer in self.layers]

    def block(
            self,
            tok: Array,
            cos: Array,
            sin: Array,
            spans: ta.Sequence[DFlashSpan],
    ) -> tuple[Array, Array]:
        """
        Run the drafter over one block `[anchor, mask, ..., mask]` (`B` slots) at positions with rotary tables
        `cos, sin [B, D]` attending to `spans`. Returns `(y [B - 1, H] dtype, logits [B - 1, V] float32)`.
        """

        ops = self.ops
        c = self.cfg
        i32 = ops.dtype('i32')

        ids = ops.concat([ops.reshape(ops.cast(tok, i32), (1,)), self._mask_tokens()], 0)
        h = ops.f32(ops.embedding(ids, self._embed, self.dtype))

        for layer, span in zip(self.layers, spans):
            h = layer(ops, h, cos, sin, span)

        y = ops.cast(ops.rms_norm(h[1:], self._norm, c.rms_norm_eps), self.dtype)
        logits = ops.f32(ops.linear(y, self._lm_head))
        return y, logits
