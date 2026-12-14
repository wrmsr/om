# ruff: noqa: N806
"""
The fused kernels (backends/torch_fused.py) against the composed operations they override (ops/base.py), in both
Triton modes: interpreted on the CPU in float32, compiled on CUDA in bf16 and float32.
"""
import numpy as np

from .tritonmodes import triton_modes


##


def _env():
    import torch

    from ..backends.torch import TorchOps

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    dtypes = [torch.float32, torch.bfloat16] if device == 'cuda' else [torch.float32]
    return torch, TorchOps(device, triton=True), device, dtypes


def _close(got, want, tol: float) -> float:
    err = float((got.float() - want.float()).abs().max() / max(1e-6, float(want.float().abs().max())))
    assert err < tol, err
    return err


@triton_modes('interpret', 'compiled')
def test_short_conv():
    torch, ops, device, dtypes = _env()

    from ..backends import torch_fused
    from ..ops.base import Ops

    rng = np.random.default_rng(1)

    def t(a, dtype=torch.float32):
        return torch.from_numpy(np.asarray(a, dtype=np.float32)).to(device).to(dtype)

    for dtype in dtypes:
        for C, K, T in ((40, 4, 1), (40, 4, 2), (300, 4, 3), (64, 3, 5), (2304, 4, 1), (1024, 4, 7)):
            w = t(rng.standard_normal((C, K)) * 0.3)
            hist = None
            # a run of steps, each from the history the one before left: fused and composed side by side
            for step in range(3):
                x = t(rng.standard_normal((1, T, C)), dtype)
                for all_states in (False, True):
                    want_y, want_h = Ops.short_conv(ops, x, hist, w, scale=0.4, all_states=all_states)
                    got_y, got_h = torch_fused.short_conv(x, hist, w, 0.4, all_states)
                    assert got_y.shape == want_y.shape and got_y.dtype == x.dtype, (C, K, T)
                    assert got_h.shape == want_h.shape and got_h.dtype == torch.float32, (C, K, T, all_states)
                    # (a state that holds its own storage and no more: not a view into every row's history)
                    assert got_h.untyped_storage().nbytes() == got_h.numel() * 4, (C, K, T, all_states)
                    _close(got_y, want_y, 2e-5 if dtype == torch.float32 else 1e-2)
                    assert torch.equal(got_h, want_h), (C, K, T, step, all_states)  # (the inputs themselves)
                hist = want_h[-1] if step == 0 else got_h[-1]  # (the last token's, as a commit of all T keeps)


