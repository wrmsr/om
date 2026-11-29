# ruff: noqa: N803 N806 N812
"""
Qwen3.5 / 3.6 / 3.8 (dense) text decoder, written once against `Ops` (see ops.py) and run on any backend.

Every op is written out; there is no `transformers` and no backend-specific code here. Layer math is cross-checked
against llama.cpp's `src/models/qwen35.cpp` and HF's `modeling_qwen3_5.py`:

  block:    x = x + mixer(rmsnorm(x));  x = x + swiglu(rmsnorm(x))
  mixer is either
    full:   gated GQA attention -- q_proj emits [q | gate] per head, per-head q/k RMSNorm, partial NeoX RoPE on the
            first `rope_dim` dims, softmax attention, * sigmoid(gate), o_proj
    linear: Gated DeltaNet -- in_proj_qkv -> causal depthwise conv1d(k=4)+silu -> l2norm(q,k) -> gated delta rule
            recurrence (fixed-size state) -> rmsnorm * silu(z) -> out_proj

State is functional: each mixer takes its state (or None) and returns the new one. The gated delta rule lives behind
`Ops.gated_delta`, which dispatches to the per-token form for decode (T == 1) and the chunked WY form for prefill; both
are composed from the primitives, and backends override whichever they have a kernel for.
"""
import dataclasses as std_dc
import typing as ta

from omcore import check
from omcore import lang

from ..ops.base import Array
from ..ops.base import Ops
from ..ops.base import Weight
from .block import Block
from .cache import Cache
from .config import ModelConfig
from .draftheads import DraftHead
from .errors import Cancelled
from .heads import LinearOutputHead
from .heads import OutputHead
from .mixing import Layer
from .mixing import ResidualStream
from .mixing import StateLayout
from .positions import StepPositions
from .readouts import FinalStateReadout
from .readouts import Readout
from .slab import StepSlabHolder


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


##


