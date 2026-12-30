# ruff: noqa: N803 N806
"""
Mistral 5 built-in multi-token prediction (MTP) draft head (`mtp_layers.0.*`, `mtp_linear`, `mtp_norm{,_e,_h}`):

Given the target's final-normed hidden state `h_p` at position `p` and token `x_{p+1}`, predicts `x_{p+2}`:

    e = rms_norm(embed(x_{p+1}), mtp_norm_e)
    h = rms_norm(h_p, mtp_norm_h)
    h0 = mtp_linear(concat([e, h], -1))
    h1 = h0 + dsa(rms_norm(h0, attention_norm))
    h2 = h1 + shortcut_moe(rms_norm(h1, ffn_norm), rms_norm(h0, shortcut_moe_pre_norm))
    d  = rms_norm(h2, mtp_norm)
    logits = lm_head(d)

Recursive drafts (up to `depth=3` natively, or longer) feed the post-`mtp_norm` vector `d` back in as the next step's
hidden input `h`, advancing the head's private DSA KV + Lightning Indexer key state.
"""
import typing as ta

from omcore import check
from omcore import lang

from ....core.draftheads import DraftHead
from ....core.mixing import Layer
from ....core.mixing import StepContext
from ....core.slab import StepSlabHolder
from ....ops.base import Array
from ....ops.base import Ops
from ....ops.base import Weight
from .config import Mistral5Config


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


##


