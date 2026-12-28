# ruff: noqa: N803 N806 N812
"""
Cross-backend parity: the same synthetic model, the same tokens, every backend against the numpy float64 golden.

  * per-layer taps (embed, each block's mixer and output, final norm, logits) agree to f32 precision
  * cached incremental decode == one-shot forward, per backend
  * quantized weights: each backend's `qweight` + `linear` / `embedding` reproduce numpy's dequant exactly (f32), and
    each backend's own on-device `quantize` lands within int8 rounding of numpy's
  * whole-model quantized forward agrees across backends
"""
import pathlib
import tempfile
import typing as ta

import numpy as np

from ..api import generate
from ..arch.loading import load_qwen35
from ..core.cache import Cache
from ..models.qwen.core.config import Qwen35Config
from ..models.qwen.core.mtp import MtpHead
from ..models.qwen.load.sources import GGUFSource
from ..models.qwen.ops.backends import qwen_ops
from ..ops.base import Ops
from ..ops.quant import quantize as quantize_np
from ..ops.reference import NumpyOps
from .test_synthetic import CFG
from .test_synthetic import make_hf_params
from .test_synthetic import write_gguf


##


# tinygrad stays out of the default run, for three reasons. Its captures take minutes where a test is given one: the
# eight tests of this file are three minutes on its CPU device, Inkling 2's and its drafter's tens of them. A
# tinygrad other than the one the backend is written against (the `tinygrad_` submodule's revision) fails past the
# import, where nothing skips it: the 0.14.0 release constructs the backend and then raises a TypeError from the
# first array read back. And two processes on its GPU runtime share one small mapping budget (README.md). To run it,
# take it out of this set -- and put 'torch' in, for the tests that take only the leading backend -- and give pytest
# the checkout and the time:
#
#   DEV=CPU PARALLEL=2 PYTHONPATH=tinygrad_ ./python -m pytest omllm/local/tests/test_parity.py \
#       -p no:cacheprovider --timeout=7200 --session-timeout=86400
DISABLED_BACKENDS: ta.Any = {
    # 'torch',
    # 'mlx',
    'tinygrad',
}


def backends() -> list[Ops]:
    out: list[Ops] = []

    if 'torch' not in DISABLED_BACKENDS:
        try:
            from ..backends.torch import TorchOps

            out.append(TorchOps('cpu'))
        except ImportError:
            print('torch not installed; skipping')

    if 'mlx' not in DISABLED_BACKENDS:
        try:
            from ..backends.mlx import MlxOps

            out.append(MlxOps())
        except ImportError:
            print('mlx not installed; skipping')

    if 'tinygrad' not in DISABLED_BACKENDS:
        try:
            from ..backends.tinygrad import TinygradOps

            out.append(TinygradOps())
        except ImportError:
            print('tinygrad not installed; skipping')

    return out


def leading_backends() -> list[Ops]:
    """
    For a test too long to run on every backend: the first that imports, and MLX wherever it is installed -- it runs
    on Macs alone, and where torch is installed beside it, it would never be the first.
    """

    out = backends()
    return [*out[:1], *(ops for ops in out[1:] if ops.name.startswith('mlx'))]


def rel_err(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.abs(a - b).max() / (np.abs(b).max() + 1e-12))


def synthetic_source() -> tuple[Qwen35Config, dict, GGUFSource]:
    tmp = pathlib.Path(tempfile.mkdtemp())
    cfg = Qwen35Config(**CFG)  # type: ignore
    hf = make_hf_params(cfg)
    write_gguf(tmp / 'tiny.gguf', cfg, hf, quantize=False)
    return cfg, hf, GGUFSource(tmp / 'tiny.gguf')


##


