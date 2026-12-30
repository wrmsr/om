# ruff: noqa: N803 N806 N812
import abc
import typing as ta
import weakref

from omcore import check
from omcore import lang

from ..core.cache import Cache
from ..core.errors import Cancelled
from ..core.mixing import StateLayout
from ..core.slab import StepSlab
from ..ops.base import Array
from .rounds import Verified


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


if ta.TYPE_CHECKING:
    from ..core.model import Qwen35


##


def _pow2_at_least(n: int, floor: int = 8) -> int:
    c = floor
    while c < n:
        c *= 2
    return c


class TargetDecoder(lang.Abstract):
    """
    The target model's decode state past the prompt: steps over T tokens at the current position without committing
    (`verify`), then keeps the state after a prefix of them (`commit`). `Decoder` is the fast one (captured static
    steps over fixed-capacity buffers); `FunctionalDecoder` is the reference it is checked against.
    """

    seq_len: int

    @abc.abstractmethod
    def verify(self, toks: Array, *, all_states: bool = True, toks_host: ta.Any = None) -> Verified:
        """
        T tokens ([1, T] int32 on the device) at positions seq_len..seq_len+T-1. With all_states the result can be
        committed at any prefix; without, only whole (which is all a one-token step needs).
        """

        raise NotImplementedError

    @abc.abstractmethod
    def commit(self, verified: Verified, n: int) -> None:
        """Keep the state after the first n tokens of `verified` (0 keeps nothing)."""

        raise NotImplementedError

    @abc.abstractmethod
    def ensure_capacity(self, n: int) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def export_cache(self) -> Cache:
        """The state as a functional `Cache`: exact-length KV, copied."""

        raise NotImplementedError