class Mistral5MtpHead(StepSlabHolder, DraftHead):
    """Built-in 1-layer DSA + Shortcut Latent MoE MTP draft head for Mistral 5 / NemoChonk."""

    def __init__(
            self,
            *,
            cfg: Mistral5Config,
            ops: Ops,
            head_ops: Ops | None = None,
            dtype: ta.Any,
            embed: Weight,
            lm_head: Weight,
            fc: Weight,
            enorm: Weight,
            hnorm: Weight,
            out_norm: Weight,
            block: Layer,
    ) -> None:
        super().__init__()

        self.cfg = cfg
        self.ops = ops
        # Device hosting the MTP layer weights, KV state, and shared `lm_head` (tail device on multi-GPU so `lm_head`
        # is shared without duplicating 1.6 GiB onto stage 0, and MTP experts sit in tail headroom).
        self.head_ops = ops if head_ops is None else head_ops
        self.dtype = dtype
        self.embed = embed
        self.lm_head = lm_head
        self.fc = fc
        self.enorm = enorm
        self.hnorm = hnorm
        self.out_norm = out_norm
        self.block = block
        self._steps: dict[tuple[int, int, int], ta.Callable[..., tuple[Array, ...]]] = {}
        self._heads: dict[int, Weight] = {}

    def _stem_from_embed(self, h_ops: Ops, e_raw: Array, hidden: Array) -> Array:
        eps = self.cfg.rms_eps
        e = h_ops.rms_norm(e_raw, self.enorm, eps)
        h = h_ops.rms_norm(h_ops.cast(hidden, self.dtype), self.hnorm, eps)
        return h_ops.linear(h_ops.concat([e, h], -1), self.fc)

    def stem(self, ops: Ops, toks: Array, hidden: Array) -> Array:
        with self.ops.device_scope():
            e_raw = self.ops.embedding(toks, self.embed, self.dtype)
        if ops is not self.ops:
            e_raw, hidden = ops.transfer_many((e_raw, hidden))
        with ops.device_scope():
            return self._stem_from_embed(ops, e_raw, hidden)

    def head(self, ops: Ops, d: Array, draft_vocab: int = 0) -> Array:
        """
        Output projection over final-normed `d`. When `draft_vocab > 0`, restricts to the first `draft_vocab` Tekken
        token ids (1000 specials + 256 raw bytes + most frequent BPE merges) for a smaller draft matmul.
        """

        head = self.lm_head
        if draft_vocab:
            head = self._heads.get(draft_vocab)
            if head is None:
                with ops.device_scope():
                    head = self._heads[draft_vocab] = ops.head_rows(self.lm_head, draft_vocab)
        return ops.f32(ops.linear(d, head))

    def prefill(
            self,
            toks: np.ndarray,
            hidden: Array,
            pos: int = 0,
            draft_vocab: int = 0,
            state: tuple[Array, ...] | None = None,
            last_only: bool = False,
            chunk: int = 4096,
            reserve: int | None = None,
            reserve_into: tuple[Array, ...] | None = None,
    ) -> tuple[Array, Array, tuple[Array, ...]]:
        """
        Functional pass over `T` entries: `toks [B, T]` are tokens at positions `pos+1..pos+T`, `hidden [B, T, H]`
        are the target's final-normed hidden states at `pos..pos+T-1`. Returns `(logits, d, state)` where `logits` is
        on `self.ops` and `(d, state)` live on `self.head_ops`.
        """

        ops = self.ops
        h_ops = self.head_ops
        toks = np.asarray(toks, dtype=np.int32)
        T = toks.shape[1]

        ds: list[Array] = []
        with h_ops.device_scope():
            if state is not None:
                state = h_ops.transfer_many(state)
            if reserve is not None and state is None and h_ops.kv_in_place:
                empty = self.block.state.empty(h_ops, self.dtype)
                if self.block.state.capacity(h_ops, empty) is not None:
                    state = self.block.state.reserve(h_ops, empty, reserve, reserve_into)

        for s in range(0, T, max(1, chunk)):
            with ops.device_scope():
                e_raw = ops.embedding(ops.array(toks[:, s:s + chunk]), self.embed, self.dtype)
            h_chunk = hidden[:, s:s + chunk]
            if h_ops is not ops:
                e_raw, h_chunk = h_ops.transfer_many((e_raw, h_chunk))
            with h_ops.device_scope():
                if reserve is not None and state is not None:
                    state = self.block.state.reserve(h_ops, state, reserve, reserve_into)
                r_in = self._stem_from_embed(h_ops, e_raw, h_chunk)
                r, state = self.block(h_ops, r_in, pos + s, state)
                d = h_ops.rms_norm(r, self.out_norm, self.cfg.rms_eps)
                if last_only:
                    ds[:] = [h_ops.copy(d[:, -1:])]
                else:
                    ds.append(d)

        state = check.not_none(state)
        with h_ops.device_scope():
            if reserve is not None:
                state = self.block.state.reserve(h_ops, state, reserve, reserve_into)
            d_out = ds[0] if len(ds) == 1 else h_ops.concat(ds, 1)
            logits = self.head(h_ops, d_out, draft_vocab)
        h_ops.finish_prefill()
        if h_ops is not ops:
            logits = ops.transfer(logits)
        return logits, d_out, state

    def has_step(self, T: int, draft_vocab: int = 0, bucket: int = 0) -> bool:
        return (T, draft_vocab, bucket) in self._steps

    def step_fn(self, T: int, draft_vocab: int = 0, bucket: int = 0) -> ta.Callable[..., tuple[Array, ...]]:
        """
        Static `T`-entry step: `fn(toks [B, T], hidden [B, T, H], pos, ar, *kv) -> (logits, d, *kv)`.
        Built and compiled once per `(T, draft_vocab, bucket)` and cached on the head. On multi-GPU, the embedding
        lookup runs on `self.ops`, the compiled MTP body + shared `lm_head` run on `self.head_ops`, and only `logits`
        returns to `self.ops` (`d` and `*kv` stay resident on `self.head_ops`).
        """

        key = (T, draft_vocab, bucket)
        fn = self._steps.get(key)
        if fn is None:
            ops = self.ops
            h_ops = self.head_ops
            eps = self.cfg.rms_eps

            if h_ops is ops:
                def raw(
                        toks,
                        hidden,
                        pos,
                        ar,
                        *kv,
                ):
                    e_raw = ops.embedding(toks, self.embed, self.dtype)
                    r_in = self._stem_from_embed(ops, e_raw, hidden)
                    ctx = StepContext(pos, ar, None, None, False, bucket)
                    r, kv_out = self.block.step(ops, r_in, ctx, tuple(kv))
                    d = ops.rms_norm(r, self.out_norm, eps)
                    return (self.head(ops, d, draft_vocab), d, *kv_out)

                fn = self._steps[key] = ops.compile_fn(raw)
            else:
                def head_body(
                        e_dev,
                        h_dev,
                        pos_h,
                        ar_h,
                        *kv,
                ):
                    r_in = self._stem_from_embed(h_ops, e_dev, h_dev)
                    ctx = StepContext(pos_h, ar_h, None, None, False, bucket)
                    r, kv_out = self.block.step(h_ops, r_in, ctx, tuple(kv))
                    d = h_ops.rms_norm(r, self.out_norm, eps)
                    return (self.head(h_ops, d, draft_vocab), d, *kv_out)

                compiled_body = h_ops.compile_fn(head_body)

                def split_raw(
                        toks,
                        hidden,
                        pos,
                        ar_h,
                        *kv,
                ):
                    with ops.device_scope():
                        e_raw = ops.embedding(toks, self.embed, self.dtype)
                    e_dev, h_dev, pos_h = h_ops.transfer_many((e_raw, hidden, pos))
                    with h_ops.device_scope():
                        logits_h, d_h, *kv_out = compiled_body(e_dev, h_dev, pos_h, ar_h, *kv)
                    logits = ops.transfer(logits_h)
                    return (logits, d_h, *kv_out)

                fn = self._steps[key] = split_raw

        return fn