def test_forward_parity():
    cfg, hf, src = synthetic_source()
    ids = np.random.default_rng(0).integers(0, 256, (2, 9))

    gold_ops = NumpyOps()
    gold_ops.taps = {}
    gold = load_qwen35(src, gold_ops, dtype='f32', verbose=False)
    gold.forward(ids)
    gold_taps = gold_ops.taps

    for ops in backends():
        ops.taps = {}
        model = load_qwen35(src, ops, dtype='f32', verbose=False)
        model.forward(ids)
        assert set(ops.taps) == set(gold_taps), (ops.name, set(ops.taps) ^ set(gold_taps))
        worst = ('', 0.0)
        for name in gold_taps:
            e = rel_err(ops.taps[name], gold_taps[name])
            assert e < 2e-4, (ops.name, name, e)
            if e > worst[1]:
                worst = (name, e)
        print(f'{ops.name}: {len(gold_taps)} taps match golden (worst {worst[0]} rel err {worst[1]:.1e})')
        ops.taps = None

        # cached incremental decode == one-shot, against the golden
        cache = Cache(cfg)
        parts = [ops.numpy(model.forward(ids[:, :4], cache))]
        for t in range(4, ids.shape[1]):
            parts.append(ops.numpy(model.forward(ids[:, t:t + 1], cache)))
        inc = np.concatenate(parts, axis=1)
        e = rel_err(inc, gold_taps['logits'])
        assert e < 2e-4, (ops.name, e)
        # snapshot / prefix reuse
        snap = Cache(cfg)
        model.forward(ids[:, :5], snap)
        snap2 = snap.snapshot(ops)
        a = ops.numpy(model.forward(ids[:, 5:], snap))
        b = ops.numpy(model.forward(ids[:, 5:], snap2))
        assert np.abs(a - b).max() < 1e-5
        print(f'{ops.name}: incremental decode + snapshot OK (rel err {e:.1e})')


def test_gated_delta_stability():
    """
    The chunked form must stay accurate where the WY inverse is ill-conditioned: identical keys, beta = 1, no decay (a
    repeated token). The Neumann-product inverse it used to compute was off by 1e6 there even in float64; forward
    substitution is as stable as the recurrence.
    """

    ops = NumpyOps(precision='float32')
    rng = np.random.default_rng(0)
    B, H, T, dk, dv = 1, 2, 256, 32, 32
    base = rng.standard_normal(dk).astype(np.float32)
    base /= np.linalg.norm(base)
    k = np.broadcast_to(base, (B, H, T, dk)).copy()
    q = (rng.standard_normal((B, H, T, dk)) * dk ** -0.5).astype(np.float32)
    v = rng.standard_normal((B, H, T, dv)).astype(np.float32)
    g = np.zeros((B, H, T), np.float32)
    beta = np.ones((B, H, T), np.float32)
    s0 = np.zeros((B, H, dk, dv), np.float32)
    o_rec, s_rec = qwen_ops(ops).gated_delta_recurrent(q, k, v, g, beta, s0)
    o_ch, s_ch = qwen_ops(ops).gated_delta_chunked(q, k, v, g, beta, s0)
    assert np.isfinite(o_ch).all() and np.isfinite(s_ch).all()
    e = np.abs(o_ch - o_rec).max() / np.abs(o_rec).max()
    assert e < 1e-4, e
    print(f'chunked DeltaNet on identical keys / beta 1 / no decay: rel err {e:.1e} (float32)')


