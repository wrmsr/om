"""
The fp8 KV cache (TorchOps kv_dtype='fp8'): the static decoder holds e4m3 codes + scales, kernels and the composed
fallback agree, the whole decode / speculative / prefix-cache machinery runs on the four-array state, snapshots convert
between formats, and the quantization error is small.
"""
import numpy as np

from ..api import generate
from ..arch.loading import load_qwen35
from ..core.cache import Cache
from ..decode.decoder import Decoder
from ..prefix.cache import PrefixCache
from .test_parity import rel_err
from .test_parity import synthetic_source
from .tritonmodes import triton_modes


##


# These tests run the Triton kernels on CPU through Triton's interpreter, whatever the machine. The interpreter cannot
# be switched on in the pytest process, so each body runs in a child process that has it on: see tritonmodes.py.


def _skip() -> bool:
    try:
        import torch  # noqa
    except ImportError:
        print('torch not installed; skipping')
        return True
    return False


@triton_modes('interpret')
def test_fp8_decode():
    if _skip():
        return

    import torch

    from ..backends.torch import TorchOps

    cfg, hf, src = synthetic_source()
    ids = np.random.default_rng(3).integers(0, 256, (1, 24))

    def decode(ops):
        m = load_qwen35(src, ops, dtype='f32', verbose=False)
        cache = Cache(cfg)
        m.forward(ids[:, :12], cache)
        dec = Decoder(m, cache, capacity=64)
        lg = np.concatenate([ops.numpy(dec.step(int(t))) for t in ids[0, 12:]], 0)
        return lg, dec

    ref, _ = decode(TorchOps('cpu'))
    kern, dec = decode(TorchOps('cpu', triton=True, kv_dtype='fp8', capture_mode='static'))
    comp, _ = decode(TorchOps('cpu', triton=False, kv_dtype='fp8', capture_mode='static'))
    assert rel_err(kern, comp) < 1e-5, rel_err(kern, comp)
    assert rel_err(kern, ref) < 5e-2, rel_err(kern, ref)
    arity = [n for _, n in dec.model.state_offsets()]
    assert arity == [2, 2, 2, 4], arity
    o = dec.model.state_offsets()[3][0]
    assert [a.dtype for a in dec.flat[o:o + 4]] == [torch.float8_e4m3fn, torch.float32] * 2
    c = dec.export_cache()
    assert len(c.layers[3]) == 4 and c.layers[3][0].shape[2] == dec.seq_len
    print(f'fp8 decode: kernels == composed ({rel_err(kern, comp):.1e}); vs full precision {rel_err(kern, ref):.1e}')


@triton_modes('interpret', timeout_s=120.)  # ~40s on its own, more beside other workers' children
def test_fp8_spec_and_snapshots():
    """
    Speculative decoding and the prefix cache on fp8 states; an fp8 snapshot resumed by an fp8 decoder equals a
    cold fp8 run, and resumed by a bf16 decoder it converts and runs.
    """

    if _skip():
        return

    from ..backends.torch import TorchOps

    cfg, hf, src = synthetic_source()
    rng = np.random.default_rng(8)
    p1 = rng.integers(0, 256, 7).tolist()
    extra = rng.integers(0, 256, 5).tolist()
    ops = TorchOps('cpu', triton=True, kv_dtype='fp8', capture_mode='static')
    model = load_qwen35(src, ops, dtype='f32', verbose=False, mtp=True)
    pc = PrefixCache(ops, 1 << 30, 1 << 30)
    out1 = generate(model, p1, max_new_tokens=6, spec=3, prefix_cache=pc).tokens
    assert len(out1) == 6 and len(pc.entries) == 2
    p2 = p1 + out1 + extra  # type: ignore
    cold_model = load_qwen35(src, ops, dtype='f32', verbose=False, mtp=True)
    cold = generate(cold_model, p2, max_new_tokens=6, spec=3).tokens
    rw = generate(model, p2, max_new_tokens=6, spec=3, prefix_cache=pc)
    warm = rw.tokens
    assert rw.reused > len(p1) and warm == cold, (warm, cold)
    # the same snapshot read by a bf16 decoder: converted on the way in, runs
    ops16 = TorchOps('cpu', triton=False, capture_mode='static')
    m16 = load_qwen35(src, ops16, dtype='f32', verbose=False, mtp=True)
    pc16 = PrefixCache(ops16, 1 << 30, 1 << 30)
    snap = next(e.snap for e in pc.entries.values() if len(e.snap.tokens) == len(p1))
    pc16.put(snap)
    r16 = generate(m16, p1 + extra, max_new_tokens=6, spec=3, prefix_cache=pc16)
    assert (r16.reused, r16.prompt_tokens) == (len(p1), len(p1) + len(extra)) and len(r16.tokens) == 6
    snap16 = next(e.snap for e in pc16.entries.values() if len(e.snap.tokens) == len(p1) + len(extra))
    assert len(snap16.cache.layers[3]) == 2  # the bf16 decoder's own snapshot is in its format
    print('fp8 spec decode + prefix snapshots OK (fp8 -> fp8 exact, fp8 -> bf16 converts)')


def test_kv_write_tokens():
    """
    A step's positions written at once (TorchOps.kv_write_tokens: one indexed write per buffer) leave exactly the
    buffers the per-position loop does (the seam's default), in both KV formats, at the start, the middle and the end
    of the buffer; nothing else is touched.
    """

    if _skip():
        return

    import torch

    from ..backends.torch import TorchOps
    from ..ops.base import Ops

    torch.manual_seed(0)
    kv_heads, length, dim = 2, 24, 16
    for kv_dtype in ('bf16', 'fp8'):
        ops = TorchOps('cpu', kv_dtype=kv_dtype)
        for n in (1, 4, 7):
            for p in (0, 5, length - n):
                base = ops.kv_new(torch.randn(1, kv_heads, length, dim), torch.randn(1, kv_heads, length, dim))
                k = torch.randn(1, kv_heads, n, dim)
                v = torch.randn(1, kv_heads, n, dim)
                pos = ops.scalar(p)

                want = Ops.kv_write_tokens(ops, tuple(a.clone() for a in base), pos, k, v)  # one position at a time
                got = ops.kv_write_tokens(tuple(a.clone() for a in base), pos, k, v)
                assert len(got) == len(want) == ops.kv_arity
                for g, w in zip(got, want):
                    assert torch.equal(g.float(), w.float()), (kv_dtype, n, p)

                keep = [i for i in range(length) if not p <= i < p + n]
                for g, b0 in zip(got, base):
                    assert torch.equal(g[:, :, keep].float(), b0[:, :, keep].float()), (kv_dtype, n, p)