@triton_modes('interpret', 'compiled')
def test_sdpa_window_rel():
    torch, ops, device, dtypes = _env()

    from ..backends import torch_fused
    from ..ops.base import Ops

    rng = np.random.default_rng(4)

    def t(a, dtype=torch.float32):
        return torch.from_numpy(np.asarray(a, dtype=np.float32)).to(device).to(dtype)

    # (H, KV, D, R, window, extent, T, pos): a window not yet full, just full, long full; a term shorter than it
    cases = (
        (4, 2, 16, 4, 12, 12, 1, 3),
        (4, 2, 16, 4, 12, 12, 3, 0),
        (4, 2, 16, 4, 12, 12, 1, 11),
        (6, 2, 16, 4, 12, 7, 4, 40),
        (24, 8, 128, 16, 1024, 1024, 1, 5000),
        (24, 8, 128, 16, 1024, 1024, 8, 700),
    )
    for dtype in dtypes:
        for H, KV, D, R, window, E, T, pos in cases[:(6 if device == 'cuda' else 4)]:
            N = window - 1 + T
            q = t(rng.standard_normal((1, T, H, D)), dtype).transpose(1, 2)  # (as the model makes it: a transpose)
            k = t(rng.standard_normal((1, KV, N, D)), dtype)
            v = t(rng.standard_normal((1, KV, N, D)), dtype)
            rel = t(rng.standard_normal((T, H, R)), dtype)
            rel_proj = t(rng.standard_normal((E, R)) * 0.5, dtype)
            sink = t(rng.standard_normal((1, T, H)) * 2).transpose(1, 2)
            p = torch.full((), pos, dtype=torch.int32, device=device)

            kw = dict(scale=D ** -0.5, rel=rel, rel_proj=rel_proj, sink=sink, window=window)
            want = Ops.sdpa_window_rel(ops, q, k, v, p, **kw)
            bn = 8 if D < 64 else 64
            got = torch_fused.sdpa_window_rel(q, k, v, p, D ** -0.5, rel, rel_proj, sink, window, block_n=bn)
            assert got.shape == want.shape == (1, H, T, D) and got.dtype == q.dtype
            _close(got, want, 5e-5 if dtype == torch.float32 else 3e-2)
            if device == 'cuda':
                assert torch.equal(ops.sdpa_window_rel(q, k, v, p, **kw), got) or D < 64

            # another set of keys under the same softmax, as its partials
            far = (
                t(rng.standard_normal((1, T, H)) * 3).transpose(1, 2).contiguous(),
                t(np.abs(rng.standard_normal((1, T, H))) + 0.5).transpose(1, 2).contiguous(),
                t(rng.standard_normal((1, T, H, D))).transpose(1, 2).contiguous(),
            )
            want = Ops.sdpa_window_rel(ops, q, k, v, p, more=[far], **kw)
            got = torch_fused.sdpa_window_rel(q, k, v, p, D ** -0.5, rel, rel_proj, sink, window, [far], block_n=bn)
            _close(got, want, 5e-5 if dtype == torch.float32 else 3e-2)

    # a prefill's queries: more of them than the backend hands the kernel at a time, over keys that start short of a
    # window, with and without the far set
    if device == 'cuda':
        H, KV, D, R, window, E = 6, 2, 16, 4, 40, 40
        for T, before in ((300, 0), (300, 17), (700, 39)):
            N = before + T
            q = t(rng.standard_normal((1, T, H, D))).transpose(1, 2)
            k = t(rng.standard_normal((1, KV, N + 5, D)))[:, :, 5:]  # (a slice, as a prefill's are)
            v = t(rng.standard_normal((1, KV, N + 5, D)))[:, :, 5:]
            rel = t(rng.standard_normal((T, H, R)))
            rel_proj = t(rng.standard_normal((E, R)) * 0.5)
            sink = t(rng.standard_normal((1, T, H)) * 2).transpose(1, 2)
            p = torch.full((), 1000 + before, dtype=torch.int32, device=device)
            far = (
                t(rng.standard_normal((1, T, H)) * 3).transpose(1, 2).contiguous(),
                t(np.abs(rng.standard_normal((1, T, H))) + 0.5).transpose(1, 2).contiguous(),
                t(rng.standard_normal((1, T, H, D))).transpose(1, 2).contiguous(),
            )
            kw = dict(scale=D ** -0.5, rel=rel, rel_proj=rel_proj, sink=sink, window=window)
            for more in ((), [far]):
                want = Ops.sdpa_window_rel(ops, q, k, v, p, more=more, **kw)
                got = ops.sdpa_window_rel(q, k, v, p, more=more, **kw)
                assert got.shape == want.shape == (1, H, T, D)
                _close(got, want, 5e-5)


