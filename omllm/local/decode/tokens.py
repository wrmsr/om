# ruff: noqa: N803 N806 N812
import abc
import functools
import typing as ta

from omcore import check
from omcore import lang

from ..core.cache import Cache
from ..core.slab import StepSlab
from ..ops.base import Array
from .decoder import Decoder
from .decoder import FunctionalDecoder
from .decoder import TargetDecoder
from .drafts import DraftSource
from .generation import Generation
from .processors import LogitProcessor
from .rounds import Round
from .sampling import Sampler
from .sampling import speculative_accept
from .state import Snapshot


if ta.TYPE_CHECKING:
    import numpy as np

    from ..core.model import Qwen35
else:
    np = lang.proxy_import('numpy')


##


class TokenSource(lang.Abstract):
    """
    Produces a generation's tokens round by round: `step` returns the tokens the target accepted, and nothing is
    committed until `commit` keeps a prefix of them -- the terminator decides how long, before the recurrent state
    moves.
    """

    @abc.abstractmethod
    def start(
            self,
            gen: Generation,
            *,
            resume: Snapshot | None,
            poll: ta.Callable[[], bool] | None = None,
    ) -> None:
        """Prefill the prompt (or the part of it past `resume`), and draw the first pending token."""

        raise NotImplementedError

    @abc.abstractmethod
    def step(self, gen: Generation) -> Round:
        raise NotImplementedError

    @abc.abstractmethod
    def commit(self, gen: Generation, rnd: Round, n: int) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def export(self, gen: Generation) -> Snapshot:
        """The resumable state at the committed position: exactly prompt + emitted tokens."""

        raise NotImplementedError


