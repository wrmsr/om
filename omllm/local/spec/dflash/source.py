# ruff: noqa: N803 N806
import typing as ta
import weakref

from omcore import check

from ...core.slab import StepSlab
from ...decode.decoder import Decoder
from ...decode.drafts import DraftSource
from ...decode.generation import Generation
from ...decode.rounds import Drafts
from ...decode.rounds import Round
from ...decode.sampling import Sampler
from ...decode.state import Snapshot
from ...ops.base import Array
from ..draws import DraftDraws
from .drafter import DFlashDrafter
from .layers import DFlashSpan


if ta.TYPE_CHECKING:
    from ...core.model import Qwen35


##


class DFlashDraftSource(DraftSource):
    """
    DFlash / DFlash-2 parallel block drafter as a `DraftSource`.

    Owns the drafter's per-layer KV cache (one projected `(k, v)` per target position, sized to the target decoder's
    capacity and recycled across generations via `StepSlab`) plus captured/compiled draft and KV-write steps. For
    dense target models where a 16-token verify step costs nearly the same as a short verify step, submitting a fixed
    `k` (default `block_size - 1 = 15`) compiles a single verify shape and maximizes throughput.

    Supports both greedy drafting and temperature-sampled lossless rejection sampling (drawing from the candidate
    selector's top-K distribution scattered into `q [k, V]`, or full-vocab softmax when no selector is present).
    """

    START_ROWS: ta.ClassVar[int] = 4096
    MIN_BUCKET: ta.ClassVar[int] = 1024

    def __init__(
            self,
            *,
            model: Qwen35,
            sampler: Sampler,
            k: int | ta.Sequence[int] = 0,
    ) -> None:
        super().__init__()

        if not isinstance(model.mtp, DFlashDrafter):
            raise ValueError('no DFlash drafter loaded')  # noqa: TRY004
        drafter = model.mtp
        most = drafter.cfg.drafts
        if isinstance(k, int):
            draft_k = k or most
        else:
            ks = sorted(set(k))
            if not ks:
                raise ValueError(f'draft tokens must be 1..{most}, got {k}')
            draft_k = ks[-1]
        if not (1 <= draft_k <= most):
            raise ValueError(f'draft tokens must be 1..{most}, got {k}')

        self._model = model
        self._ops = model.ops
        self._drafter = drafter
        self._sampler = sampler
        self._k = draft_k
        self._draws = DraftDraws(self._ops, sampler)

        self._cap = 0
        self._mem: list[Array] = []
        self._fns: dict[tuple, ta.Callable[..., tuple[Array, ...]]] = {}
        self._leaves: StepSlab | None = None

        self.rounds = 0
        self.submitted = 0

    @staticmethod
    def _decoder(gen: Generation) -> Decoder:
        dec = gen.require_decoder()
        if not isinstance(dec, Decoder):
            raise TypeError('DFlashDraftSource requires the static Decoder')
        return dec

    def _layers(self) -> list[tuple[Array, ...]]:
        a = self._ops.kv_arity
        return [tuple(self._mem[i:i + a]) for i in range(0, len(self._mem), a)]

    def _sync_capacity(self, dec: Decoder) -> None:
        cap = dec.capacity
        if cap == self._cap:
            return
        layers = [self._ops.kv_pad(st, cap) for st in self._layers()]
        self._mem = [a for st in layers for a in st]
        self._cap = cap
        self._fns = {}
        if self._leaves is not None:
            self._leaves.capacity, self._leaves.layers, self._leaves.fns = cap, list(layers), self._fns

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
        d = self._drafter
        arity = ops.kv_arity
        cap = self._decoder(gen).capacity
        R = int(hidden.shape[1])

        chunks: list[list[tuple[Array, Array]]] = [[] for _ in d.layers]
        for a in range(0, R, self.START_ROWS):
            b = min(a + self.START_ROWS, R)
            cos, sin = d.rope_rows(start + a, b - a)
            for i, kv in enumerate(d.remember(ops.transfer(hidden[:, a:b]), cos, sin)):
                chunks[i].append(kv)

        slab = d.take_slab(cap) if ops.kv_in_place else None
        layers: list[tuple[Array, ...]] = []
        try:
            for i, kvs in enumerate(chunks):
                k = kvs[0][0] if len(kvs) == 1 else ops.concat([kv[0] for kv in kvs], 2)
                v = kvs[0][1] if len(kvs) == 1 else ops.concat([kv[1] for kv in kvs], 2)
                st = ops.kv_new(k, v)
                if state is not None:
                    st = ops.kv_join(ops.kv_adapt(tuple(state[i * arity:(i + 1) * arity]), d.dtype), st)
                layers.append(ops.kv_pad(ops.kv_reserve(st, cap, slab.layers[i] if slab is not None else None), cap))
        except BaseException:
            if slab is not None:
                d.put_slab(slab)
            raise

        self._mem = [a for st in layers for a in st]
        self._cap = cap
        self._fns = {}
        if ops.kv_in_place:
            if slab is not None and slab.holds(layers):
                self._fns = slab.fns
            self._leaves = StepSlab(cap, list(layers), self._fns)
            weakref.finalize(self, d.put_slab, self._leaves).atexit = False

    def _bucket(self, n: int) -> int:
        if all(layer.window is not None for layer in self._drafter.layers):
            return 0
        b = self.MIN_BUCKET
        while b < n:
            b *= 2
        return min(b, self._cap)

    @staticmethod
    def _spans(
            d: DFlashDrafter,
            pos: Array,
            ar: Array,
            mem: ta.Sequence[Array],
            bucket: int,
    ) -> list[DFlashSpan]:
        ops = d.ops
        arity = ops.kv_arity
        i32 = ops.dtype('i32')
        cap = int(ar.shape[0])

        spans: list[DFlashSpan] = []
        for i, layer in enumerate(d.layers):
            st = tuple(mem[i * arity:(i + 1) * arity])

            if layer.window is None:
                k, v = ops.kv_dense(ops.kv_window(st, bucket), d.dtype)
                spans.append(DFlashSpan(k, v, pos * 0, pos, ar[:bucket]))
                continue

            if cap <= layer.window:
                k, v = ops.kv_dense(st, d.dtype)
                spans.append(DFlashSpan(k, v, pos * 0, pos, ar))
                continue

            # Sliding-window gather over the last `W` context positions `pos - W .. pos - 1` (single fixed shape for
            # all sequence lengths up to `cap`, avoiding mid-conversation recompilation).
            W = layer.window
            at = ops.reshape(pos, (1,)) - W + ar[:W]
            k, v = ops.kv_gather(st, at * ops.cast(at >= 0, i32), d.dtype)
            short = W - pos
            spans.append(DFlashSpan(k[None], v[None], short * ops.cast(short > 0, i32), pos * 0 + W, ar[:W]))

        return spans

    def _draft_fn(self, bucket: int) -> ta.Callable[..., tuple[Array, ...]]:
        ops = self._ops
        d = self._drafter
        sampler = self._sampler
        greedy = sampler.greedy
        V = self._model.cfg.vocab_size
        K_out = self._k
        B = d.cfg.block_size
        i32 = ops.dtype('i32')
        f32 = ops.dtype('f32')
        spans = self._spans

        def fn(tok, pos, noise, temperature, top_p, log_min_p, ar, cos_tab, sin_tab, *mem):
            rows = ops.reshape(pos, (1,)) + ar[:B]
            y, logits = d.block(tok, cos_tab[rows], sin_tab[rows], spans(d, pos, ar, mem, bucket))

            sel = d.selector
            if sel is None:
                logits_k = logits[:K_out]
                if greedy:
                    toks = ops.cast(ops.argmax(logits_k, -1), i32)
                    none = ops.zeros((1,), f32)
                    return (toks, none, none)
                q = ops.softmax(logits_k / temperature, -1)
                toks = ops.cast(sampler.draw(q, noise[:K_out]), i32)
                q_d = Sampler.gather(ops, q, toks)
                return (toks, q, q_d)

            unary, cids, h_gate, succ = sel.prepare(ops, y[:K_out], logits[:K_out])
            toks_list: list[Array] = []
            q_small_list: list[Array] = []
            qds_list: list[Array] = []
            prev = ops.reshape(ops.cast(tok, i32), (1,))
            sel_k = sel.top_k

            for j in range(K_out):
                scores = sel.step_scores(ops, prev, unary[j], h_gate[j], succ[j])  # [1, sel_k]
                if greedy:
                    idx = ops.cast(ops.argmax(scores, -1), i32)  # [1]
                    t = ops.reshape(Sampler.gather(ops, cids[j:j + 1], idx), (1,))
                else:
                    q_small = ops.softmax(scores / temperature, -1)  # [1, sel_k]
                    idx = ops.cast(sampler.draw(q_small, noise[j:j + 1, :sel_k]), i32)  # [1]
                    t = ops.reshape(Sampler.gather(ops, cids[j:j + 1], idx), (1,))
                    q_small_list.append(q_small)
                    qds_list.append(Sampler.gather(ops, q_small, idx))
                toks_list.append(t)
                prev = t

            none = ops.zeros((1,), f32)
            if greedy:
                return (ops.concat(toks_list, 0), none, none)
            q_smalls = ops.concat(q_small_list, 0)  # [K_out, sel_k]
            row_off = ops.reshape(ar[:K_out], (K_out, 1)) * V
            flat_idx = ops.reshape(ops.cast(cids, i32) + row_off, (K_out * sel_k,))
            flat_q = ops.reshape(q_smalls, (K_out * sel_k,))
            q_full = ops.reshape(ops.index_add(ops.zeros((K_out * V,), f32), flat_idx, flat_q), (K_out, V))
            return (
                ops.concat(toks_list, 0),
                q_full,
                ops.concat(qds_list, 0),
            )

        return fn

    def _write_fn(self) -> ta.Callable[..., tuple[Array, ...]]:
        ops = self._ops
        d = self._drafter
        arity = ops.kv_arity

        def fn(hidden, pos, ar, cos_tab, sin_tab, *mem):
            rows = ops.reshape(pos, (1,)) + ar[:hidden.shape[1]]
            out: list[Array] = []
            for i, (k, v) in enumerate(d.remember(hidden, cos_tab[rows], sin_tab[rows])):
                out.extend(ops.kv_write_tokens(tuple(mem[i * arity:(i + 1) * arity]), pos, k, v))
            return tuple(out)

        return fn

    def _fn(
            self,
            key: tuple,
            make: ta.Callable[[], ta.Callable[..., tuple[Array, ...]]],
    ) -> ta.Callable[..., tuple[Array, ...]]:
        if key not in self._fns:
            self._fns[key] = self._ops.capture(self._ops.compile_fn(make()))
        return self._fns[key]

    def propose(self, gen: Generation) -> Drafts | None:
        ops = self._ops
        d = self._drafter
        dec = self._decoder(gen)
        dec.ensure_capacity(max(dec.seq_len + 1, d.cfg.block_size))
        self._sync_capacity(dec)

        n = dec.seq_len
        V = self._model.cfg.vocab_size
        f32 = ops.dtype('f32')
        i32 = ops.dtype('i32')
        greedy = self._sampler.greedy
        bucket = self._bucket(max(n, 1))
        noise_w = d.selector.top_k if d.selector is not None else V

        fn = self._fn(('draft', greedy, bucket), lambda: self._draft_fn(bucket))
        toks, q, q_d = fn(
            ops.cast(check.not_none(gen.pending_arr), i32),
            ops.scalar(n),
            self._draws.noise(self._k, noise_w),
            *self._draws.settings(),
            *d.tables(self._cap),
            *self._mem,
        )

        self.rounds += 1
        self.submitted += self._k
        tokens = ops.copy(toks)
        if greedy:
            return Drafts(
                tokens=tokens,
                q=ops.cast(ops.arange(V)[None, :] == tokens[:, None], f32),
                q_d=ops.zeros((self._k,), f32) + 1,
            )
        return Drafts(
            tokens=tokens,
            q=ops.copy(q),
            q_d=ops.copy(q_d),
        )

    def on_commit(self, gen: Generation, rnd: Round, n: int) -> None:
        ops = self._ops
        dec = self._decoder(gen)
        self._sync_capacity(dec)

        hidden = rnd.verified.hidden
        T = int(hidden.shape[1])
        n0 = dec.seq_len - n

        mem = self._fn(('write', T), self._write_fn)(
            hidden,
            ops.scalar(n0),
            *self._drafter.tables(self._cap),
            *self._mem,
        )
        self._mem = list(mem)

    def export(self, gen: Generation) -> tuple[Array, ...] | None:
        return self.export_at(gen, gen.require_decoder().seq_len)

    def export_at(self, gen: Generation, n: int) -> tuple[Array, ...] | None:
        if n <= 1:
            return None
        return tuple(a for st in self._layers() for a in self._ops.kv_slice(st, n - 1))