class Decoder(TargetDecoder):
    """
    Fixed-capacity decode state plus the captured step.

    Built from a `Cache` after prefill: the KV of every attention layer is carried in buffers of `capacity` positions
    (copied into zero-padded ones -- unless the prefill already filled buffers of that size, `Model.prefill`'s
    `reserve`, which are then adopted as they are), the DeltaNet (conv, S) pairs are carried as-is, and the position
    becomes a 0-d device array.
    `step(tok)` runs the captured `decode_fn`; the only host<->device traffic per token is the token id in and the
    logits out. When the sequence reaches capacity the buffers are doubled and the step re-captured.

    Attention over the buffers is length-bucketed: on backends whose `sdpa_static` reads the whole buffer it is
    given (`ops.attn_bucketed`), the step is captured per power-of-two window covering the positions in use, from
    `MIN_BUCKET` up to the capacity, so a decode step's attention cost follows the sequence rather than the
    capacity; a new window is a new (cheap) capture as the sequence crosses each power of two. Backends whose
    attention kernel reads `pos` itself run one step for the whole capacity.
    """

    MIN_BUCKET = 1024

    # the captured steps, by (T, all_states, return_hidden, attention window), and each one's commit by ('settle',
    # that): this decoder's own, or -- with the buffers they were captured against -- the last one's (core/slab.py)
    fns: dict[tuple, ta.Callable[..., tuple[Array, ...]]]

    @staticmethod
    def capacity_for(capacity: int | None, seq_len: int) -> int:
        """The buffer positions a decoder asked for `capacity` allocates when it starts from `seq_len` tokens."""

        c = _pow2_at_least(capacity or (seq_len + 1))
        if c <= seq_len:
            c = _pow2_at_least(seq_len + 1)
        return c

    def __init__(
            self,
            model: Qwen35,
            cache: Cache,
            capacity: int | None = None,
            *,
            consume: bool = False,
            slab: StepSlab | None = None,
    ) -> None:
        """
        From a functional cache's state (a prefill's, a snapshot's), laid out in buffers of `capacity` positions.
        `consume`: the cache is the caller's to give away -- each layer's state is released as soon as it is in its
        buffer, so the exact-length KV and the buffers are never both held whole. At the full 262k window that is
        8.6 GB of fp8 KV (17 at bf16) not held twice, which a 32 GB card cannot afford next to the 27B's weights.

        `slab`: what an earlier decoder left (taken from the model: `take_slab`). If the cache's state already lies in
        its buffers -- the prefill was pointed at them -- this decoder runs the steps captured against them instead of
        capturing its own. Where buffer writes are in place the decoder leaves a slab in its turn when it goes.
        """

        super().__init__()

        if model.ops.taps is not None:
            raise RuntimeError('taps must be off for the static decoder')
        self.model = model
        self.ops = model.ops
        self.seq_len = cache.seq_len
        self.capacity = self.capacity_for(capacity, self.seq_len)
        self._layouts = model.state_layouts()  # each layer's mixer says how its state is carried
        self._flat: list[Array] = []
        self._kept: tuple[Verified, int] | None = None  # a commit not yet made of `_flat` (see `commit`)
        self._host_states: list[ta.Any] = [None] * model.num_host_embeds
        for i, (st, layout) in enumerate(zip(cache.layers, self._layouts)):
            l_ops = model.layer_ops(i)
            if st is None:
                if cache.seq_len:
                    raise ValueError('cache has no state; run a prefill first')
                st = layout.empty(l_ops, model.dtype)  # a decoder starting from nothing (see `prefill`)
                if slab is not None and slab.capacity == self.capacity and i < len(slab.layers):
                    st = layout.reserve(l_ops, st, self.capacity, slab.layers[i])  # ... in the slab's buffers
            elif consume:
                cache.layers[i] = None
            # padded layer by layer, so with `consume` only one layer's state is ever held in both forms
            st = layout.pad(l_ops, layout.adapt(l_ops, st, model.dtype), self.capacity)
            self.flat.extend(st)
            del st
        self._alloc(self.capacity, first=True)

        if slab is not None and slab.capacity == self.capacity and slab.holds(self._buffers()):
            # its steps, with the arrays they are bound to: this decoder's state goes into those
            bound = self._into(slab.state, self._flat)
            if bound is not None:
                self.fns = slab.fns
                self._flat = bound
        del slab  # (taken or not, its buffers are not kept past this decoder's own)

        self._room = self._read_room()  # what the states written in place still take (StateLayout.room), counted down

        self._leaves: StepSlab | None = None
        if self.ops.kv_in_place:
            # kept current (`_alloc`, and wherever the state's arrays change), and put where the next decoder finds it
            # when this one is collected -- which, nothing else holding a generation's decoder, is as its
            # generation ends
            self._leaves = StepSlab(self.capacity, self._buffers(), self.fns)
            self._leaves.state = self._flat
            weakref.finalize(self, model.put_slab, self._leaves).atexit = False

    def _into(self, bound: ta.Sequence[Array] | None, flat: ta.Sequence[Array]) -> list[Array] | None:
        """
        `flat`'s values in the arrays `bound` (`Ops.assign`), if they are laid out alike; None if not. `bound` are
        the arrays captured steps were first run on: a step takes its arguments by copying them into those, so a
        decoder may hold any arrays for a state its steps hand back whole -- but a state a step writes in place
        (a window kept where it runs: core/kvspans.py) is written in the bound array, and the decoder must hold
        that one.
        """

        if bound is None or len(bound) != len(flat):
            return None
        if any(b.shape != f.shape or b.dtype != f.dtype for b, f in zip(bound, flat)):
            return None
        return [b if b is f else self.ops.assign(b, f) for b, f in zip(bound, flat)]

    def _buffers(self) -> list[tuple[Array, ...] | None]:
        """Per layer, the arrays of its state that live in capacity buffers (None for a layer with none)."""

        return [
            layout.buffers(self.model.layer_ops(i), st) or None
            for i, (layout, st) in enumerate(self._layers(self.flat))
        ]

    def _layers(self, flat: ta.Sequence[Array]) -> ta.Iterator[tuple[StateLayout, tuple[Array, ...]]]:
        for (o, n), layout in zip(self.model.state_offsets(), self._layouts):
            yield layout, tuple(flat[o:o + n])

    def _read_room(self) -> int | None:
        rooms = [
            r
            for i, (layout, st) in enumerate(self._layers(self.flat))
            if (r := layout.room(self.model.layer_ops(i), st)) is not None
        ]
        return min(rooms) if rooms else None

    def _make_room(self, T: int) -> None:
        """Before a step of T tokens: room made in the states that are out of it (rarely: once in their room)."""

        if self._room is None or self._room >= T:
            return

        old = self.flat
        new: list[Array] = []
        for i, (layout, st) in enumerate(self._layers(old)):
            new.extend(layout.make_room(self.model.layer_ops(i), st))
        self._set_flat(self._into(old, new) or new)  # (in the arrays the steps are bound to)

        self._room = self._read_room()
        if self._room is not None and self._room < T:
            raise ValueError(f'a step of {T} tokens over states with room for {self._room}')

    # the static prefill's step length: every chunk of a prompt runs as one `PREFILL_T`-token verify step (the last
    # one padded, its pad positions rewritten by the next step before anything reads them), so one captured step
    # serves every prompt. Small enough to capture quickly (its DeltaNet recurrence is sequential per token).
    PREFILL_T: ta.ClassVar[int] = 16

    def prefill(
            self,
            tokens: ta.Sequence[int],
            should_stop: ta.Callable[[], bool] | None = None,
    ) -> tuple[Array, Array]:
        """
        The prompt through the captured step, `PREFILL_T` tokens at a time, committing each chunk (for a backend
        whose `forward` would be scheduled eagerly: `Ops.static_prefill`). Returns what `Qwen35.prefill` returns:
        the last position's logits [B, 1, V] and the final-normed hidden states of every position [B, T, hidden].
        """

        ops = self.ops
        T = self.PREFILL_T

        toks = [int(t) for t in tokens]
        if not toks:
            raise ValueError('nothing to prefill')

        hiddens: list[Array] = []
        last: Array | None = None
        for start in range(0, len(toks), T):
            if should_stop is not None and should_stop():
                raise Cancelled

            chunk = toks[start:start + T]
            n = len(chunk)
            ids = np.asarray(chunk + [chunk[-1]] * (T - n), dtype=np.int32).reshape(1, T)
            verified = self.verify(ops.array(ids), toks_host=ids)

            self.commit(verified, n)

            hidden = verified.hidden[:, :n] if n < T else verified.hidden
            if start + T < len(toks):
                hidden = ops.copy(hidden)  # (the step's outputs are good until it runs again: for the next chunk)
            hiddens.append(hidden)
            last = verified.logits[:, n - 1:n]

        return check.not_none(last), (hiddens[0] if len(hiddens) == 1 else ops.concat(hiddens, 1))

    def _pad_to(self, capacity: int) -> None:
        """Every layer's state in buffers of `capacity` positions (a no-op for fixed-size states and full buffers)."""

        flat: list[Array] = []
        for i, (layout, st) in enumerate(self._layers(self.flat)):
            flat.extend(layout.pad(self.model.layer_ops(i), st, capacity))
        self._set_flat(flat)

    def _alloc(self, capacity: int, first: bool = False) -> None:
        self.capacity = capacity
        if not first:  # (the constructor has laid each layer's state out already, as it took it)
            self._pad_to(capacity)
        self._tables = self.model.decode_tables(capacity)  # (arange(capacity), then the architecture's own)

        self.fns = {}  # by `_key`, and each such step's commit by ('settle', its key)

        leaves: StepSlab | None = getattr(self, '_leaves', None)
        if leaves is not None:  # new buffers, new steps: what this decoder will leave follows
            leaves.capacity = capacity
            leaves.layers = self._buffers()
            leaves.fns = self.fns

    def bucket(self, n: int) -> int:
        """The attention window for a step whose last position is n - 1: 0 (whole buffer) unless the backend buckets."""

        if not self.ops.attn_bucketed:
            return 0
        b = self.MIN_BUCKET
        while b < n:
            b *= 2
        return min(b, self.capacity)

    def _key(self, T: int, all_states: bool, return_hidden: bool) -> tuple[int, bool, bool, int]:
        return (T, all_states, return_hidden, self.bucket(self.seq_len + T))

    def has_step(self, T: int) -> bool:
        """Whether a verify step of T tokens from here is captured already (a draft source may want it built early)."""

        return self._key(T, True, True) in self.fns

    def _fn(self, T: int, all_states: bool, return_hidden: bool) -> ta.Callable[..., tuple[Array, ...]]:
        """The captured step for a given shape and the current attention window, built on first use."""

        key = self._key(T, all_states, return_hidden)
        if key not in self.fns:
            fn = self.model.step_fn(T, all_states, return_hidden, key[3])
            if all_states:
                self.fns[key] = self.ops.capture(fn)
            else:
                # (tokens, *host_embeds, position, tables, state) -> (logits, [hidden,] state): the state goes round
                self.fns[key] = self.ops.capture_carrying(
                    fn,
                    2 if return_hidden else 1,
                    2 + self.model.num_host_embeds + len(self._tables),
                )
        return self.fns[key]

    def tables(self) -> tuple[Array, ...]:
        return self._tables

    def ensure_capacity(self, n: int) -> None:
        if n > self.capacity:
            self._alloc(_pow2_at_least(n))

    def step(self, tok: int | list[int]) -> Array:
        """Process the token at position `seq_len`; returns logits [B, V] float32 for the next position."""

        ops = self.ops

        self.ensure_capacity(self.seq_len + 1)
        self._make_room(1)

        ids = np.asarray([tok] if isinstance(tok, int) else tok, dtype=np.int32).reshape(-1, 1)
        toks = ops.array(ids)
        flat = self.flat
        host_embeds = self.model.prepare_host_embeds(
            toks,
            flat,
            toks_host=ids,
            host_states=self._host_states,
        )
        out = self._fn(1, False, True)(toks, *host_embeds, ops.scalar(self.seq_len), *self.tables(), *flat)

        self._set_flat(list(out[2:]))
        if self._host_states:
            self.model.advance_host_states(self._host_states, ids, 1)
        self.logits_last = out[0][:, 0]  # [B, V]
        self.hidden_last = out[1][:, -1:]  # [B, 1, H]

        self.seq_len += 1
        if self._room is not None:
            self._room -= 1
        return out[0][:, 0]

    def export_cache(self) -> Cache:
        """The functional `Cache` equivalent of the static state: exact-length KV, copied."""

        c = self.model.new_cache()
        c.seq_len = self.seq_len
        for i, (layout, st) in enumerate(self._layers(self.flat)):
            c.layers[i] = layout.export(self.model.layer_ops(i), st, self.seq_len)
        return c

    def verify(self, toks: Array, *, all_states: bool = True, toks_host: ta.Any = None) -> Verified:
        """
        Run T tokens ([1, T] int32 on the device) at positions seq_len.. in one captured step. With all_states the
        DeltaNet entries of the returned state are stacked per token (speculative verify, the static prefill), so a
        commit can keep any prefix. Nothing is committed until `commit`.
        """

        ops = self.ops
        T = toks.shape[1]

        self.ensure_capacity(self.seq_len + T)
        self._make_room(T)

        key = self._key(T, all_states, True)
        toks_np: np.ndarray | None = None
        if self.model.num_host_embeds:
            toks_np = np.asarray(toks_host if toks_host is not None else ops.numpy(toks), dtype=np.int64)
            # Trigger any deferred settle before CPU host-table gathers so GPU settle overlaps host work.
            flat = self.flat
            host_embeds = self.model.prepare_host_embeds(
                toks,
                flat,
                toks_host=toks_np,
                host_states=self._host_states,
            )
        else:
            flat = self.flat
            host_embeds = ()
        out = self._fn(T, all_states, True)(toks, *host_embeds, ops.scalar(self.seq_len), *self.tables(), *flat)

        return Verified(out[0], out[1], list(out[2:]), all_states, key, toks_host=toks_np)

    def commit(self, verified: Verified, n: int) -> None:
        """
        Keep the state after the first n verified tokens (the KV buffers need no rollback: positions past the commit are
        masked by `pos` and overwritten by the next step).
        """

        if n <= 0:
            return

        if not verified.stacked and n != verified.logits.shape[1]:
            raise ValueError('a step without per-token states commits whole')

        # The position moves now; the state is picked out of the step's outputs when it is next asked for (`flat`).
        # A speculative round's commit comes between its read of the device and the next round's first launches --
        # the draft head's refresh and drafts, which need the position and not the state -- and picking a hundred
        # per-token states is a quarter of a millisecond of host time on the 27B that the GPU spent idle; this way
        # it is spent beside those launches' work. (The outputs are the verify step's buffers, good until it runs
        # again, which is what asks.)
        self._settle()  # (an earlier commit's first)
        self._kept = (verified, n)
        self.seq_len += n
        if self._room is not None:
            self._room -= n
        if self._host_states:
            if verified.toks_host is not None:
                self.model.advance_host_states(self._host_states, verified.toks_host, n)
            else:
                self._host_states = [None] * len(self._host_states)

    def _settle(self) -> None:
        kept = self._kept
        if kept is None:
            return
        self._kept = None
        verified, n = kept
        ops = self.ops

        if not verified.stacked:
            # A whole step's state is what the step returned: there is nothing to pick, and nothing to ask the
            # layouts. (Asking each of them all the same was the larger part of a plain token's host time on
            # Inkling 2 -- 48 composite layouts walked a token, a millisecond the device spent waiting.)
            self._flat = list(verified.states)
            if self._leaves is not None:
                self._leaves.state = self._flat
            return

        self._flat = list(self._settle_fn(verified.step, len(verified.states))(
            ops.scalar(n),
            *verified.states,
            *self._flat,
        ))
        if self._leaves is not None:
            self._leaves.state = self._flat

    def _settle_fn(self, step: ta.Any, count: int) -> ta.Callable[..., tuple[Array, ...]]:
        """
        The commit of a step that returned a state per token, as one captured call: `fn(n, *the step's states, *the
        state as it stands) -> the state after the step's first n tokens`, each layer's picked by its layout
        (`StateLayout.commit`) and written into the arrays the decoder already holds -- which are what its captured
        steps are bound to, so the next step finds its arguments in place. One per captured step: it is bound to that
        step's outputs.

        Picked on the host, a round's states were a few hundred small arrays to slice and then to copy one by one
        into the next step's inputs: on Inkling 2 Mini 272 of them (four convolution histories a layer visit, and
        the window of every local layer), 4.5 ms of a round that the target's step itself spent 11 to 21 on.
        """

        key = ('settle', step)
        if key not in self.fns:
            # (nothing of the decoder itself in the function: it is kept with the steps, which outlive the decoder
            # -- and a decoder its own steps held would never be collected, nor leave them to the next)
            ops = self.ops
            layer_ops = [self.model.layer_ops(i) for i in range(len(self._layouts))]
            layouts = list(zip(self.model.state_offsets(), self._layouts, layer_ops))

            def fn(n, *arrays):
                out: list[Array] = []
                n_by_ops: dict[int, Array] = {id(ops): n}
                for (o, k), layout, l_ops in layouts:
                    if not layout.needs_commit():
                        out.extend(arrays[o:o + k])
                        continue
                    n_l = n_by_ops.get(id(l_ops))
                    if n_l is None:
                        n_l = n_by_ops[id(l_ops)] = l_ops.transfer(n)
                    with l_ops.device_scope():
                        out.extend(layout.commit_into(
                            l_ops,
                            tuple(arrays[o:o + k]),
                            tuple(arrays[count + o:count + o + k]),
                            n_l,
                            True,
                        ))
                return tuple(out)

            self.fns[key] = ops.capture_carrying(fn, 0, 1 + count)
        return self.fns[key]

    def _set_flat(self, flat: list[Array], *, invalidate_host: bool = False) -> None:
        self._kept = None
        self._flat = flat
        if invalidate_host and self._host_states:
            self._host_states = [None] * len(self._host_states)
        leaves: StepSlab | None = getattr(self, '_leaves', None)
        if leaves is not None:
            leaves.state = flat

    @property
    def flat(self) -> list[Array]:
        """The state, every layer's arrays in order: what a step takes after the tables."""

        self._settle()
        return self._flat

    @flat.setter
    def flat(self, flat: list[Array]) -> None:
        self._set_flat(flat, invalidate_host=True)

    def snapshot(self) -> tuple[int, list[Array]]:
        """(seq_len, copies of the state) -- the prefix-cache primitive for the static path."""

        return self.seq_len, [self.ops.copy(a) for a in self.flat]

    def restore(self, snap: tuple[int, list[Array]]) -> None:
        self.seq_len, flat = snap
        self.flat = [self.ops.copy(a) for a in flat]

        snap_cap = max(
            (
                cap
                for i, (layout, st) in enumerate(self._layers(self.flat))
                if (cap := layout.capacity(self.model.layer_ops(i), st)) is not None
            ),
            default=0,
        )

        if snap_cap > self.capacity:
            self._alloc(snap_cap)  # snapshot taken after a growth; the step must be re-captured for its shapes
        else:
            self._pad_to(self.capacity)
            if self._leaves is not None:
                self._leaves.layers = self._buffers()

        self._room = self._read_room()