@triton_modes('interpret', 'compiled')
def test_kv_append():
    """A step's keys and values into their buffers at a position on the device, as the indexed write puts them."""

    torch, ops, device, dtypes = _env()

    from ..backends import torch_fused

    rng = np.random.default_rng(11)

    def t(a, dtype=torch.float32):
        return torch.from_numpy(np.asarray(a, dtype=np.float32)).to(device).to(dtype)

    for dtype in dtypes:
        for KV, D, L, T, pos in ((2, 16, 40, 1, 0), (2, 16, 40, 3, 37), (8, 128, 300, 5, 123)):
            kbuf, vbuf = t(rng.standard_normal((1, KV, L, D)), dtype), t(rng.standard_normal((1, KV, L, D)), dtype)
            # (as a model makes them: [1, T, KV, D] transposed, and in float32 while the buffers are the model's)
            k = t(rng.standard_normal((1, T, KV, D))).transpose(1, 2)
            v = t(rng.standard_normal((1, T, KV, D))).transpose(1, 2)
            p = torch.full((), pos, dtype=torch.int32, device=device)

            want_k, want_v = kbuf.clone(), vbuf.clone()
            want_k[:, :, pos:pos + T] = k.to(dtype)
            want_v[:, :, pos:pos + T] = v.to(dtype)

            got_k, got_v = kbuf.clone(), vbuf.clone()
            torch_fused.kv_append(got_k, got_v, p, k, v)
            assert torch.equal(got_k, want_k) and torch.equal(got_v, want_v), (dtype, KV, D, T)

            if device == 'cuda':
                st = ops.kv_write_tokens((kbuf.clone(), vbuf.clone()), p, k, v)
                assert torch.equal(st[0], want_k) and torch.equal(st[1], want_v)


@triton_modes('interpret', 'compiled')
def test_short_conv_dynamic():
    torch, ops, device, dtypes = _env()

    from ..backends import torch_fused
    from ..ops.base import Ops

    rng = np.random.default_rng(6)

    def t(a, dtype=torch.float32):
        return torch.from_numpy(np.asarray(a, dtype=np.float32)).to(device).to(dtype)

    for dtype in dtypes:
        for C, K, G, T in ((48, 4, 4, 1), (48, 4, 4, 3), (1024, 4, 8, 1), (1024, 4, 8, 6), (60, 3, 5, 2)):
            w = t(rng.standard_normal((K, C)) * 0.3)
            hist = None
            for step in range(3):
                x = t(rng.standard_normal((1, T, C)), dtype)
                dyn = t(rng.standard_normal((1, T, G, K)) * 0.3)
                for all_states in (False, True):
                    want_y, want_h = Ops.short_conv_dynamic(ops, x, hist, w, dyn, scale=1 / 3, all_states=all_states)
                    got_y, got_h = torch_fused.short_conv(x, hist, w, 1 / 3, all_states, dyn=dyn)
                    assert got_y.shape == want_y.shape and got_y.dtype == x.dtype
                    assert got_h.shape == want_h.shape and torch.equal(got_h, want_h), (C, K, G, T, step, all_states)
                    _close(got_y, want_y, 2e-5 if dtype == torch.float32 else 1e-2)
                hist = got_h[-1]


@triton_modes('interpret', 'compiled')
def test_dense_gemv():
    torch, ops, device, dtypes = _env()

    from ..backends import torch_fused

    rng = np.random.default_rng(7)

    def t(a, dtype=torch.float32):
        return torch.from_numpy(np.asarray(a, dtype=np.float32)).to(device).to(dtype)

    for dtype in dtypes:
        for N, K in ((24, 300), (128, 2304), (3072, 2304), (40, 5000))[:(4 if device == 'cuda' else 2)]:
            w = t(rng.standard_normal((N, K)) / np.sqrt(K), dtype)
            x = t(rng.standard_normal((1, 1, K)), dtype)
            want = torch.nn.functional.linear(x.float(), w.float())
            got = torch_fused.dense_gemv(x, w)
            assert got.shape == (1, 1, N) and got.dtype == dtype
            _close(got, want, 2e-5 if dtype == torch.float32 else 2e-2)
            if device == 'cuda':
                assert torch.equal(ops.linear(x, w), got)

            # a few rows: every row of x against each row of w, loaded once
            if K <= torch_fused.DENSE_ROWS_MAX_K:
                for T in (2, 5, 8):
                    xs = t(rng.standard_normal((T, K)), dtype)
                    want = torch.nn.functional.linear(xs.float(), w.float())
                    got = torch_fused.dense_rows(xs, w)
                    assert got.shape == (T, N) and got.dtype == dtype
                    _close(got, want, 2e-5 if dtype == torch.float32 else 2e-2)
                    if device == 'cuda' and torch_fused.dense_rows_pays(T, N):
                        assert torch.equal(ops.linear(xs.reshape(1, T, K), w), got.reshape(1, T, N))


