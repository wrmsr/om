# ruff: noqa: N803 N806
"""
Mistral 5 built-in MTP speculative draft source (`Mistral5MtpDraftSource`):

Wraps `Mistral5MtpHead` (1-layer NoPE DSA + Shortcut Latent MXFP4 MoE) to propose `k` draft tokens per round
(fixed `k`, e.g., Mistral 5's native `depth=3`, or dynamic multi-length stops such as `(3, 5)` with lookahead
confidence early-stop), optional Tekken `draft_vocab` prefixing, single-launch CUDA graph rollout capture via
`Ops.capture_sampling`, `StepSlab` reuse across generations, and `PrefixCache` state export/resume over the head's
`DsaKvStateLayout`.
"""
import typing as ta
import weakref

from omcore import check
from omcore import lang

from ....core.slab import StepSlab
from ....decode.decoder import Decoder
from ....decode.drafts import DraftSource
from ....decode.generation import Generation
from ....decode.processors import LogitProcessor
from ....decode.rounds import Drafts
from ....decode.rounds import Round
from ....decode.sampling import Sampler
from ....decode.state import Snapshot
from ....ops.base import Array
from ....spec.draws import DraftDraws
from ..core.mtp import Mistral5MtpHead


if ta.TYPE_CHECKING:
    import numpy as np

    from ....core.model import Qwen35
else:
    np = lang.proxy_import('numpy')


##