def test_gated_delta_parity():
    """
    Chunked (several chunks, padded tail, non-zero initial state) == the numpy f64 recurrence, per backend; and
    `gated_delta` dispatches to the recurrence for T == 1.
    """

    rng = np.random.default_rng(3)
    B = 2
    H = 4
    T = 150
    d = 16
    q = rng.standard_normal((B, H, T, d))
    q /= np.linalg.norm(q, axis=-1, keepdims=True) * d**0.5
    k = rng.standard_normal((B, H, T, d))
    k /= np.linalg.norm(k, axis=-1, keepdims=True)
    v = rng.standard_normal((B, H, T, d))
    g = -rng.random((B, H, T)) * 2
    beta = rng.random((B, H, T))
    s0 = rng.standard_normal((B, H, d, d)) * 0.3

    gold_ops = NumpyOps()
    ins = [gold_ops.array(x) for x in (q, k, v, g, beta, s0)]
    gold_out, gold_state = qwen_ops(gold_ops).gated_delta_recurrent(*ins)
    for chunk in (64, 16, 7):
        out, state = qwen_ops(gold_ops).gated_delta_chunked(*ins, chunk)  # type: ignore
        assert rel_err(out, gold_out) < 1e-12 and rel_err(state, gold_state) < 1e-12, chunk

    for ops in backends():
        f32 = ops.dtype('f32')
        ins = [ops.array(x, f32) for x in (q, k, v, g, beta, s0)]
        out, state = qwen_ops(ops).gated_delta(*ins)
        e_out, e_state = rel_err(ops.numpy(out), gold_out), rel_err(ops.numpy(state), gold_state)
        assert e_out < 2e-5 and e_state < 2e-5, (ops.name, e_out, e_state)
        out1, state1 = qwen_ops(ops).gated_delta(*[
            x[:, :, :1] if x.ndim in (3, 4) and x.shape[2] == T else x
            for x in ins
        ])
        g1 = qwen_ops(gold_ops).gated_delta_recurrent(*[
            x[:, :, :1] if x.ndim in (3, 4) and x.shape[2] == T else x
            for x in [gold_ops.array(y) for y in (q, k, v, g, beta, s0)]
        ])
        assert rel_err(ops.numpy(out1), g1[0]) < 2e-5 and rel_err(ops.numpy(state1), g1[1]) < 2e-5, ops.name
        print(f'{ops.name}: chunked gated delta vs f64 recurrence: out {e_out:.1e}, state {e_state:.1e}')


def test_static_decode_parity():
    """
    The captured fixed-capacity decode step == the functional cached decode == the numpy golden one-shot forward, per
    backend, including a capacity doubling mid-sequence and snapshot/restore.
    """

    from ..decode.decoder import Decoder

    cfg, hf, src = synthetic_source()
    ids = np.random.default_rng(4).integers(0, 256, (1, 14))
    n_prompt = 5
    gold = load_qwen35(src, NumpyOps(), dtype='f32', verbose=False)
    gold_logits = gold.forward(ids)[0]  # [T, V]

    for ops in backends():
        if getattr(ops, 'capture_mode', None) == 'auto' and ops.name.endswith('cpu'):
            ops.capture_mode = 'static'  # type: ignore  # exercise the CUDA-graph static-input protocol without a GPU
        model = load_qwen35(src, ops, dtype='f32', verbose=False)
        cache = Cache(cfg)
        model.forward(ids[:, :n_prompt], cache)
        dec = Decoder(model, cache, capacity=8)  # 5 prompt tokens; grows past 8 partway through
        got = []
        for t in range(n_prompt, ids.shape[1]):
            if t == n_prompt + 2:
                snap = dec.snapshot()
            got.append(ops.numpy(dec.step(int(ids[0, t]))))
        got = np.concatenate(got, 0)  # type: ignore  # logits after tokens n_prompt .. T-1
        e = rel_err(got, gold_logits[n_prompt:])  # type: ignore
        assert e < 2e-4, (ops.name, e)
        # restore the snapshot and re-run the tail: identical
        dec.restore(snap)
        again = [ops.numpy(dec.step(int(ids[0, t]))) for t in range(n_prompt + 2, ids.shape[1])]
        assert np.abs(np.concatenate(again, 0) - got[2:]).max() < 1e-5, ops.name
        print(f'{ops.name}: static decode step vs golden rel err {e:.1e} (capacity grew to {dec.capacity})')

        # generate() static path == generate() functional path
        a = generate(model, ids[0, :n_prompt].tolist(), max_new_tokens=6, static=True).tokens
        b = generate(model, ids[0, :n_prompt].tolist(), max_new_tokens=6, static=False).tokens
        assert a == b, (ops.name, a, b)
        if hasattr(ops, 'capture_mode'):
            ops.capture_mode = 'auto'