@triton_modes('interpret', 'compiled')
def test_softmax_topk():
    """Fused float32 softmax + top-K + optional renormalisation matches `Ops.softmax_topk`."""

    torch, ops, device, dtypes = _env()

    from ..backends import torch_fused
    from ..ops.base import Ops

    rng = np.random.default_rng(19)

    for dtype in dtypes:
        cases = ((1, 8, 2), (4, 128, 8), (3, 512, 10))[:(3 if device == 'cuda' else 2)]
        for N, E, K in cases:
            # distinct values (tiny unique offset) so tie-breaking is deterministic across bitonic sort vs argmax
            base = rng.standard_normal((N, E)).astype(np.float32)
            base += np.arange(E, dtype=np.float32) * 1e-4
            x = torch.from_numpy(base).to(device).to(dtype)
            for norm in (True, False):
                want_w, want_i = Ops.softmax_topk(ops, x, K, norm=norm)
                got_w, got_i = torch_fused.softmax_topk(x, K, norm=norm)
                assert got_w.shape == want_w.shape == (N, K) and got_w.dtype == torch.float32
                assert got_i.shape == want_i.shape == (N, K) and got_i.dtype == torch.int64
                if dtype == torch.float32:
                    assert torch.equal(got_i, want_i)
                _close(got_w, want_w, 1e-5)
                if device == 'cuda':
                    op_w, op_i = ops.softmax_topk(x, K, norm=norm)
                    assert torch.equal(op_w, got_w) and torch.equal(op_i, got_i)