class FunctionalDecoder(TargetDecoder):
    """
    The reference decoder: one `Qwen35.forward` per token on the growing functional cache, keeping a copy of the cache
    after every token so a commit can choose any of them. Slow, obviously right, and backend-agnostic -- what the static
    `Decoder` is checked against (`generate(..., static=False)`, `entrypoints/generate --functional`).
    """

    def __init__(self, model: Qwen35, cache: Cache) -> None:
        super().__init__()

        self.model = model
        self.ops = model.ops
        self.cache = cache
        self.seq_len = cache.seq_len

    def verify(self, toks: Array, *, all_states: bool = True, toks_host: ta.Any = None) -> Verified:
        ops = self.ops
        src = np.asarray(toks_host, dtype=np.int64) if toks_host is not None else ops.numpy(toks)
        ids = [int(t) for t in src.reshape(-1)]

        logits: list[Array] = []
        hidden: list[Array] = []
        caches: list[Cache] = []

        cache = self.cache
        for t in ids:
            cache = cache.snapshot(ops)
            lg, h = self.model.forward(np.asarray([[t]], dtype=np.int32), cache, return_hidden=True)
            logits.append(lg)
            hidden.append(h)
            caches.append(cache)

        return Verified(
            ops.concat(logits, 1),
            ops.concat(hidden, 1),
            caches,
            True,
        )

    def commit(self, verified: Verified, n: int) -> None:
        if n > 0:
            self.cache = verified.states[n - 1]
            self.seq_len = self.cache.seq_len

    def ensure_capacity(self, n: int) -> None:
        pass

    def export_cache(self) -> Cache:
        return self.cache.snapshot(self.ops)