def test_attention_buckets():
    """
    On backends that bucket the attention window, a step is captured per power of two and the sequence crosses several
    of them: results must equal the golden throughout, and the captured steps must be exactly the buckets visited.
    (MIN_BUCKET is lowered so the synthetic model crosses buckets in a few tokens.)
    """

    from ..decode.decoder import Decoder

    cfg, hf, src = synthetic_source()
    gold = load_qwen35(src, NumpyOps(), dtype='f32', verbose=False)
    ids = np.random.default_rng(9).integers(0, 256, (1, 40))
    gl = gold.forward(ids)
    saved = Decoder.MIN_BUCKET
    Decoder.MIN_BUCKET = 8
    try:
        for ops in backends():
            if not ops.attn_bucketed:
                continue
            if getattr(ops, 'capture_mode', None) == 'auto' and ops.name.endswith('cpu'):
                ops.capture_mode = 'static'  # type: ignore
            model = load_qwen35(src, ops, dtype='f32', verbose=False)
            cache = Cache(cfg)
            model.forward(ids[:, :5], cache)
            dec = Decoder(model, cache, capacity=64)
            outs = [ops.numpy(dec.step(int(t))) for t in ids[0, 5:]]
            lg = np.concatenate(outs, 0)
            e = rel_err(lg, gl[0, 5:])
            assert e < 1e-4, (ops.name, e)
            buckets = sorted({k[3] for k in dec.fns})
            assert buckets == [8, 16, 32, 64], (ops.name, buckets)
            if hasattr(ops, 'capture_mode'):
                ops.capture_mode = 'auto'
            print(f'{ops.name}: bucketed decode == golden across windows {buckets} (rel err {e:.1e})')
    finally:
        Decoder.MIN_BUCKET = saved


def test_spec_decode_parity():
    """
    Speculative decoding must reproduce plain greedy decoding token for token whatever the drafts are. Checked with the
    real (random, hence useless) draft head, and with an oracle draft function that returns the true continuation
    corrupted at a chosen index so every acceptance length 0..k gets exercised -- that pins down verify, commit
    (DeltaNet state selection, KV masking) and the draft-head refresh. Also: the draft head's static step == its
    functional pass.
    """

    from ..decode.decoder import Decoder
    from ..decode.observers import Observer
    from ..spec.oracle import OracleDraftSource

    class Rounds(Observer):
        def __init__(self):
            super().__init__()
            self.accepted = []

        def on_prefill(self, gen):
            pass

        def on_round(self, gen, rnd, kept):
            self.accepted.append(rnd.accepted)

    cfg, hf, src = synthetic_source()
    prompt: ta.Any = np.random.default_rng(6).integers(0, 256, 6).tolist()
    n_new = 24
    k = 3
    for ops in backends():
        if getattr(ops, 'capture_mode', None) == 'auto' and ops.name.endswith('cpu'):
            ops.capture_mode = 'static'  # type: ignore
        model = load_qwen35(src, ops, dtype='f32', verbose=False, mtp=True)
        ref = generate(model, prompt, max_new_tokens=n_new, static=True).tokens
        full = prompt + ref

        # (a) the real draft head, full and restricted-vocabulary drafting
        out = generate(model, prompt, max_new_tokens=n_new, spec=k).tokens
        assert out == ref, (ops.name, out, ref)
        out = generate(model, prompt, max_new_tokens=n_new, spec=k, draft_vocab=64).tokens
        assert out == ref, (ops.name, 'draft_vocab', out, ref)

        # (b) oracle drafts, corrupted at index m in turn: exactly m drafts must be accepted each round
        pattern = [3, 0, 1, 2, 3, 3]
        expected: list[int] = []

        def oracle(ids, kk):
            n = len(ids) - 1  # the pending token's position
            assert ids[-1] == full[n], (n, ids[-1], full[n])
            d = list(full[n + 1:n + 1 + kk])
            d += [0] * (kk - len(d))
            m = pattern[len(expected) % len(pattern)]
            if m < kk:
                d[m] = (d[m] + 1) % cfg.vocab_size
            expected.append(min(m, len(full) - n - 1))
            return d

        rounds = Rounds()
        res = generate(
            model,
            prompt,
            max_new_tokens=n_new,
            spec=k,
            draft=OracleDraftSource(ops, vocab_size=cfg.vocab_size, k=k, fn=oracle),
            observers=[rounds],
        )
        assert rounds.accepted == expected, (ops.name, rounds.accepted, expected)
        assert res.tokens == ref, (ops.name, res.tokens, ref)
        print(f'{ops.name}: spec decode == greedy (real head + oracle drafts; {res.rounds} oracle rounds, '
              f'{res.accepted} accepted)')

        # (c) draft-head static step vs functional pass over the same 4 entries from an empty cache
        mtp = model.mtp
        assert isinstance(mtp, MtpHead)
        T = 4
        toks = np.array([full[1:1 + T]], dtype=np.int32)
        cache = Cache(cfg)
        _, hid = model.forward(np.array([full[:T]]), cache, return_hidden=True)
        f_logits, f_d, (fk, fv) = mtp.prefill(toks, hid, 0)
        dec = Decoder(model, cache, capacity=len(full) + k + 2)
        B, KV, _, D = fk.shape
        zeros = ops.zeros((B, KV, dec.capacity, D), fk.dtype)
        fn = mtp.step_fn(T)
        s_logits, s_d, sk, sv = fn(ops.array(toks), hid, ops.scalar(0), *dec.tables(), zeros, ops.copy(zeros))
        assert rel_err(ops.numpy(s_logits), ops.numpy(f_logits)) < 2e-5, ops.name
        assert rel_err(ops.numpy(s_d), ops.numpy(f_d)) < 2e-5, ops.name
        assert rel_err(ops.numpy(sk[:, :, :T]), ops.numpy(fk)) < 2e-5, ops.name
        if hasattr(ops, 'capture_mode'):
            ops.capture_mode = 'auto'