@triton_modes('interpret', 'compiled')
def test_sdpa_gathered():
    """Fused gathered sparse attention matches `Ops.sdpa_gathered` including empty tiles and GQA."""

    torch, ops, device, dtypes = _env()

    from ..backends import torch_fused
    from ..ops.base import Ops

    rng = np.random.default_rng(23)

    for dtype in dtypes:
        # Include T=64 on CUDA to exercise single-pass GQA online softmax alongside split-S decode (T=1, 5)
        cases = (
            (4, 2, 1, 32, 64, 20),
            (24, 2, 5, 256, 512, 260),
            (24, 2, 64, 256, 512, 260),
        )[:(3 if device == 'cuda' else 1)]
        for H, KV, T, D, L, S in cases:
            q = torch.from_numpy(rng.standard_normal((1, H, T, D)).astype(np.float32)).to(device).to(dtype)
            kb = torch.from_numpy(rng.standard_normal((1, KV, L, D)).astype(np.float32)).to(device).to(dtype)
            vb = torch.from_numpy(rng.standard_normal((1, KV, L, D)).astype(np.float32)).to(device).to(dtype)
            pos = torch.from_numpy(rng.integers(0, L, size=(T, S), dtype=np.int32)).to(device)
            # Mix valid prefix and all-zero trailing tiles so the zero-tile skip branch is exercised
            ok_np = np.zeros((T, S), dtype=np.float32)
            ok_np[:, :max(4, S // 3)] = 1.0
            ok_np[:, -2:] = 1.0
            ok = torch.from_numpy(ok_np).to(device)
            scale = float(D ** -0.5)

            want = Ops.sdpa_gathered(ops, q, (kb, vb), pos, ok, scale)
            got = torch_fused.sdpa_gathered(q, kb, vb, pos, ok, scale)
            assert got.shape == want.shape == (1, H, T, D) and got.dtype == dtype
            _close(got, want, 2e-5 if dtype == torch.float32 else 2e-2)
            if device == 'cuda':
                assert torch.equal(ops.sdpa_gathered(q, (kb, vb), pos, ok, scale), got)

            if device == 'cuda' and dtype == torch.bfloat16:
                from ..backends.torch import TorchOps

                ops_fp8 = TorchOps('cuda', kv_dtype='fp8')
                fp8_st = ops_fp8.kv_new(kb, vb)
                want_fp8 = Ops.sdpa_gathered(ops_fp8, q, fp8_st, pos, ok, scale)
                got_fp8 = ops_fp8.sdpa_gathered(q, fp8_st, pos, ok, scale)
                assert got_fp8.shape == want_fp8.shape == (1, H, T, D) and got_fp8.dtype == dtype
                _close(got_fp8, want_fp8, 2e-2)

                # Non-contiguous `kv_window` prefix slice (`[:, :, :L // 2]`, stride(1) != L_win * D)
                half = L // 2
                pos_h = pos % half
                win_bf = ops.kv_window((kb, vb), half)
                assert not win_bf[0].is_contiguous()
                _close(ops.sdpa_gathered(q, win_bf, pos_h, ok, scale), Ops.sdpa_gathered(ops, q, win_bf, pos_h, ok, scale), 2e-2)  # noqa: E501
                win_fp8 = ops_fp8.kv_window(fp8_st, half)
                assert not win_fp8[0].is_contiguous()
                _close(ops_fp8.sdpa_gathered(q, win_fp8, pos_h, ok, scale), Ops.sdpa_gathered(ops_fp8, q, win_fp8, pos_h, ok, scale), 2e-2)  # noqa: E501

                # Distinct K/V strides: contiguous K paired with transposed V (`[1, L, KV, D].transpose(1, 2)`)
                vb_t = vb.transpose(1, 2).contiguous().transpose(1, 2)
                assert vb_t.stride(1) != kb.stride(1)
                _close(ops.sdpa_gathered(q, (kb, vb_t), pos, ok, scale), Ops.sdpa_gathered(ops, q, (kb, vb_t), pos, ok, scale), 2e-2)  # noqa: E501
                fp8_t = ops_fp8.kv_new(kb, vb_t)
                _close(ops_fp8.sdpa_gathered(q, fp8_t, pos, ok, scale), Ops.sdpa_gathered(ops_fp8, q, fp8_t, pos, ok, scale), 2e-2)  # noqa: E501


@triton_modes('interpret', 'compiled')
def test_select_at_row():
    """Fused `select_at_row` matches `Ops.select_at` across dtypes, sizes, and in-place `out=` destination."""

    torch, ops, device, dtypes = _env()

    from ..backends import torch_fused

    rng = np.random.default_rng(31)

    for dtype in (*dtypes, torch.int32):
        for shape in ((5, 1, 2), (4, 1, 64, 3), (4, 1, 8, 64, 64)):
            if dtype == torch.int32:
                x = torch.from_numpy(rng.integers(0, 1000, size=shape, dtype=np.int32)).to(device)
            else:
                x = torch.from_numpy(rng.standard_normal(shape).astype(np.float32)).to(device).to(dtype)
            for idx_val in (0, shape[0] - 1):
                i = torch.tensor(idx_val, dtype=torch.int32, device=device)
                want = x[idx_val]
                got = torch_fused.select_at_row(x, i)
                assert got.shape == want.shape and got.dtype == dtype and torch.equal(got, want)
                dst = torch.empty_like(want)
                got_into = torch_fused.select_at_row(x, i, out=dst)
                assert got_into is dst and torch.equal(dst, want)
                if device == 'cuda':
                    assert torch.equal(ops.select_at(x, i), want)
                    dst2 = torch.empty_like(want)
                    res2 = ops.select_at_into(dst2, x, i)
                    assert res2 is dst2 and torch.equal(dst2, want)