class Qwen35(StepSlabHolder):
    """
    The decoder model, assembled from parts by an architecture (arch/): the embedding and output head, the layers in
    execution order (usually blocks, each a composition of mixer, feed-forward and their connections to the residual
    stream; a layer's slot of decode state is its place in the order, so one run several times a token is several
    entries), the stream's two ends (the final norm is its exit's), what its static steps are handed about positions,
    and the draft head when one is loaded. It
    owns the functional forward and prefill and builds the static step; it knows neither how it was loaded nor how it is
    decoded.

    `lm_head` is the output projection's weight; `head`, what turns the stream's exit into logits, is that projection
    alone unless the architecture says otherwise.
    """

    def __init__(
            self,
            *,
            cfg: ModelConfig,
            ops: Ops,
            dtype: ta.Any,
            embed: Weight,
            lm_head: Weight,
            blocks: ta.Sequence[Layer],
            residual: ResidualStream,
            positions: StepPositions,
            head: OutputHead | None = None,
            readout: Readout | None = None,
            mtp: DraftHead | None = None,
            nbytes: int = 0,
            stage_ops: ta.Sequence[Ops] | None = None,
            tail_ops: Ops | None = None,
    ) -> None:
        super().__init__()

        self.cfg = cfg
        self.ops = ops
        self.dtype = dtype
        self.embed = embed
        self.lm_head = lm_head
        self.blocks: list[Layer] = list(blocks)
        self.residual = residual
        self.positions = positions
        self.head = head if head is not None else LinearOutputHead(lm_head)
        self.readout = readout if readout is not None else FinalStateReadout()
        self._tapped = frozenset(self.readout.taps)
        self.mtp = mtp
        self.nbytes = nbytes
        self._stage_ops: tuple[Ops, ...] | None = tuple(stage_ops) if stage_ops is not None else None
        self._tail_ops: Ops = tail_ops if tail_ops is not None else ops
        unique_ops: list[Ops] = [ops]
        for o in (*(self._stage_ops or ()), self._tail_ops):
            if all(o is not u for u in unique_ops):
                unique_ops.append(o)
        self._all_ops: tuple[Ops, ...] = tuple(unique_ops)

        self._steps: dict[tuple[int, bool, bool, int], ta.Callable[..., tuple[Array, ...]]] = {}  # see step_fn
        self._tables: dict[int, tuple[Array, ...]] = {}  # see decode_tables

        # Blocks whose `LayerEmbedding` reads a host-resident table: (layer_idx, state_offset, state_count, embedding).
        self._host_embeds: list[tuple[int, int, int, ta.Any]] = []
        for idx_b, ((st_off, _), blk) in enumerate(zip(self.state_offsets(), self.blocks)):
            if isinstance(blk, Block) and blk.embedding is not None and blk.embedding.uses_host_embed():
                b_ops = self.layer_ops(idx_b)
                mix_n = blk.mixer.state.arity(b_ops)
                emb_n = blk.embedding.state.arity(b_ops)
                blk.embedding.host_slot = len(self._host_embeds)  # type: ignore[attr-defined]
                self._host_embeds.append((idx_b, st_off + mix_n, emb_n, blk.embedding))

    def layer_ops(self, index: int) -> Ops:
        """The backend instance owning layer `index` (self.ops on single-device models)."""

        return self._stage_ops[index] if self._stage_ops is not None else self.ops

    @property
    def num_host_embeds(self) -> int:
        return len(self._host_embeds)

    def prepare_host_embeds(self, toks: Array, flat: ta.Sequence[Array]) -> tuple[Array, ...]:
        """Gather each host-table layer embedding's rows for `toks` [B, T] ahead of a static step."""

        if not self._host_embeds:
            return ()
        return tuple(
            emb.prepare_host_embed(self.layer_ops(idx_b), toks, tuple(flat[o:o + n]), self.dtype)
            for idx_b, o, n, emb in self._host_embeds
        )

    def new_cache(self) -> Cache:
        """An empty functional cache for this model: one slot per layer of its execution order."""

        return Cache(num_slots=len(self.blocks))

    # forward

    def reserve(
            self,
            cache: Cache,
            capacity: int,
            into: ta.Sequence[tuple[Array, ...] | None] | None = None,
    ) -> None:
        """
        Room for `capacity` positions in the cache's growing states (the attention layers' KV), where the backend
        writes such buffers in place (Ops.kv_reserve); a no-op for a state that already has it, and for the rest.
        `into`: per layer, the state arrays an earlier decoder left (a `StepSlab`'s `layers`), whose capacity buffers
        are used in place of new ones.
        """

        layouts = self.state_layouts()
        if into is None or len(into) != len(layouts):
            into = [None] * len(layouts)
        for i, (st, layout, prev) in enumerate(zip(cache.layers, layouts, into)):
            if st is not None:
                cache.layers[i] = layout.reserve(self.layer_ops(i), st, capacity, prev)

    def prefill(
            self,
            tokens: ta.Sequence[int],
            cache: Cache,
            chunk: int = 4096,
            should_stop: ta.Callable[[], bool] | None = None,
            *,
            reserve: int | None = None,
            reserve_into: ta.Sequence[tuple[Array, ...] | None] | None = None,
            all_hidden: bool = True,
            on_chunk: ta.Callable[[Array, Array], None] | None = None,
    ) -> tuple[Array, Array]:
        """
        `forward` over a prompt in chunks of `chunk` tokens through the growing cache, so activation memory (the [T,
        intermediate] tensors, ~35 KB per token for the 27B) stays bounded whatever the prompt length, and a
        cancellation (`should_stop`) has somewhere to land. Returns the last position's logits [B, 1, V] and the
        final-normed hidden states of every position [B, T, hidden] -- or, without `all_hidden`, of the last position
        only [B, 1, hidden]: every position's is 10 KB a token on the 27B (2.5 GiB at 262k), which only a draft head
        reads.

        `reserve`: the positions the cache's states will be asked to hold in the end (a static decoder's capacity).
        From the second chunk on the KV is then written into buffers of that size (`reserve`), not grown by a
        concatenation per chunk per layer: the same values, without re-copying the whole KV 64 times over a 262k
        prompt (~270 GB on the 27B) through allocations that never fit the last one's hole. The cache's KV states
        then have room past `seq_len`, which a static decoder of that capacity adopts as its buffers without a copy.
        `reserve_into` names the buffers to use (`reserve`'s `into`).

        `on_chunk(logits, hidden)` is called after each chunk with what this method would return had the prompt ended
        there (the chunk's last position's logits, its hidden states), the cache standing at that position: the
        chunk boundaries are where a prefill can be checkpointed (the DeltaNet state exists only at the position
        the prefill has reached).
        """

        ops = self.ops
        toks = np.asarray(tokens, dtype=np.int32).reshape(1, -1)
        T = toks.shape[1]
        hiddens: list[Array] = []
        joined: Array | None = None  # every position's hidden state in one buffer, where the backend writes in place
        logits = None

        for start in range(0, T, max(1, chunk)):
            if should_stop is not None and should_stop():
                raise Cancelled
            if reserve is not None:
                self.reserve(cache, reserve, reserve_into)
            logits, h = self.forward(toks[:, start:start + chunk], cache, last_only=True, return_hidden=True)
            if not all_hidden:
                hiddens[:] = [ops.copy(h[:, -1:])]  # (a copy: a view would keep the chunk's)
            elif T <= chunk:
                hiddens.append(h)
            else:
                # chunks collected and concatenated are held twice over at the end (2.5 GiB of them at 262k tokens on
                # the 27B, at the prefill's fullest); written into one buffer as they come they never are
                if start == 0:
                    joined = ops.rows_buffer(h, T)
                if joined is not None:
                    joined = ops.rows_write(joined, start, h)
                else:
                    hiddens.append(h)
            if on_chunk is not None:
                on_chunk(logits[:, -1:], h)

        if joined is not None:
            hidden = joined
        else:
            hidden = hiddens[0] if len(hiddens) == 1 else ops.concat(hiddens, 1)
        return check.not_none(logits)[:, -1:], hidden

    def forward(
        self,
        tokens: np.ndarray,
        cache: Cache | None = None,
        start_pos: int | None = None,
        last_only: bool = False,
        return_hidden: bool = False,
    ) -> ta.Any:
        """
        tokens: [B, T] ints. Returns logits [B, T, V] (or [B, 1, V] with last_only) in float32; with return_hidden also
        the model's hidden output [B, T, F] -- the final-normed hidden states (what the MTP head conditions on), or
        what the model's readout makes of the stack for a draft head that reads more (readouts.py) -- every
        position's, even with last_only, which then restricts only the logits.
        """

        ops = self.ops
        tokens = np.asarray(tokens, dtype=np.int32)
        B, T = tokens.shape

        if start_pos is None:
            start_pos = cache.seq_len if cache is not None else 0

        with ops.device_scope():
            x = ops.embedding(ops.array(tokens), self.embed, self.dtype)
            ops.tap('embed', x)
            r = self.residual.enter(ops, x)

        tapped: list[Array] = []
        cur_ops = ops
        for i, blk in enumerate(self.blocks):
            b_ops = self.layer_ops(i)
            if b_ops is not cur_ops:
                r = b_ops.transfer(r)
                cur_ops = b_ops
            with b_ops.device_scope():
                if return_hidden and i in self._tapped:
                    tapped.append(ops.transfer(self.readout.tap(b_ops, r)))
                r, st = blk(b_ops, r, start_pos, cache.layers[i] if cache is not None else None, ids=tokens)
            if cache is not None:
                cache.layers[i] = st

        if cache is not None:
            cache.seq_len = start_pos + T

        tail_ops = self._tail_ops
        if tail_ops is not cur_ops:
            r = tail_ops.transfer(r)

        with tail_ops.device_scope():
            if last_only and not return_hidden:
                r = self.residual.tail(tail_ops, r, 1)

            x = self.residual.exit(tail_ops, r)  # final-normed
            tail_ops.tap('final_norm', x)

            # full-vocab logits of a 4096-token prefill chunk are 4 GB in float32: compute only the rows asked for
            logits = self.head(tail_ops, x[:, -1:] if last_only else x)
            tail_ops.tap('logits', logits)

        if tail_ops is not ops:
            logits = ops.transfer(logits)
            if return_hidden:
                x = ops.transfer(x)

        if return_hidden:
            with ops.device_scope():
                return logits, self.readout.join(ops, tapped, x)

        return logits

    def step_fn(
            self,
            T: int,
            all_states: bool = False,
            return_hidden: bool = False,
            bucket: int = 0,
    ) -> ta.Callable[..., tuple[Array, ...]]:
        """
        The static T-token step: `fn(toks, pos, *tables, *flat_state) -> (logits, [hidden,] *flat_state)`.

        toks: [B, T] int at positions pos..pos+T-1; pos: 0-d int; tables: `decode_tables` (ar = arange(capacity), then
        the architecture's own: Qwen's cos_tab, sin_tab [capacity, rope_dim]); flat_state: each layer's arrays, as its
        state layout says -- (kbuf, vbuf) or (conv, S) for Qwen. Everything is an argument (no closed-over
        tensors) so one compiled function serves every Decoder with the same shapes; nothing in the step may allocate
        from the host. Returns logits [B, T, V] float32 (and, with return_hidden, the final-normed hidden [B, T, hidden]
        the draft head conditions on); with all_states the DeltaNet entries come back stacked per token. Pure apart from
        `kv_write`, so a backend may capture it. T == 1 is decode; T == k + 1 with all_states is speculative verify.
        `bucket` is the attention window in positions (see Attention.step; 0 = the whole buffer). Built (and
        `Ops.compile_fn`ed) once per (T, all_states, return_hidden, bucket) and cached on the model.
        """

        key = (T, all_states, return_hidden, bucket)
        fn = self._steps.get(key)
        if fn is None:
            fn = self._steps[key] = self.ops.compile_fn(self._build_step(T, all_states, return_hidden, bucket))
        return fn

    def decode_tables(self, capacity: int) -> tuple[Array, ...]:
        """
        The static step's position tables for `capacity` positions: `ar` = arange(capacity), then the architecture's
        (`StepPositions.tables`: for Qwen the RoPE `cos_tab`, `sin_tab` [capacity, rope_dim] in the model's dtype).
        Read-only, so every decoder of a capacity shares one set: building them is ~0.2 s at 131k positions, which
        was every generation's. Kept per capacity, of which there are few (decoders round it to a power of two).
        """

        t = self._tables.get(capacity)
        if t is None:
            all_t: list[Array] = []
            for o in self._all_ops:
                all_t.append(o.arange(capacity))
                all_t.extend(self.positions.tables(o, capacity, self.dtype))
            t = self._tables[capacity] = tuple(all_t)
        return t

    def state_layouts(self) -> list[StateLayout]:
        """Each layer's decode-state layout (its mixer's, and its layer embedding's when it has one)."""

        return [blk.state for blk in self.blocks]

    def state_offsets(self) -> list[tuple[int, int]]:
        """(start, count) of each layer's arrays in a flat state, as its layout says."""

        out = []
        o = 0
        for i, layout in enumerate(self.state_layouts()):
            n = layout.arity(self.layer_ops(i))
            out.append((o, n))
            o += n
        return out

    def _build_step(
            self,
            T: int,
            all_states: bool,
            return_hidden: bool,
            bucket: int,
    ) -> ta.Callable[..., tuple[Array, ...]]:
        ops = self.ops
        offsets = self.state_offsets()
        n_tables = len(self.positions.tables(ops, 1, self.dtype))
        n_host = len(self._host_embeds)
        all_ops = self._all_ops
        stage_stride = 1 + n_tables  # (ar, *pos_tables) per device stage
        total_tables = len(all_ops) * stage_stride
        stage_index = {id(o): idx for idx, o in enumerate(all_ops)}
        tail_ops = self._tail_ops

        def _body(toks, host_embeds, pos, all_tables, flat):
            def _make_ctx(stage_ops: Ops, stage_toks: Array, stage_pos: Array) -> ta.Any:
                s_idx = stage_index[id(stage_ops)]
                base = s_idx * stage_stride
                s_ar = all_tables[base]
                s_tabs = all_tables[base + 1:base + stage_stride]
                c = self.positions.context(
                    stage_ops,
                    stage_toks,
                    stage_pos,
                    s_ar,
                    s_tabs,
                    all_states=all_states,
                    bucket=bucket,
                )
                if host_embeds:
                    c = std_dc.replace(c, host_embeds=host_embeds)
                return c

            with ops.device_scope():
                cur_ops = ops
                cur_ctx = _make_ctx(ops, toks, pos)
                r = self.residual.enter(ops, ops.embedding(toks, self.embed, self.dtype))

            out: list[Array] = []
            tapped: list[Array] = []
            for i, blk in enumerate(self.blocks):
                b_ops = self.layer_ops(i)
                if b_ops is not cur_ops:
                    r, stage_toks, stage_pos = b_ops.transfer_many((r, toks, pos))
                    cur_ops = b_ops
                    with b_ops.device_scope():
                        cur_ctx = _make_ctx(b_ops, stage_toks, stage_pos)
                with b_ops.device_scope():
                    if return_hidden and i in self._tapped:
                        tapped.append(self.readout.tap(b_ops, r))
                    o, n = offsets[i]
                    r, st = blk.step(b_ops, r, cur_ctx, tuple(flat[o:o + n]))
                out.extend(st)

            if tail_ops is not cur_ops:
                r = tail_ops.transfer(r)
            with tail_ops.device_scope():
                x = self.residual.exit(tail_ops, r)
                logits = self.head(tail_ops, x)

            if tail_ops is not ops:
                if return_hidden:
                    logits, x, *tapped = ops.transfer_many((logits, x, *tapped))
                else:
                    logits = ops.transfer(logits)
            elif return_hidden and tapped and self._stage_ops is not None:
                tapped = list(ops.transfer_many(tapped))

            if return_hidden:
                with ops.device_scope():
                    return (logits, self.readout.join(ops, tapped, x), *out)

            return (logits, *out)

        if not n_host:
            def fn(toks, pos, *rest):
                return _body(toks, (), pos, rest[:total_tables], rest[total_tables:])

            return fn

        def fn_host(toks, *rest):
            host_embeds = rest[:n_host]
            pos = rest[n_host]
            all_tables = rest[n_host + 1:n_host + 1 + total_tables]
            flat = rest[n_host + 1 + total_tables:]
            return _body(toks, host_embeds, pos, all_tables, flat)

        return fn_host

    def decode_fn(self) -> ta.Callable[..., tuple[Array, ...]]:
        """The single-token step: `fn(tok, pos, *tables, *flat_state) -> (logits [B, 1, V], *flat_state)`."""

        return self.step_fn(1)