def test_qweight_parity():
    rng = np.random.default_rng(1)
    w = (rng.standard_normal((96, 256)) * 0.05).astype(np.float32)
    x = (rng.standard_normal((2, 5, 256)) * 0.5).astype(np.float32)
    ids = np.array([[3, 95], [0, 42]])
    for bits in (8, 4):
        qw = quantize_np(w, bits, 64)
        ref_w = qw.dequantize()
        ref_y = x @ ref_w.T
        for ops in backends():
            f32 = ops.dtype('f32')
            bw = ops.qweight(qw, f32)
            y = ops.numpy(ops.linear(ops.array(x), bw))
            e = rel_err(y, ref_y)
            assert e < 1e-5, (ops.name, bits, e)
            emb = ops.numpy(ops.embedding(ops.array(ids), bw, f32))
            assert np.allclose(emb, ref_w[ids], atol=1e-6), (ops.name, bits)
            # the backend's own quantizer should agree with numpy's up to rounding ties
            own = ops.quantize(w, bits, 64, f32)
            y2 = ops.numpy(ops.linear(ops.array(x), own))
            e2 = rel_err(y2, ref_y)
            assert e2 < (0.02 if bits == 8 else 0.15), (ops.name, bits, e2)
            print(f'{ops.name} int{bits}: adopted qweight rel err {e:.1e}; own quantizer rel err {e2:.1e}')


def test_model_quant_parity():
    cfg, hf, src = synthetic_source()
    ids = np.random.default_rng(2).integers(0, 256, (1, 7))
    gold = load_qwen35(src, NumpyOps(), dtype='f32', quant='int8', verbose=False)
    gl = gold.forward(ids)
    for ops in backends():
        m = load_qwen35(src, ops, dtype='f32', quant='int8', verbose=False)
        lg = ops.numpy(m.forward(ids))
        e = rel_err(lg, gl)
        assert e < 0.05, (ops.name, e)  # backends use their own quantizer; only rounding ties differ
        print(f'{ops.name} int8 model vs numpy int8 model: rel err {e:.1e}')