class VerifyTokenSource(TokenSource):
    """
    The one token source. A round: the draft source proposes up to k tokens after the pending one; the target verifies
    [pending, d_1..d_n] in one step; the logit processors contribute to every verify row given the drafts before it; the
    rejection step (speculative_accept) accepts a prefix of the drafts and draws the token after it. With no drafts --
    `NullDraftSource`, or a draft source with nothing to say this round -- that is plain decode: a one-token step and a
    `Sampler.sample` draw, no per-token states, no vocabulary-wide distributions. Either way a round reads the device
    once (the drafts, the accept flags and the corrections together), plus once more when a processor needs the drafts
    on the host.

    The output is exactly the target's (processed, warped) distribution whatever the drafts are -- the
    speculative-sampling theorem -- so draft sources only change the speed.
    """

    def __init__(
            self,
            *,
            model: Qwen35,
            sampler: Sampler,
            processor: LogitProcessor,
            draft: DraftSource,
            static: bool = True,
            prefill_chunk: int = 4096,
            prefill_checkpoints: int = 0,
            step_prefill_max: int = 0,
    ) -> None:
        """
        `prefill_checkpoints`: how many resumable states to keep from inside each prefill, at most -- after its
        1st, 2nd, 4th, 8th ... chunk (`_checkpoint`). They leave with the first `export` (`Snapshot.earlier`), so
        this is for a source whose states go to a store: with nowhere to go they are copies held for nothing.

        `step_prefill_max`: a prefill of up to this many tokens goes through the static decoder's captured
        `Decoder.PREFILL_T`-token step rather than the eager forward (`_prefill`). The eager forward is what makes
        long prompts fast, but it pays some two thousand operation launches whatever the length -- ~55 ms on the 27B
        -- where a captured step is one launch: a dozen new tokens take 20 ms that way, not 68. Worth it up to about
        three steps' worth (48); 0, the default, never does it, since the step is one more shape to compile (the
        one a 15-draft lookup verifies with) and its arithmetic is not the eager forward's bit for bit.
        """

        super().__init__()

        self._model = model
        self._ops = model.ops
        self._sampler = sampler
        self._processor = processor
        self._draft = draft
        self._static = static
        self._prefill_chunk = prefill_chunk
        self._prefill_checkpoints = prefill_checkpoints
        self._step_prefill_max = step_prefill_max

        self._checkpoints: list[Snapshot] = []  # this prefill's, until the first export takes them
        self._chunks = 0  # of this prefill, so far

        self._logits_last: Array | None = None  # [1, V]: the target's logits for the position after the committed ones
        self._hidden_last: Array | None = None  # [1, 1, H]: the target's hidden state at the last committed position

    # start

    def _prefill(
            self,
            gen: Generation,
            cache: Cache,
            ids: ta.Sequence[int],
            poll: ta.Callable[[], bool] | None,
            slab: StepSlab | None,
    ) -> tuple[Array, Array, TargetDecoder | None]:
        """
        Logits [1, 1, V] after `ids` and the hidden states of their positions [1, len, H] (at least the last one's,
        when the draft source reads no others).
        """

        ops = self._ops

        if self._static and (ops.static_prefill or len(ids) <= self._step_prefill_max):
            # A backend whose eager forward is costly prefills through the captured step (see Decoder.prefill); so
            # does a prefill short enough that the eager forward's fixed cost is most of it (`step_prefill_max`).
            # The decoder comes first, then: in the last one's buffers when it left them, a resumed state placed
            # there too.
            if slab is not None:
                self._model.reserve(cache, Decoder.capacity_for(gen.capacity, cache.seq_len), slab.layers)
            dec = Decoder(self._model, cache, capacity=gen.capacity, consume=True, slab=slab)
            logits, hidden = dec.prefill(ids, poll)
            return logits, hidden, dec

        # a static decoder takes this cache next (`start`): the KV is prefilled straight into buffers of its capacity
        # -- the last decoder's, when it left them
        reserve = Decoder.capacity_for(gen.capacity, cache.seq_len + len(ids)) if self._static else None
        on_chunk: ta.Callable[[Array, Array], None] | None = None
        if self._prefill_checkpoints:
            on_chunk = functools.partial(self._checkpoint, gen, cache)

        logits, hidden = self._model.prefill(
            ids,
            cache,
            self._prefill_chunk,
            poll,
            reserve=reserve,
            reserve_into=slab.layers if slab is not None else None,
            all_hidden=self._draft.reads_prompt_hidden,
            on_chunk=on_chunk,
        )
        return logits, hidden, None

    def _checkpoint(self, gen: Generation, cache: Cache, logits: Array, hidden: Array) -> None:
        """
        After a prefill chunk: keep a resumable state of the prompt so far, if this boundary is one of those kept.

        A stored state is resumed only by a request whose tokens it is a prefix of, and the states stored at request
        boundaries (the prompt's end, the generation's) are prefixes of nothing but the same conversation continued:
        another session that shares a system prompt and tool block, or a harness that rewrote a late turn, starts
        cold. The DeltaNet layers' state cannot be cut back to an earlier position, so states for those requests to
        resume from have to be taken while the prefill passes by. Kept: after the 1st, 2nd, 4th, 8th ... chunk --
        geometrically, so however long the prompt, a request sharing some prefix of it re-prefills less than half of
        what it shares (beyond the first chunk), from a bounded number of states.

        Each is a complete, independent state (its own copy of the KV so far, ~32 KB a token on the 27B, and of the
        DeltaNet states, ~150 MB), less the draft source's part, which `export` adds once the source has started.
        """

        ops = self._ops
        self._chunks += 1
        n = cache.seq_len
        if (
                len(self._checkpoints) >= self._prefill_checkpoints or
                self._chunks & (self._chunks - 1) or
                n >= len(gen.prompt)  # the prompt's end is stored anyway
        ):
            return

        c = self._model.new_cache()
        c.seq_len = n
        c.layers = [
            layout.export(self._model.layer_ops(i), check.not_none(st), n)
            for i, (layout, st) in enumerate(zip(self._model.state_layouts(), cache.layers))
        ]
        self._checkpoints.append(Snapshot(
            tuple(gen.prompt[:n]),
            c,
            ops.copy(logits[:, -1]),
            ops.copy(hidden[:, -1:]),
            None,
        ))

    def start(
            self,
            gen: Generation,
            *,
            resume: Snapshot | None,
            poll: ta.Callable[[], bool] | None = None,
    ) -> None:
        ops = self._ops
        model = self._model
        n = len(gen.prompt)

        self._checkpoints = []
        self._chunks = 0

        if resume is not None and not self._draft.accepts(resume):
            resume = None

        # A static decoder starts in the buffers the last one left, when it left any of this capacity (core/slab.py):
        # the prefill writes into them, the decoder adopts them, and the steps captured against them run as they are.
        capacity = Decoder.capacity_for(gen.capacity, n) if self._static else None
        slab = model.take_slab(capacity) if capacity is not None and ops.kv_in_place else None

        dec: TargetDecoder | None
        try:
            if resume is not None:
                # resume: the snapshot's cache is a private copy; prefill only the tokens past it
                cache = resume.cache
                n0 = resume.n
                gen.reused = n0

                if n0 < n:
                    logits, hidden_new, dec = self._prefill(gen, cache, gen.prompt[n0:], poll, slab)
                    hidden = ops.rows_concat(resume.hidden, hidden_new)  # positions n0-1 .. n-1
                else:
                    logits = ops.reshape(resume.logits, (1, 1, -1))
                    hidden = resume.hidden  # position n-1
                    dec = None

                start = n0 - 1  # the position of hidden's first row
                draft_state = resume.draft

            else:
                cache = model.new_cache()
                logits, hidden, dec = self._prefill(gen, cache, gen.prompt, poll, slab)
                start = 0
                draft_state = None

            if not self._draft.reads_prompt_hidden:
                # the draft source is started with the last position's alone (and the prefill kept no others)
                hidden = ops.transfer(hidden[:, -1:])
                start = n - 1

            if dec is None:
                if capacity is not None:
                    # The cache is ours to give away (a prefill's, or a store's private copy). Whatever of its KV is
                    # not in capacity buffers yet -- a prompt of one chunk's, a snapshot resumed whole -- goes into
                    # them here, the slab's when there is one, and the decoder takes them as they are.
                    model.reserve(cache, capacity, slab.layers if slab is not None else None)
                    dec = Decoder(model, cache, capacity=gen.capacity, consume=True, slab=slab)
                else:
                    dec = FunctionalDecoder(model, cache)

        except BaseException:
            if slab is not None:
                model.put_slab(slab)  # (a cancelled prefill: the buffers serve the next generation all the same)
            raise

        del slab
        gen.decoder = dec

        # the prefill's cache now lives in the decoder (a static one has taken its state; a functional one holds the
        # object): no reference to it stays here through the draft source's own prefill, which is where a long
        # prompt's memory peaks
        del cache
        resume = None

        self._logits_last = logits[:, -1]
        # (a copy: a view would hold every prompt position's hidden state -- 2.5 GiB at 262k tokens on the 27B --
        # until the first commit)
        self._hidden_last = ops.copy(ops.transfer(hidden[:, -1:]))

        self._set_pending(gen, self._sample(gen, logits[:, -1]))

        self._draft.start(
            gen,
            hidden=hidden,
            start=start,
            tokens=[*gen.prompt[start + 1:n], check.not_none(gen.pending)],
            state=draft_state,
        )

    def _sample(self, gen: Generation, row: Array) -> Array:
        """One token from a [1, V] logits row after the processors: [1] int32 on the device."""

        contribution = self._processor.rows(gen, None, 1)
        return self._sampler.sample(contribution.apply(row))

    def _set_pending(self, gen: Generation, arr: Array, tok: int | None = None) -> None:
        if tok is None:
            tok = int(self._ops.numpy(arr)[0])
        gen.pending = tok
        gen.pending_arr = arr
        self._processor.after(gen, [tok], arr)

    # rounds

    def step(self, gen: Generation) -> Round:
        ops = self._ops
        dec = gen.require_decoder()
        i32 = ops.dtype('i32')
        pending = check.not_none(gen.pending)
        pending_arr = check.not_none(gen.pending_arr)

        dec.ensure_capacity(dec.seq_len + self._draft.max_drafts + 2)

        drafts = self._draft.propose(gen)

        if drafts is None:
            # plain decode: one token through the step, one draw
            verified = dec.verify(
                ops.reshape(ops.cast(pending_arr, i32), (1, 1)),
                all_states=False,
                toks_host=np.asarray([[pending]], dtype=np.int64),
            )
            nxt = self._sample(gen, verified.logits[:, -1])
            return Round(
                tokens=(pending,),
                verified=verified,
                drafts=None,
                accepted=0,
                next_tok=int(ops.numpy(nxt)[0]),
                next_arr=nxt,
            )

        k = drafts.n
        toks = ops.reshape(ops.concat([ops.cast(pending_arr, i32), drafts.tokens], 0), (1, k + 1))
        toks_host = (
            np.asarray([[pending, *drafts.tokens_host]], dtype=np.int64)
            if drafts.tokens_host is not None else
            None
        )
        verified = dec.verify(toks, toks_host=toks_host)

        # row i is the target's logits for the position after the pending token and drafts[:i]
        contribution = self._processor.rows(gen, drafts.tokens, k + 1)
        rows = contribution.apply(verified.logits[0])

        if self._sampler.greedy:
            # Every row's distribution is one-hot at its first maximum, and the rejection step is then this whatever
            # the drafts were drawn from: a draft is kept iff it is that maximum (p(d) / q(d) is 0 or at least 1),
            # and what follows a rejection is that maximum too (the residual max(0, p - q) has nowhere else to be).
            # Three operations on k + 1 numbers instead of the general step's thirty on k + 1 vocabulary-wide rows,
            # which ran on the GPU after the verify step with nothing else to hide behind.
            corr = ops.cast(self._sampler.sample(rows), i32)
            accept = ops.cast(corr[:k] == drafts.tokens, i32)
        else:
            p_rows = self._sampler.probs(rows)
            accept, corr = speculative_accept(ops, self._sampler, p_rows, drafts.q, drafts.tokens, drafts.q_d)

        got = ops.numpy(ops.concat([drafts.tokens, accept, ops.cast(corr, i32)], 0)).tolist()
        draft_ids, flags, corrections = got[:k], got[k:2 * k], got[2 * k:]

        m = 0
        while m < k and flags[m]:
            m += 1

        return Round(
            tokens=(pending, *draft_ids[:m]),
            verified=verified,
            drafts=drafts,
            accepted=m,
            next_tok=corrections[m],
            next_arr=corr[m:m + 1],
        )

    def commit(self, gen: Generation, rnd: Round, n: int) -> None:
        ops = self._ops
        dec = gen.require_decoder()

        dec.commit(rnd.verified, n)

        if n > 0:
            self._logits_last = rnd.verified.logits[:, n - 1]
            self._hidden_last = rnd.verified.hidden[:, n - 1:n]

        if n == len(rnd.tokens):
            # all kept: the processors advance over the kept drafts, then the new pending token
            if rnd.accepted:
                drafts = check.not_none(rnd.drafts)
                kept = ops.cast(drafts.tokens[:rnd.accepted], ops.dtype('i32'))
                self._processor.after(gen, rnd.tokens[1:], kept)
            self._set_pending(gen, rnd.next_arr, rnd.next_tok)

        else:
            gen.pending = None  # cut: the generation stops here
            gen.pending_arr = None

        self._draft.on_commit(gen, rnd, n)

    def export(self, gen: Generation) -> Snapshot:
        ops = self._ops
        dec = gen.require_decoder()
        ids = gen.ids
        if dec.seq_len != len(ids):
            raise RuntimeError(f'decoder at {dec.seq_len}, committed ids {len(ids)}')

        # the prefill's checkpoints leave with the first state exported (the prompt's end), completed by the draft
        # source's part now that it has started; one it could not resume from is dropped
        earlier = []
        for ck in self._checkpoints:
            ck.draft = self._draft.export_at(gen, ck.n)
            if self._draft.accepts(ck):
                earlier.append(ck)
        self._checkpoints = []

        return Snapshot(
            tuple(ids),
            dec.export_cache(),
            ops.copy(check.not_none(self._logits_last)),
            ops.copy(check.not_none(self._hidden_last)),
            self._draft.export(gen),
            earlier=tuple(earlier),
        )
