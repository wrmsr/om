# ruff: noqa: N803 N806
"""
Qwen Sparse Attention (transformers' Qwen4ExpTextQSAIndexer; FLASHNEXT.md §0, §4.3): Qwen3.5's gated attention, each
query attending only to the tokens an indexer selects -- the top `budget / ratio` complete blocks of `ratio` tokens,
plus the incomplete tail block.

The indexer projects `heads` query heads and one key per token at `head_dim`. Queries are normed and rotated at their
position (the attention's partial RoPE, on the first dims of the index head). Keys are kept raw per token -- the
layer's state gains a one-head "KV" buffer of them, so the KV machinery (write, pad, slice) carries them -- and pooled
per block (a float mean), normed, rotated at the block's first position. A block's score is `Σ_h relu(q_h . k_b) /
sqrt(head_dim)`.

Composed, no kernels of its own. The functional path (prefill, the reference) selects with a keep-mask over every
position and masked dense attention (`Ops.sdpa_masked`), and skips even that whenever every complete block fits the
top-k -- below the budget QSA *is* dense attention, exactly -- for the usual kernels. The static step (decode, verify)
gathers each query's selected tokens' keys and values (`Ops.kv_gather`) and attends over just those, a fixed
`budget + ratio` rows: its cost stays flat with the context, though the block scoring still reads every block key.
Sparse prefill and a fused sparse decode kernel are FLASHNEXT.md phase 4.
"""
import math
import typing as ta

from omcore import lang

from ....core.kvstates import KvStateLayout
from ....core.kvstates import extend_kv
from ....core.mixing import StateLayout
from ....core.mixing import StepContext
from ....ops.base import Array
from ....ops.base import Ops
from ....ops.base import Weight
from ..ops.backends import qwen_ops
from .attention import Attention
from .config import Qwen4ExpConfig


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


##