class Mistral5MtpDraftSource(DraftSource):
    """Speculative draft source backed by Mistral 5's built-in 1-layer MoE MTP head (`Mistral5MtpHead`)."""

    MAX_K: ta.ClassVar[int] = 15
    LOOKAHEAD: ta.ClassVar[int] = 2
    DEFAULT_CONFIDENCE: ta.ClassVar[float] = 0.9
    DRAFT_STAGES: ta.ClassVar[int] = 16

    def __init__(
            self,
            *,
            model: Qwen35,
            sampler: Sampler,
            processor: LogitProcessor,
            k: int | ta.Sequence[int],
            draft_vocab: int = 0,
            confidence: float | None = None,
    ) -> None:
        super().__init__()

        if not isinstance(model.mtp, Mistral5MtpHead):
            raise ValueError('no Mistral 5 MTP head loaded')  # noqa: TRY004
        lengths = (k,) if isinstance(k, int) else tuple(sorted(set(k)))
        if not lengths or not all(1 <= n <= self.MAX_K for n in lengths):
            raise ValueError(f'draft tokens must be 1..{self.MAX_K}, got {k}')
        k = lengths[-1]
        if draft_vocab < 0 or draft_vocab > model.cfg.vocab_size:
            raise ValueError(f'draft_vocab must be 0..{model.cfg.vocab_size}')
        if confidence is None:
            confidence = self.DEFAULT_CONFIDENCE
        if not 0 <= confidence <= 1:
            raise ValueError(f'confidence must be 0..1, got {confidence}')

        self._model = model
        self._ops = model.ops
        self._mtp: Mistral5MtpHead = model.mtp
        self._mops = self._mtp.head_ops
        self._sampler = sampler
        self._processor = processor
        self._k = k
        self._lengths = lengths
        self._confidence = confidence
        self._draft_vocab = draft_vocab

        self._mcap = 0
        self._mfns: dict[tuple, ta.Callable[..., tuple[Array, ...]]] = {}
        self._mflat: list[Array] = []
        self._mlogits_last: Array | None = None
        self._d_last: Array | None = None
        self._leaves: StepSlab | None = None
        self._draws = DraftDraws(self._ops, sampler)
        # Per-stage table slice for `self._mops`: Mistral 5 uses PlainStepPositions so this is just `(ar,)`,
        # located at the beginning for stage 0 or at the tail for `tail_ops` on multi-GPU.
        self._n_tables = 1 + len(model.positions.tables(self._ops, 1, model.dtype))

    def _tables(self, dec: Decoder) -> tuple[Array, ...]:
        if self._mops is self._ops:
            return dec.tables()[:self._n_tables]
        return dec.tables()[-self._n_tables:]

    @staticmethod
    def _decoder(gen: Generation) -> Decoder:
        dec = gen.require_decoder()
        if not isinstance(dec, Decoder):
            raise TypeError('the Mistral 5 MTP draft source needs the static Decoder')
        return dec

    def _sync_capacity(self, dec: Decoder) -> None:
        cap = dec.capacity
        if cap == self._mcap:
            return
        with self._mops.device_scope():
            self._mflat = list(self._mtp.block.state.pad(self._mops, tuple(self._mflat), cap))
        self._mcap = cap
        self._mfns = {}
        if self._leaves is not None:
            self._leaves.capacity = cap
            self._leaves.layers = [tuple(self._mflat)]
            self._leaves.fns = self._mfns

    def _mfn(self, dec: Decoder, T: int, n_last: int) -> ta.Callable[..., tuple[Array, ...]]:
        key = (T, self._draft_vocab, dec.bucket(n_last))
        if key not in self._mfns:
            self._mfns[key] = self._ops.capture(self._mtp.step_fn(T, self._draft_vocab, key[2]))
        return self._mfns[key]

    # DraftSource

    @property
    def max_drafts(self) -> int:
        return self._k

    def accepts(self, resume: Snapshot) -> bool:
        return resume.draft is not None or resume.n <= 1

    def start(
            self,
            gen: Generation,
            *,
            hidden: Array,
            start: int,
            tokens: ta.Sequence[int],
            state: tuple[Array, ...] | None,
    ) -> None:
        ops = self._ops
        toks = np.asarray([list(tokens)], dtype=np.int32)

        if ops.static_prefill:
            mlogits, d = self._prefill_static(gen, toks, hidden, start, state)
        else:
            cap = self._decoder(gen).capacity
            slab = self._mtp.take_slab(cap) if ops.kv_in_place else None
            try:
                mlogits, d, mkv = self._mtp.prefill(
                    toks,
                    hidden,
                    start,
                    self._draft_vocab,
                    state,
                    last_only=True,
                    reserve=cap,
                    reserve_into=slab.layers[0] if slab is not None else None,
                )
            except BaseException:
                if slab is not None:
                    self._mtp.put_slab(slab)
                raise
            self._mflat = list(mkv)

            if ops.kv_in_place:
                if slab is not None and slab.holds([tuple(self._mflat)]):
                    self._mfns = slab.fns
                    self._mcap = cap
                self._leaves = StepSlab(cap, [tuple(self._mflat)], self._mfns)
                weakref.finalize(self, self._mtp.put_slab, self._leaves).atexit = False

        self._mlogits_last = mlogits[:, -1]
        with self._mops.device_scope():
            self._d_last = self._mops.copy(d[:, -1:])

    def _prefill_static(
            self,
            gen: Generation,
            mtoks: np.ndarray,
            hidden: Array,
            start: int,
            state: tuple[Array, ...] | None,
    ) -> tuple[Array, Array]:
        ops = self._ops
        mops = self._mops
        dec = self._decoder(gen)
        T = Decoder.PREFILL_T

        with mops.device_scope():
            if state is None:
                state = self._mtp.block.state.empty(mops, self._model.dtype)
            else:
                state = mops.transfer_many(state)
        self._mflat = list(state)
        self._mcap = 0

        total = int(mtoks.shape[1])
        last: tuple[Array, Array] | None = None
        for i in range(0, total, T):
            n = min(T, total - i)
            pos = start + i

            dec.ensure_capacity(pos + T)
            self._sync_capacity(dec)

            tk = mtoks[:, i:i + n]
            hd = hidden[:, i:i + n]
            if n < T:
                tk = np.concatenate([tk, np.repeat(tk[:, -1:], T - n, 1)], 1)
                hd = ops.concat([hd, ops.repeat(hd[:, -1:], T - n, 1)], 1)

            ml, d, *mkv = self._mfn(dec, T, pos + T)(
                ops.array(tk),
                hd,
                ops.scalar(pos),
                *self._tables(dec),
                *self._mflat,
            )
            self._mflat = list(mkv)
            last = (ml[:, :n], d[:, :n])

        return check.not_none(last)

    def propose(self, gen: Generation) -> Drafts | None:
        ops = self._ops
        dec = self._decoder(gen)
        self._sync_capacity(dec)

        stops, forced = self._stops(dec)
        final = self._lengths[-1]
        n = dec.seq_len
        f32 = ops.dtype('f32')
        V = self._model.cfg.vocab_size
        greedy = self._sampler.greedy

        lead = ops.copy(self._processor.rows(gen, None, 1).apply(check.not_none(self._mlogits_last)))
        hid = check.not_none(self._d_last)
        width = int(lead.shape[-1])

        toks: list[Array] = []
        qs: list[Array] = []
        qds: list[Array] = []

        def run(a: int, b: int, sure: bool) -> Array:
            nonlocal lead, hid
            fn = self._stage(dec, a, b, sure, width, n + b)
            t, q, qd, p, lead, hid, *mkv = fn(
                lead,
                hid,
                ops.scalar(n + max(a - 1, 0)),
                self._draws.noise(b - a, width),
                *self._draws.settings(),
                *self._tables(dec),
                *self._mflat,
            )
            self._mflat = list(mkv)
            toks.append(t)
            qs.append(q)
            qds.append(qd)
            return p

        unread: list[Array] = []
        sure = 1.0
        a = 0
        for i, b in enumerate(stops):
            if b == final:
                run(a, b, False)
                break

            d = max(a, min(b, max(1, b - self.LOOKAHEAD)))
            if d > a:
                unread.append(run(a, d, True))
            read = None
            if unread and not forced:
                read = ops.numpy_later(unread[0] if len(unread) == 1 else ops.concat(unread, 0))
                unread = []
            if b > d:
                unread.append(run(d, b, True))

            if i == len(stops) - 1:
                break
            if read is not None:
                sure *= self._sureness(read)
            if not forced and sure < self._confidence:
                break
            a = b

        tokens = ops.concat(toks, 0) if len(toks) > 1 else ops.copy(toks[0])
        k = int(tokens.shape[0])
        if greedy:
            q_rows = ops.cast(ops.arange(V)[None, :] == tokens[:, None], f32)
            q_d = ops.zeros((k,), f32) + 1
        else:
            q_rows = ops.concat(qs, 0) if len(qs) > 1 else ops.copy(qs[0])
            if q_rows.shape[1] < V:
                q_rows = ops.concat([q_rows, ops.zeros((k, V - q_rows.shape[1]), f32)], -1)
            q_d = ops.concat(qds, 0) if len(qds) > 1 else ops.copy(qds[0])

        return Drafts(tokens=tokens, q=q_rows, q_d=q_d)

    def _stage_fn(
            self,
            step: ta.Callable[..., tuple[Array, ...]],
            a: int,
            b: int,
            sure: bool,
    ) -> ta.Callable[..., tuple[Array, ...]]:
        ops = self._ops
        sampler = self._sampler
        greedy = sampler.greedy
        i32 = ops.dtype('i32')
        f32 = ops.dtype('f32')

        def fn(lead, hid, pos, noise, temperature, top_p, log_min_p, ar, *kv):
            toks = []
            qs = []
            qds = []
            ps = []
            row = lead if a == 0 else None
            tok = None if a == 0 else lead
            for i in range(b - a):
                if row is None:
                    with ops.device_scope():
                        step_pos = pos + (i if a else i - 1)
                    ml, hid, *rest = step(
                        tok,
                        hid,
                        step_pos,
                        ar,
                        *kv,
                    )
                    kv = tuple(rest)
                    with ops.device_scope():
                        row = ml[:, -1]

                with ops.device_scope():
                    if greedy:
                        d = ops.cast(sampler.sample(row), i32)
                    else:
                        q = sampler.warp(row, temperature, top_p, log_min_p)
                        d = ops.cast(sampler.draw(q, noise[i:i + 1]), i32)
                        qs.append(q)
                        qds.append(Sampler.gather(ops, q, d))
                    if sure:
                        ps.append(Sampler.gather(ops, ops.softmax(row, -1), d))
                    toks.append(d)

                    tok = ops.reshape(d, (1, 1))
                    row = None

            with ops.device_scope():
                none = ops.zeros((1,), f32)
                return (
                    ops.concat(toks, 0),
                    ops.concat(qs, 0) if qs else none,
                    ops.concat(qds, 0) if qds else none,
                    ops.concat(ps, 0) if ps else none,
                    tok,
                    hid,
                    *kv,
                )

        return fn

    def _stage(
            self,
            dec: Decoder,
            a: int,
            b: int,
            sure: bool,
            width: int,
            n_last: int,
    ) -> ta.Callable[..., tuple[Array, ...]]:
        ops = self._ops
        bucket = dec.bucket(n_last)
        if not ops.capture_sampling:
            return self._stage_fn(self._mfn(dec, 1, n_last), a, b, sure)

        key = ('draft', a, b, sure, self._sampler.shape(width), self._draft_vocab, bucket)
        fn = self._mfns.pop(key, None)
        if fn is None:
            stages = [k for k in self._mfns if k[0] == 'draft']
            if len(stages) >= self.DRAFT_STAGES:
                del self._mfns[stages[0]]
            step = self._mtp.step_fn(1, self._draft_vocab, bucket)
            fn = ops.capture(self._stage_fn(step, a, b, sure))
        self._mfns[key] = fn
        return fn

    def _stops(self, dec: Decoder) -> tuple[tuple[int, ...], bool]:
        lengths = self._lengths
        if len(lengths) > 1:
            n = dec.seq_len
            for i in reversed(range(len(lengths))):
                k = lengths[i]
                if not self._mtp.has_step(k + 1, self._draft_vocab, dec.bucket(n + k + 1)):
                    return lengths[:i + 1], True
        return lengths, False

    def _sureness(self, read: ta.Callable[[], np.ndarray]) -> float:
        return float(np.prod(read(), dtype=np.float64))

    def on_commit(self, gen: Generation, rnd: Round, n: int) -> None:
        drafts = rnd.drafts
        if drafts is None:
            raise RuntimeError('the Mistral 5 MTP draft source proposes every round')

        ops = self._ops
        dec = self._decoder(gen)
        self._sync_capacity(dec)
        i32 = ops.dtype('i32')
        k = drafts.n
        m = rnd.accepted
        n0 = dec.seq_len - n

        rtoks = ops.reshape(
            ops.concat([drafts.tokens[:m], ops.cast(rnd.next_arr, i32), drafts.tokens[m:]], 0)[:k + 1],
            (1, k + 1),
        )
        ml, d, *mkv = self._mfn(dec, k + 1, n0 + k + 1)(
            rtoks,
            rnd.verified.hidden,
            ops.scalar(n0),
            *self._tables(dec),
            *self._mflat,
        )

        self._mflat = list(mkv)
        self._mlogits_last = ml[:, m]
        with self._mops.device_scope():
            self._d_last = self._mops.copy(d[:, m:m + 1])

    def export(self, gen: Generation) -> tuple[Array, ...] | None:
        n = gen.require_decoder().seq_len
        if n <= 1:
            return None
        with self._mops.device_scope():
            return self._mtp.block.state.export(self._mops, tuple(self._mflat), n - 1)

    def export_at(self, gen: Generation, n: int) -> tuple[Array, ...] | None:
        if n <= 1:
            return None
        with self._mops.device_scope():
            return self._mtp.block.state.export(self._mops, tuple(self._mflat), n - 1)