class IndexedKvStateLayout(StateLayout):
    """
    The KV state followed by the indexer's raw keys (`[B, 1, L, head_dim]`) and cached rotated block keys
    (`[B, 1, L // ratio, head_dim]`): laid out, padded, reserved, and sliced together so static decode updates only the
    blocks touched by each step in O(1) instead of recomputing all block keys over the full context.
    """

    def __init__(self, kv: KvStateLayout, head_dim: int, ratio: int) -> None:
        super().__init__()

        self._kv = kv
        self._head_dim = head_dim
        self._ratio = ratio

    def arity(self, ops: Ops) -> int:
        return self._kv.arity(ops) + 2

    def empty(self, ops: Ops, dtype: ta.Any) -> tuple[Array, ...]:
        return (
            *self._kv.empty(ops, dtype),
            ops.zeros((1, 1, 0, self._head_dim), dtype),
            ops.zeros((1, 1, 0, self._head_dim), dtype),
        )

    def adapt(self, ops: Ops, state: tuple[Array, ...], dtype: ta.Any) -> tuple[Array, ...]:
        return (*self._kv.adapt(ops, state[:-2], dtype), state[-2], state[-1])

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
        nb = capacity // self._ratio
        return (
            *self._kv.pad(ops, state[:-2], capacity),
            self._pad_buf(ops, state[-2], capacity),
            self._pad_buf(ops, state[-1], nb),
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
        kv_into = None if into is None else tuple(into[:-2])
        k_into = None if into is None else into[-2]
        bk_into = None if into is None else into[-1]
        nb = capacity // self._ratio
        return (
            *self._kv.reserve(ops, state[:-2], capacity, kv_into),
            self._reserve_buf(ops, state[-2], capacity, k_into),
            self._reserve_buf(ops, state[-1], nb, bk_into),
        )

    def export(self, ops: Ops, state: tuple[Array, ...], seq_len: int) -> tuple[Array, ...]:
        nb = seq_len // self._ratio
        return (
            *self._kv.export(ops, state[:-2], seq_len),
            ops.copy(state[-2][:, :, :seq_len]),
            ops.copy(state[-1][:, :, :nb]),
        )

    def needs_commit(self) -> bool:
        return False

    def commit(self, ops: Ops, state: tuple[Array, ...], n: Array, stacked: bool) -> tuple[Array, ...]:
        return state  # (positions past the commit are rewritten before anything reads them, as for the KV)

    def capacity(self, ops: Ops, state: tuple[Array, ...]) -> int | None:
        return self._kv.capacity(ops, state[:-2])


class IndexedAttention(Attention):
    cfg: Qwen4ExpConfig

    def __init__(self, cfg: Qwen4ExpConfig, p: dict[str, Weight], indexer: dict[str, Weight]) -> None:
        super().__init__(cfg, p)

        self._state = IndexedKvStateLayout(self._kv_state, cfg.indexer_head_dim, cfg.indexer_compress_ratio)
        self.w_index = indexer['index_qk_proj']  # [(heads + 1) * head_dim, hidden]
        self.iq_norm = indexer['q_layernorm']
        self.ik_norm = indexer['k_layernorm']
        self.heads = cfg.indexer_heads
        self.head_dim = cfg.indexer_head_dim
        self.ratio = cfg.indexer_compress_ratio
        self.topk = cfg.block_topk

    # the indexer

    def _index(self, ops: Ops, x: Array, cos: Array, sin: Array) -> tuple[Array, Array]:
        """Query heads [B, heads, T, d], normed and rotated, and the raw keys [B, 1, T, d]."""

        c = self.cfg
        B, T, _ = x.shape
        nh, d = self.heads, self.head_dim

        iq, ik = ops.split(ops.linear(x, self.w_index), [nh * d, d], -1)
        iq = ops.transpose(ops.rms_norm(ops.reshape(iq, (B, T, nh, d)), self.iq_norm, c.rms_eps), (0, 2, 1, 3))
        return ops.rope_with(iq, cos, sin), ops.reshape(ik, (B, 1, T, d))

    def _block_keys(self, ops: Ops, keys: Array, nb: int, cos: Array, sin: Array) -> Array:
        """The first nb blocks' keys [B, 1, nb, d]: pooled, normed, rotated at each block's start (cos, sin rows)."""

        B, _, _, d = keys.shape
        r = self.ratio
        pooled = ops.mean(ops.f32(ops.reshape(keys[:, :, :nb * r], (B, 1, nb, r, d))), 3)
        kb = ops.rms_norm(ops.cast(pooled, keys.dtype), self.ik_norm, self.cfg.rms_eps)
        return ops.rope_with(kb, cos, sin)

    def _scores(self, ops: Ops, iq: Array, kb: Array, qpos: Array, ar: Array) -> tuple[Array, Array]:
        """
        Every block's score for every query (at positions qpos [T]), [B, T, nb] float32 -- -inf for blocks a query has
        not seen completely -- and how many complete blocks each query sees, [T].
        """

        return qwen_ops(ops).qsa_scores(iq, kb, qpos, ar, self.ratio, 1.0 / math.sqrt(self.head_dim))

    def _keep(self, ops: Ops, iq: Array, kb: Array, qpos: Array, ar: Array) -> Array:
        """
        Which of the L = len(ar) positions each query attends to: [B, T, L], 1 / 0. Blocks picked though incomplete
        (when fewer than top-k exist) are dropped.
        """

        f32 = ops.dtype('f32')
        r = self.ratio
        nb = kb.shape[2]

        s, ncomp = self._scores(ops, iq, kb, qpos, ar)
        vals, idx = ops.topk(s, min(self.topk, nb))  # [B, T, k]
        sel = ops.repeat(ops.index_mask(idx, vals > -1e29, nb), r, -1)  # [B, T, nb * r]: each block's tokens

        L = ar.shape[0]
        if L > nb * r:
            B, T, _ = sel.shape
            sel = ops.concat([sel, ops.zeros((B, T, L - nb * r), sel.dtype)], -1)

        # the tail: the tokens of the query's incomplete block, up to itself (disjoint from every selected block)
        tail = ops.cast(ar[None, :] >= (ncomp * r)[:, None], f32) * ops.cast(ar[None, :] <= qpos[:, None], f32)
        return ops.cast(sel, f32) + tail[None]

    # the mixer

    def __call__(self, ops: Ops, x: Array, pos: int, state: ta.Any) -> tuple[Array, ta.Any]:
        c = self.cfg
        T = x.shape[1]

        q, gate, k, v = self._heads(ops, x)
        cos_np, sin_np = ops.rope_tables(pos, T, c.rope_dim, c.rope_theta)
        cos, sin = ops.array(cos_np, q.dtype), ops.array(sin_np, q.dtype)
        q = ops.rope_with(q, cos, sin)
        k = ops.rope_with(k, cos, sin)
        iq, ik = self._index(ops, x, cos, sin)

        kv_state, kv, past = extend_kv(ops, None if state is None else tuple(state[:-2]), pos, k, v)
        if state is None:
            keys_state = keys = ik
            prev_bk = None
        else:
            prev_keys = state[-2]
            prev_bk = state[-1]
            if ops.kv_in_place and prev_keys.shape[2] >= pos + T:
                ops.assign(prev_keys[:, :, pos:pos + T], ik)
                keys_state = prev_keys
                keys = keys_state[:, :, :pos + T]
            else:
                if prev_keys.shape[2] > pos:
                    prev_keys = prev_keys[:, :, :pos]
                keys_state = keys = ops.concat([prev_keys, ik], 2)

        L = past + T
        r = self.ratio
        prev_nb = past // r
        nb = L // r
        n_new = nb - prev_nb
        if n_new > 0:
            new_raw = keys[:, :, prev_nb * r:nb * r]
            cos_b, sin_b = block_start_tables(ops, c, n_new, q.dtype, start=prev_nb)
            new_kb = self._block_keys(ops, new_raw, n_new, cos_b, sin_b)
        else:
            new_kb = None

        if prev_bk is None:
            bk_state = kb = new_kb if new_kb is not None else ops.zeros((x.shape[0], 1, 0, self.head_dim), ik.dtype)
        elif ops.kv_in_place and prev_bk.shape[2] >= nb:
            if new_kb is not None:
                ops.assign(prev_bk[:, :, prev_nb:nb], new_kb)
            bk_state = prev_bk
            kb = bk_state[:, :, :nb]
        else:
            base = prev_bk[:, :, :prev_nb] if prev_bk.shape[2] > prev_nb else prev_bk
            bk_state = kb = ops.concat([base, new_kb], 2) if new_kb is not None else base

        if nb <= self.topk:
            # every complete block is selected for every query: dense attention, exactly
            o = ops.sdpa_state(q, kv, self.scale, past)
        else:
            ar = ops.arange(L)
            if x.shape[0] == 1 and (qwen_ops(ops).qsa_fused_gather or L > 32768):
                # Fused GQA-grouped gathered SDPA reads only each query's `budget + ratio` selected keys directly from
                # the KV cache (BF16 or FP8, zero dense dequantize, zero [T, L] mask): 2-9x faster than masked SDPA
                # across 4K-262K contexts while keeping the [1, tile, nb] score buffer bounded <= ~64 MiB.
                tile = max(16, min(T, 512, (1 << 24) // max(1, nb)))
                parts = [
                    self._gathered(
                        ops,
                        q[:, :, a:min(a + tile, T)],
                        iq[:, :, a:min(a + tile, T)],
                        kb,
                        ops.arange(min(a + tile, T) - a) + (past + a),
                        kv,
                        ar,
                    )
                    for a in range(0, T, tile)
                ]
                o = parts[0] if len(parts) == 1 else ops.concat(parts, 2)
            elif L <= 32768:
                # Non-fused backends or B > 1: tiled masked SDPA keeps mask memory bounded (~<= 16 MiB).
                kd, vd = ops.kv_dense(kv, q.dtype)
                tile = max(64, min(T, 512))
                parts = [
                    ops.sdpa_masked(
                        q[:, :, a:min(a + tile, T)],
                        kd,
                        vd,
                        self.scale,
                        self._keep(
                            ops,
                            iq[:, :, a:min(a + tile, T)],
                            kb,
                            ops.arange(min(a + tile, T) - a) + (past + a),
                            ar,
                        ),
                    )
                    for a in range(0, T, tile)
                ]
                o = parts[0] if len(parts) == 1 else ops.concat(parts, 2)
            else:
                keep = self._keep(ops, iq, kb, ops.arange(T) + past, ar)
                kd, vd = ops.kv_dense(kv, q.dtype)
                o = ops.sdpa_masked(q, kd, vd, self.scale, keep)

        return self._out(ops, o, gate), (*kv_state, keys_state, bk_state)

    def step(self, ops: Ops, x: Array, ctx: StepContext, state: ta.Any) -> tuple[Array, ta.Any]:
        """Against capacity-sized buffers; incrementally updates only touched block keys in O(1) per step."""

        if ctx.cos_tab is None or ctx.sin_tab is None:
            raise ValueError('QSA in a static step needs the full rope tables in its StepContext')

        T = x.shape[1]
        q, gate, k, v = self._heads(ops, x)
        q = ops.rope_with(q, ctx.cos, ctx.sin)
        k = ops.rope_with(k, ctx.cos, ctx.sin)
        iq, ik = self._index(ops, x, ctx.cos, ctx.sin)

        kv = ops.kv_write_tokens(tuple(state[:-2]), ctx.pos, k, v)
        keys = state[-2]
        block_keys = state[-1]
        for i in range(T):
            keys = ops.kv_write(keys, ctx.pos + i, ik[:, :, i:i + 1])

        L = keys.shape[2]
        r = self.ratio
        nb = L // r
        if nb > 0:
            # Update only the 1..n_upd blocks overlapping pos..pos+T-1 (fixed static shape, zero graph breaks,
            # O(1) work per step regardless of context length). Incomplete tail blocks are masked out by `_scores`
            # until their final token is written and recomputes them.
            b0 = ctx.pos // r
            n_upd = (T + r - 2) // r + 1
            b_raw = ops.reshape(b0, (1,)) + ctx.ar[:n_upd]
            in_bounds = ops.cast(b_raw < nb, b_raw.dtype)
            b_idx = b_raw * in_bounds + ctx.ar[nb - 1:nb] * (1 - in_bounds)
            tok_idx = ops.reshape(b_idx[:, None] * r + ctx.ar[:r][None, :], (n_upd * r,))
            upd_raw = keys[:, :, tok_idx]
            starts = b_idx * r
            upd_kb = self._block_keys(ops, upd_raw, n_upd, ctx.cos_tab[starts], ctx.sin_tab[starts])
            for j in range(n_upd):
                block_keys = ops.kv_write(block_keys, b_idx[j], upd_kb[:, :, j:j + 1])

        if nb <= self.topk:
            # Every complete block in the buffer fits inside the top-k budget: QSA is identical to causal attention
            # over 0..qpos (avoids scoring and gathering `budget + ratio` KV rows every step).
            if ctx.bucket and ctx.bucket < ops.kv_len(kv):
                o = ops.sdpa_static_state(q, ops.kv_window(kv, ctx.bucket), ctx.pos, ctx.ar[:ctx.bucket], self.scale)
            else:
                o = ops.sdpa_static_state(q, kv, ctx.pos, ctx.ar, self.scale)
        else:
            qpos = ops.reshape(ctx.pos, (1,)) + ctx.ar[:T]
            o = self._gathered(ops, q, iq, block_keys, qpos, kv, ctx.ar)

        return self._out(ops, o, gate), (*kv, keys, block_keys)

    def _gathered(self, ops: Ops, q: Array, iq: Array, kb: Array, qpos: Array, kv: ta.Any, ar: Array) -> Array:
        """
        Attention over each query's selection gathered: its top blocks' tokens and its tail, `topk * ratio + ratio`
        rows whatever the context (unused picks masked), so a decode step's cost does not grow with it. The same keys
        and softmax as the keep-mask over every position (`_keep`), in another order. Batch 1.
        """

        f32 = ops.dtype('f32')
        r = self.ratio
        nb = kb.shape[2]
        B, H, T, D = q.shape
        if B != 1:
            raise ValueError('the gathered QSA step is batch-1')

        s, ncomp = self._scores(ops, iq, kb, qpos, ar)
        k_sel = min(self.topk, nb)
        vals, idx = ops.topk(s, k_sel)  # [B, T, k]

        rr = ar[:r]
        blk = ops.reshape(idx[0][..., None] * r + rr, (T, k_sel * r))  # [T, k r] token positions
        blk_ok = ops.reshape(ops.repeat(ops.cast(vals[0] > -1e29, f32), r, -1), (T, k_sel * r))
        tail = (ncomp * r)[:, None] + rr[None, :]  # [T, r]
        tail_valid = tail <= qpos[:, None]
        tail_ok = ops.cast(tail_valid, f32)
        tail = tail * ops.cast(tail_valid, tail.dtype)
        pos = ops.concat([blk, ops.cast(tail, blk.dtype)], -1)  # [T, S]
        ok = ops.concat([blk_ok, tail_ok], -1)
        return ops.sdpa_gathered(q, kv, pos, ok, self.scale)


def block_start_tables(
        ops: Ops,
        cfg: Qwen4ExpConfig,
        nb: int,
        dtype: ta.Any,
        start: int = 0,
) -> tuple[Array, Array]:
    """(cos, sin) rows at block-start positions start*ratio, (start+1)*ratio, ... (nb of them)."""

    r = cfg.indexer_compress_ratio
    cos_np, sin_np = ops.rope_tables(start * r, nb * r, cfg.rope_dim, cfg.rope_theta)
    return ops.array(np.ascontiguousarray(cos_np[::r]), dtype), ops.array(np.ascontiguousarray(sin_np[::r]), dtype)
