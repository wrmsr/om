# ruff: noqa: N803 N806 N812
"""
The Triton int4/int8 GEMV (backends/torch_triton.py) against `TorchQWeight.dequant` + matmul.

Each test runs once per Triton mode, in a child process of its own (see tritonmodes.py): through Triton's numpy
interpreter on CPU, f32 only and slowly, so the shapes are small; and, where there is a GPU, compiled on CUDA, which
also runs the bf16 path.
"""
import numpy as np


try:
    import torch
except ImportError:
    torch = None  # type: ignore[assignment]

from ..arch.loading import load_qwen35
from ..models.qwen.ops.backends import qwen_ops
from ..models.qwen.ops.torchkernels import gdn_kernel_variants
from ..models.qwen.ops.torchkernels import gdn_step
from ..ops.quant import quantize as quantize_np
from .tritonmodes import triton_modes


##


@triton_modes('interpret', 'compiled')
def test_qlinear_kernel():
    from ..backends.torch import TorchOps
    from ..backends.torch_triton import qlinear

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    ops = TorchOps(device)
    rng = np.random.default_rng(0)
    dtypes = [torch.float32] + ([torch.bfloat16] if device == 'cuda' else [])
    for bits in (8, 4):
        for n, k in ((64, 256), (100, 320), (48, 512)):  # N not a multiple of the block; K forcing BLOCK_K 64
            w = (rng.standard_normal((n, k)) * 0.05).astype(np.float32)
            qw = ops.qweight(quantize_np(w, bits, 64), torch.float32)
            for m in (1, 5, 16, 33):
                for dt in dtypes:
                    x = torch.from_numpy(rng.standard_normal((m, k)).astype(np.float32)).to(device=device, dtype=dt)
                    s, b = qw.scale.to(dt), qw.bias.to(dt)
                    y = qlinear(x, qw.q, s, b, bits, 64, qw.shape)
                    ref = x.float() @ qw.dequant(torch.float32).T
                    tol = 1e-4 if dt == torch.float32 else 2e-2
                    err = ((y.float() - ref).abs().max() / ref.abs().max()).item()
                    assert err < tol, (bits, n, k, m, dt, err)
        print(f'int{bits}: kernel matches dequant reference for M in (1, 5, 16, 33)')

    # the FMA formulation (registers, M <= 8) must match too, for both widths and with split-K
    from ..backends.torch_triton import GemvConfig

    for bits in (8, 4):
        w = (rng.standard_normal((72, 512)) * 0.05).astype(np.float32)
        qw = ops.qweight(quantize_np(w, bits, 64), torch.float32)
        for mm in (1, 3, 8):
            x = torch.from_numpy(rng.standard_normal((mm, 512)).astype(np.float32)).to(device)
            ref = x @ qw.dequant(torch.float32).T
            for sk in (1, 2):
                y = qlinear(x, qw.q, qw.scale, qw.bias, bits, 64, qw.shape, config=GemvConfig(32, 128, 4, 2, sk, True))
                assert ((y - ref).abs().max() / ref.abs().max()).item() < 1e-4, ('fma', bits, mm, sk)
    print('FMA GEMV int8/int4, M in (1, 3, 8), split-K 1/2 OK')

    # split-K: partial sums over K slices, then a reduction; must match the single-program result
    w = (rng.standard_normal((40, 1024)) * 0.05).astype(np.float32)
    qw = ops.qweight(quantize_np(w, 4, 64), torch.float32)
    x = torch.from_numpy(rng.standard_normal((3, 1024)).astype(np.float32)).to(device)
    ref = x @ qw.dequant(torch.float32).T
    for sk in (1, 2, 4, 8):
        y = qlinear(x, qw.q, qw.scale, qw.bias, 4, 64, qw.shape, config=GemvConfig(32, 128, 4, 2, sk))
        assert ((y - ref).abs().max() / ref.abs().max()).item() < 1e-4, sk
    print('split-K 1/2/4/8 OK')

    # 3-D activations (B, T, K) and the TorchOps.linear switch
    w = (rng.standard_normal((96, 256)) * 0.05).astype(np.float32)
    qw = ops.qweight(quantize_np(w, 4, 64), torch.float32)
    x = torch.from_numpy(rng.standard_normal((2, 3, 256)).astype(np.float32)).to(device)
    ops.triton = True
    y = ops.linear(x, qw)
    ops.triton = False
    ref = ops.linear(x, qw)
    assert y.shape == (2, 3, 96) and (y - ref).abs().max().item() < 1e-4
    print('TorchOps.linear switch OK')


@triton_modes('interpret', 'compiled')
def test_qgemv_experts_kernel():
    """
    The expert GEMV (Flash-Next's MoE): every row against its own expert of a quantized stack, rows sharing a token's
    input (x_div = k) or not; int8 and int4, N not a multiple of the block, K at both block sizes; against the
    dequantized experts. And TorchOps.expert_linear on such a stack equals it on the dense stack.
    """

    from ..backends.torch import TorchOps
    from ..backends.torch_triton import qgemv_experts

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    ops = TorchOps(device)
    rng = np.random.default_rng(1)
    for bits in (8, 4):
        for n, k in ((96, 256), (40, 192)):
            ws = [(rng.standard_normal((n, k)) * 0.05).astype(np.float32) for _ in range(6)]
            experts = [ops.qweight(quantize_np(w, bits, 64), torch.float32) for w in ws]
            stack = ops.expert_weights([[w] for w in experts])
            for x_div in (1, 3):
                rows = 7 * x_div
                x = torch.from_numpy(rng.standard_normal((rows // x_div, k)).astype(np.float32)).to(device)
                eids = torch.from_numpy(rng.integers(0, 6, rows)).to(device)
                y = qgemv_experts(x, eids.to(torch.int32), stack.q, stack.scale, stack.bias, bits, 64, (n, k), x_div)
                ref = torch.stack([
                    x[r // x_div] @ experts[int(eids[r])].dequant(torch.float32).T
                    for r in range(rows)
                ])
                err = ((y - ref).abs().max() / ref.abs().max()).item()
                assert err < 1e-4, (bits, n, k, x_div, err)

                dense = TorchOps.expert_weights(ops, [[w.dequant(torch.float32)] for w in experts])
                via_ops = ops.expert_linear(x, stack, eids, x_div)
                via_dense = super(TorchOps, ops).expert_linear(x, dense, eids, x_div)
                assert ((via_ops - via_dense).abs().max() / via_dense.abs().max()).item() < 1e-4, (bits, x_div)
    print('expert GEMV int8/int4 == dequantized experts')


@triton_modes('interpret', 'compiled')
def test_fp8_block_experts_and_grouped_mm():
    """
    Native 2-D block-scaled FP8 expert kernels (`fp8_block_gemv_experts`, `fp8_block_dequantize`), 3-D `dequantize`
    for `TorchQExperts`, and `TorchOps.expert_linear_grouped` (with `torch._grouped_mm` on CUDA) for `TorchQExperts`,
    `TorchBlockFp8Experts`, and dense 3-D experts against the exact float32 reference.
    """

    from ..backends.torch import TorchBlockFp8Experts
    from ..backends.torch import TorchOps
    from ..backends.torch_triton import dequantize
    from ..backends.torch_triton import fp8_block_dequantize
    from ..backends.torch_triton import fp8_block_gemv_experts
    from ..ops.microscaled import BlockFp8Weight

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    ops = TorchOps(device)
    rng = np.random.default_rng(17)

    # Test both exact tile multiples (SCALAR_BN=True) and non-power-of-2 / non-32-aligned shapes (SCALAR_BN=False).
    for (n, k, sbn, sbk) in ((128, 256, 128, 128), (96, 192, 32, 64), (72, 192, 24, 64)):
        E = 6
        raw_w = (rng.standard_normal((E, n, k)) * 0.1).astype(np.float32)
        nb = (n + sbn - 1) // sbn
        kb = (k + sbk - 1) // sbk
        scales = rng.uniform(0.005, 0.05, (E, nb, kb)).astype(np.float32)
        s_exp = np.repeat(np.repeat(scales, sbn, axis=1), sbk, axis=2)[:, :n, :k]
        codes_fp8 = torch.from_numpy(raw_w / s_exp).to(torch.float8_e4m3fn)
        bw = BlockFp8Weight(
            codes=codes_fp8.view(torch.uint8).numpy(),
            scale_inv=scales,
            block_n=sbn,
            block_k=sbk,
            shape=(E, n, k),
        )
        ref_w = torch.from_numpy(bw.dequantize()).to(device)

        w_fp8 = ops.block_fp8_experts(bw, torch.float32)
        assert isinstance(w_fp8, TorchBlockFp8Experts)
        assert ops.nbytes(w_fp8) == bw.codes.nbytes + bw.scale_inv.nbytes
        # bits >= 8 keeps native 8-bit FP8 experts as-is without requantizing to int8
        w_fp8_b8 = ops.block_fp8_experts(bw, torch.float32, bits=8)
        assert isinstance(w_fp8_b8, TorchBlockFp8Experts)

        # 2-D and 3-D fp8_block_dequantize
        deq3 = fp8_block_dequantize(w_fp8.codes, w_fp8.scale_inv, sbn, sbk, (n, k), torch.float32)
        assert ((deq3 - ref_w).abs().max() / ref_w.abs().max()).item() < 1e-6, (n, k, sbn, sbk)
        deq2 = fp8_block_dequantize(w_fp8.codes[2], w_fp8.scale_inv[2], sbn, sbk, (n, k), torch.float32)
        assert ((deq2 - ref_w[2]).abs().max() / ref_w[2].abs().max()).item() < 1e-6, (n, k, sbn, sbk)

        # fp8_block_gemv_experts for x_div in (1, 3) and both f32 + bf16 (on CUDA)
        dtypes = [torch.float32] + ([torch.bfloat16] if device == 'cuda' else [])
        for dt in dtypes:
            for x_div in (1, 3):
                rows = 5 * x_div
                x = torch.from_numpy(rng.standard_normal((rows // x_div, k)).astype(np.float32)).to(device=device, dtype=dt)  # noqa: E501
                eids = torch.from_numpy(rng.integers(0, E, rows).astype(np.int32)).to(device)
                y = fp8_block_gemv_experts(x, eids, w_fp8.codes, w_fp8.scale_inv, sbn, sbk, (n, k), x_div=x_div)
                ref = torch.stack([x[r // x_div].float() @ ref_w[int(eids[r])].T for r in range(rows)])
                tol = 1e-4 if dt == torch.float32 else 2e-2
                err = ((y.float() - ref).abs().max() / ref.abs().max()).item()
                assert err < tol, (n, k, sbn, sbk, dt, x_div, err)

                # Grouped path (prefill) on CUDA matches exact reference
                if device == 'cuda':
                    yg = ops.expert_linear_grouped(x, w_fp8, eids, x_div=x_div)
                    err_g = ((yg.float() - ref).abs().max() / ref.abs().max()).item()
                    assert err_g < tol, ('grouped_fp8', n, k, dt, x_div, err_g)

    # 3-D dequantize + grouped_mm for TorchQExperts and dense 3-D weights
    E, n, k = 6, 96, 256
    ws = [(rng.standard_normal((n, k)) * 0.05).astype(np.float32) for _ in range(E)]
    for bits in (4, 8):
        experts = [ops.qweight(quantize_np(w, bits, 64), torch.float32) for w in ws]
        qstack = ops.expert_weights([[w] for w in experts])
        ref_q = torch.stack([e.dequant(torch.float32) for e in experts], 0)
        got_q = dequantize(qstack.q, qstack.scale, qstack.bias, bits, 64, (n, k), torch.float32)
        assert ((got_q - ref_q).abs().max() / ref_q.abs().max()).item() < 1e-5, bits

        if device == 'cuda':
            for dt in (torch.float32, torch.bfloat16):
                x = torch.from_numpy(rng.standard_normal((9, k)).astype(np.float32)).to(device=device, dtype=dt)
                eids = torch.from_numpy(rng.integers(0, E, 27).astype(np.int32)).to(device)
                ref_y = torch.stack([x[r // 3].float() @ ref_q[int(eids[r])].T for r in range(27)])
                tol = 1e-4 if dt == torch.float32 else 2e-2
                yg = ops.expert_linear_grouped(x, qstack, eids, x_div=3)
                assert ((yg.float() - ref_y).abs().max() / ref_y.abs().max()).item() < tol, ('q_grouped', bits, dt)
                yd = ops.expert_linear_grouped(x, ref_q.to(dt), eids, x_div=3)
                assert ((yd.float() - ref_y).abs().max() / ref_y.abs().max()).item() < tol, ('dense_grouped', dt)
    print('block-FP8 experts, 3-D dequantize, and grouped_mm match reference')


@triton_modes('interpret', 'compiled')
def test_dequantize_kernel():
    """
    The fused dequantization (a prefill's dense weights) against TorchQWeight.dequant's composition in float32, for
    int8 and int4, N off the row block, K at each tile width: bitwise equal interpreted, within an ulp compiled (the
    kernel's multiply-add is fused). In bf16 (compiled) it is one rounding from the float32 values where the
    composition, computing in bf16, is three. And TorchOps.linear past the GEMV's row limit goes through it, whole and
    in row chunks.
    """

    from ..backends.torch import TorchOps
    from ..backends.torch_triton import dequantize

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    ops = TorchOps(device)
    rng = np.random.default_rng(2)
    for bits in (8, 4):
        for n, k in ((100, 320), (48, 512), (33, 128)):  # K tiles of 64, 256 and 128
            w = (rng.standard_normal((n, k)) * 0.05).astype(np.float32)
            qw = ops.qweight(quantize_np(w, bits, 64), torch.float32)
            ref = qw.dequant(torch.float32)
            got = dequantize(qw.q, qw.scale, qw.bias, bits, 64, qw.shape, torch.float32)
            if device == 'cuda':
                assert ((got - ref).abs().max() / ref.abs().max()).item() < 1e-6, (bits, n, k)
            else:
                assert torch.equal(got, ref), (bits, n, k)

            if device == 'cuda':
                qb = ops.qweight(quantize_np(w, bits, 64), torch.bfloat16)
                ref = qb.dequant(torch.float32)
                got = dequantize(qb.q, qb.scale, qb.bias, bits, 64, qb.shape, torch.bfloat16)
                e = ((got.float() - ref).abs().max() / ref.abs().max()).item()
                assert e < 4e-3, (bits, n, k, e)  # bf16 keeps 8 bits

                x = torch.from_numpy(rng.standard_normal((40, k)).astype(np.float32)).to(device)  # rows > the GEMV's
                want = x @ qw.dequant(torch.float32).T
                for out in (ops.linear(x, qw), ops._linear_dense(x, qw, chunk_rows=32)):  # noqa
                    assert ((out - want).abs().max() / want.abs().max()).item() < 1e-5, (bits, n, k)
    print('fused dequantize == composed dequant in f32; dense linear through it')


@triton_modes('interpret', 'compiled')
def test_attn_decode_kernel():
    """
    The length-aware decode attention against the composed Ops.sdpa_static: GQA fold order, per-token causal masks for T
    = 1 and 4, several `pos` (including ones that leave most splits without a key block, and one where a query row has
    no allowed key in a block), splits 1 / 4 / 32, and only the positions in use read. And more rows than one program
    holds (32): T = 11 (33 rows: a second block of one row), 16 and 22 (three blocks) -- a long verify step.
    """

    from ..backends.torch import TorchOps
    from ..backends.torch_triton import attn_decode

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    ops = TorchOps(device, triton=False)  # composed reference
    torch.manual_seed(0)
    B, H, KV, D, L = 1, 6, 2, 32, 512
    kbuf = torch.randn(B, KV, L, D, device=device)
    vbuf = torch.randn(B, KV, L, D, device=device)
    ar = ops.arange(L)
    scale = D ** -0.5
    for T in (1, 4):
        q = torch.randn(B, H, T, D, device=device)
        for p in (0, 1, 5, 63, 64, 200, L - T):
            pos = ops.scalar(p)
            ref = ops.sdpa_static(q, kbuf, vbuf, pos, ar, scale)
            for splits in (1, 4, 32):
                out = attn_decode(q, kbuf, vbuf, pos, scale, splits=splits)
                e = ((out - ref).abs().max() / ref.abs().max()).item()
                assert e < 1e-4, (T, p, splits, e)
    compiled = device == 'cuda'  # (the interpreter gets a share it can finish: every program runs in numpy)
    for T in ((11, 16, 22) if compiled else (11, 22)):  # G * T = 33, 48, 66 rows
        q = torch.randn(B, H, T, D, device=device)
        for p in ((0, 5, 200, L - T) if compiled else (5, 200)):
            pos = ops.scalar(p)
            ref = ops.sdpa_static(q, kbuf, vbuf, pos, ar, scale)
            for splits in ((4, 32) if compiled else (4,)):
                out = attn_decode(q, kbuf, vbuf, pos, scale, splits=splits)
                e = ((out - ref).abs().max() / ref.abs().max()).item()
                assert e < 1e-4, (T, p, splits, e)
    # positions past pos + T - 1 are never read: poison them and nothing changes
    q = torch.randn(B, H, 4, D, device=device)
    pos = ops.scalar(100)
    ref = attn_decode(q, kbuf, vbuf, pos, scale)
    kb2 = kbuf.clone()
    vb2 = vbuf.clone()
    kb2[:, :, 104:] = float('nan')
    vb2[:, :, 104:] = float('nan')
    out = attn_decode(q, kb2, vb2, pos, scale)
    assert torch.isfinite(out).all() and torch.equal(out, ref)
    print('length-aware decode attention matches the composed reference (T=1/4/11/16/22, GQA, splits 1/4/32)')


@triton_modes('interpret', 'compiled')
def test_attn_prefill_kernel():
    """
    The flash-attention prefill kernel against the composed Ops.sdpa: GQA, causal with a KV offset, T that is
    not a multiple of the query block, keys spanning several key blocks.
    """

    from ..backends.torch import TorchOps
    from ..backends.torch_triton import attn_prefill

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    ops = TorchOps(device, triton=False)
    torch.manual_seed(1)
    B, H, KV, D = 2, 6, 2, 32
    scale = D ** -0.5
    for past, T in ((0, 1), (0, 70), (37, 5), (37, 130), (200, 64)):
        L = past + T
        q = torch.randn(B, H, T, D, device=device)
        k = torch.randn(B, KV, L, D, device=device)
        v = torch.randn(B, KV, L, D, device=device)
        ref = ops.sdpa(q, k, v, scale, past)
        out = attn_prefill(q, k, v, scale, past)
        e = ((out - ref).abs().max() / ref.abs().max()).item()
        assert e < 1e-4, (past, T, e)

        # the same keys as the first L positions of larger buffers (a prefill into reserved KV): read where they are
        kbuf = torch.cat([k, torch.randn(B, KV, 19, D, device=device)], 2)
        vbuf = torch.cat([v, torch.randn(B, KV, 19, D, device=device)], 2)
        assert not kbuf[:, :, :L].is_contiguous()
        assert torch.equal(attn_prefill(q, kbuf[:, :, :L], vbuf[:, :, :L], scale, past), out), (past, T)
    print('flash-attention prefill kernel matches the composed reference (GQA, KV offset, ragged blocks)')


@triton_modes('interpret', 'compiled')
def test_attn_fp8_kernels():
    """
    Both attention kernels on fp8 e4m3 codes + per-position scales equal the composed references run on the
    dequantized keys and values (the kernels' scale handling is exact), the quantizer is exact to half an e4m3 step, and
    fp8 attention is a bounded perturbation of bf16.
    """

    from ..backends.torch import TorchOps
    from ..backends.torch_triton import attn_decode
    from ..backends.torch_triton import attn_prefill

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    ops = TorchOps(device, triton=False, kv_dtype='fp8')
    torch.manual_seed(2)
    B, H, KV, D, L = 1, 6, 2, 32, 300
    scale = D ** -0.5
    k = torch.randn(B, KV, L, D, device=device) * 3
    v = torch.randn(B, KV, L, D, device=device) * 3
    kq, ks = ops._fp8_quant(k)  # noqa
    vq, vs = ops._fp8_quant(v)  # noqa
    kd = ops._fp8_dequant(kq, ks, torch.float32)  # noqa
    vd = ops._fp8_dequant(vq, vs, torch.float32)  # noqa
    # the quantizer rounds to the nearest e4m3 value: 3 mantissa bits, so every element lands within 1/16 of itself, or
    # within half a subnormal step when it is far below the largest of its row
    for x, xd, xs in ((k, kd, ks), (v, vd, vs)):
        assert ((xd - x).abs() <= x.abs() / 16 * (1 + 1e-5) + xs[..., None] * 2 ** -10).all()
    # decode
    ar = ops.arange(L)
    for T in (1, 4):
        q = torch.randn(B, H, T, D, device=device)
        for p in (0, 70, L - T):
            pos = ops.scalar(p)
            ref = ops.sdpa_static(q, kd, vd, pos, ar, scale)
            out = attn_decode(q, kq, vq, pos, scale, splits=4, ks=ks, vs=vs)
            e = ((out - ref).abs().max() / ref.abs().max()).item()
            assert e < 1e-4, ('decode', T, p, e)
            # Against the unquantized buffers only a loose bound holds: the softmax amplifies the keys' rounding noise
            # wherever the top keys are nearly tied, by an amount that depends on the draw. Measured in pure torch
            # over 262144 random draws shaped like this test's, taking the worst of these six cases: the max-abs
            # error is over 0.1 in 29% of draws and reaches 0.43 (0.106 for this seed on CUDA, 0.073 on CPU), so it
            # is the relative l2 error that is bounded here: median 0.066, 0.21 the largest seen.
            full = ops.sdpa_static(q, k, v, pos, ar, scale)
            e_q = ((out - full).norm() / full.norm()).item()
            assert e_q < 0.3, ('decode vs bf16', T, p, e_q)
    # prefill with an fp8 past
    for past, T in ((0, 50), (100, 37)):
        q = torch.randn(B, H, T, D, device=device)
        ref = ops.sdpa(q, kd[:, :, :past + T], vd[:, :, :past + T], scale, past)
        n = past + T
        out = attn_prefill(q, kq[:, :, :n], vq[:, :, :n], scale, past, ks=ks[:, :, :n], vs=vs[:, :, :n])
        e = ((out - ref).abs().max() / ref.abs().max()).item()
        assert e < 1e-4, ('prefill', past, T, e)
    print('fp8 KV attention kernels match the dequantized references (decode T=1/4, prefill with fp8 past)')


@triton_modes('compiled')
def test_fp8_compiled_write():
    """
    The static-buffer write of fp8 codes under torch.compile, in the eager-first protocol the decode steps use: the
    compiled write equals the eager one, in place, with the same buffer objects out. CUDA only: the compiled write goes
    through inductor's Triton codegen, which cannot store through a dtype view of a step argument (writing the codes
    through a uint8 view of the buffer failed there with 'cannot cast uint8[..] to fp8e4nv'; see
    x/torch_/dtypeviewrepro.py). None of this module's own kernels are involved, but inductor's import of triton fixes
    the process's mode all the same, so this is isolated like the rest.
    """

    from ..backends.torch import TorchOps

    B, KV, L, D = 1, 2, 16, 32
    gen = torch.Generator().manual_seed(0)

    def rows(t):
        # integers e4m3 holds exactly, each row carrying the 448 that pins its scale to 1, so the codes do not depend
        # on how eager torch and Triton round
        x = torch.randint(-15, 16, (B, KV, t, D), generator=gen).to(torch.float32)
        x[..., 0] = 448.0
        return x.to('cuda', torch.bfloat16)

    k0 = rows(3)
    v0 = rows(3)
    ks = [rows(1), rows(1)]  # written at positions 3 and 4
    vs = [rows(1), rows(1)]

    def run(ops):
        state = ops.kv_pad(ops.kv_new(k0, v0), L)

        def write(pos, k, v, *st):
            return ops.kv_write_state(st, pos, k, v)

        step = ops.compile_fn(write)  # with compile on: the first call runs eagerly, the second is the compiled one
        for n, (k, v) in enumerate(zip(ks, vs)):
            out = step(ops.scalar(3 + n), k, v, *state)
            assert all(o is s for o, s in zip(out, state)), n
        return state

    ref = run(TorchOps('cuda', triton=False, kv_dtype='fp8'))
    ops = TorchOps('cuda', triton=False, kv_dtype='fp8', compile=True)
    got = run(ops)
    assert [a.dtype for a in got] == [torch.float8_e4m3fn, torch.float32] * 2
    for i in (0, 2):
        assert torch.equal(got[i].view(torch.uint8), ref[i].view(torch.uint8)), i
        assert torch.allclose(got[i + 1], ref[i + 1], rtol=1e-6), i
        assert not got[i].view(torch.uint8)[:, :, 5:].any(), i  # the padding past the written positions is untouched
    for i, parts in ((0, [k0, *ks]), (2, [v0, *vs])):
        want = torch.cat(parts, 2).float()
        have = ops._fp8_dequant(got[i][:, :, :5], got[i + 1][:, :, :5], torch.float32)  # noqa
        assert torch.allclose(have, want, rtol=1e-5), i
    print('fp8 static-buffer write: compiled == eager, in place')


@triton_modes('interpret', 'compiled')
def test_model_decode_with_kernel():
    """A quantized model's static decode step gives the same logits with and without the kernel."""

    from ..backends.torch import TorchOps
    from ..core.cache import Cache
    from ..decode.decoder import Decoder
    from .test_parity import rel_err
    from .test_parity import synthetic_source

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    cfg, hf, src = synthetic_source()
    ids = np.random.default_rng(5).integers(0, 256, (1, 8))
    outs = []
    for use in (False, True):
        ops = TorchOps(device, triton=use)
        m = load_qwen35(src, ops, dtype='f32', quant='int4', verbose=False)
        cache = Cache(cfg)
        m.forward(ids[:, :5], cache)
        dec = Decoder(m, cache, capacity=16)
        outs.append(np.concatenate([ops.numpy(dec.step(int(t))) for t in ids[0, 5:]], 0))
    e = rel_err(outs[1], outs[0])
    assert e < 1e-4, e
    print(f'int4 model decode: kernel vs dequant path rel err {e:.1e}')


@triton_modes('interpret', 'compiled')
def test_model_prefill_with_kernel():
    """
    A prefill through the fused DeltaNet kernel (TorchOps with Triton runs every chunk's recurrence in it) gives the
    composed chunked path's logits, in one pass and in chunks through the cache; and the state it leaves is the one
    decode continues from.
    """

    from ..backends.torch import TorchOps
    from ..core.cache import Cache
    from ..decode.decoder import Decoder
    from .test_parity import rel_err
    from .test_parity import synthetic_source

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    cfg, hf, src = synthetic_source()
    ids = np.random.default_rng(7).integers(0, 256, (1, 45))  # (the composed path chunks at 64: one padded chunk)

    logits = {}
    steps = {}
    for use in (False, True):
        ops = TorchOps(device, triton=use)
        assert (qwen_ops(ops).gdn_fused_max_t > 45) == use
        m = load_qwen35(src, ops, dtype='f32', verbose=False)
        logits[use] = ops.numpy(m.forward(ids[:, :40]))

        cache = Cache(cfg)
        parts = [ops.numpy(m.forward(ids[:, s:min(s + 13, 40)], cache)) for s in range(0, 40, 13)]
        e = rel_err(np.concatenate(parts, 1), logits[use])
        assert e < 1e-4, (use, 'chunked', e)

        dec = Decoder(m, cache, capacity=64)
        steps[use] = np.concatenate([ops.numpy(dec.step(int(t))) for t in ids[0, 40:]], 0)

        # the same chunks into reserved KV buffers (the attention kernel then reads windows of them): the same state,
        # so decode from it is the same to the bit, in buffers the decoder adopts
        reserved = Cache(cfg)
        last, _ = m.prefill(ids[0, :40].tolist(), reserved, chunk=13, reserve=64)
        e = rel_err(ops.numpy(last)[:, -1], parts[-1][:, -1])
        assert e < 1e-4, (use, 'reserved', e)
        dec = Decoder(m, reserved, capacity=64, consume=True)
        again = np.concatenate([ops.numpy(dec.step(int(t))) for t in ids[0, 40:]], 0)
        assert np.array_equal(again, steps[use]), (use, 'decode after a reserved prefill')

    e = rel_err(logits[True], logits[False])
    assert e < 1e-4, e
    e2 = rel_err(steps[True], steps[False])
    assert e2 < 1e-4, e2
    print(f'prefill through the kernel vs composed: logits rel err {e:.1e}; decode after it {e2:.1e}')


@triton_modes('compiled')
def test_prompt_lengths_do_not_multiply_kernel_variants():
    """
    Triton compiles a kernel variant per combination of its integer arguments' properties ("is 1", "is a multiple of
    16"), a second or two each, wherever it first meets one -- mid-request, for arguments that follow the prompt's
    length. The kernels pin those arguments (torch_triton.ensure_kernels): any number of prefill tokens, rows or past
    positions runs the variant the first one compiled. Only the single-token / single-row forms keep one of their own
    (the decode step's, which every warm-up compiles).
    """

    from ..backends.torch import TorchOps
    from ..backends.torch_triton import kernel_variants
    from ..backends.torch_triton import qlinear

    device = 'cuda'
    ops = TorchOps(device, kv_dtype='fp8')
    torch.manual_seed(0)

    Hk, Hv, dk, dv = 2, 6, 16, 32  # (Hv not a multiple of 16: the batch strides' alignment follows T too)
    A = -torch.rand(Hv, device=device)
    dt = torch.randn(Hv, device=device)

    def recurrence(T):
        gdn_step(
            torch.randn(1, T, Hk, dk, device=device),
            torch.randn(1, T, Hk, dk, device=device),
            torch.randn(1, T, Hv, dv, device=device),
            torch.randn(1, T, Hv, device=device),
            torch.randn(1, T, Hv, device=device),
            A,
            dt,
            torch.zeros(1, Hv, dk, dv, device=device),
            False,
        )

    for T in (9, 16, 17, 32, 48, 300):
        recurrence(T)
        assert gdn_kernel_variants() == 1, T
    recurrence(1)
    assert gdn_kernel_variants() == 2

    H, KV, D = 4, 2, 32
    for T, past in ((18, 36), (16, 0), (17, 0), (40, 1), (64, 16), (33, 17)):
        q = torch.randn(1, H, T, D, device=device, dtype=torch.bfloat16)
        k = torch.randn(1, KV, past + T, D, device=device, dtype=torch.bfloat16)
        ops.sdpa_state(q, ops.kv_new(k, torch.randn_like(k)), D**-0.5, past)
        assert kernel_variants('attn_prefill') == 1, (T, past)

    w = ops.qweight(quantize_np((np.random.default_rng(0).standard_normal((96, 256)) * 0.05).astype(np.float32), 4, 64), torch.bfloat16)  # noqa
    for m in (2, 5, 16, 32, 7):
        x = torch.randn(m, 256, device=device, dtype=torch.bfloat16)
        qlinear(x, w.q, w.scale, w.bias, 4, 64, w.shape)
        assert kernel_variants('gemv') + kernel_variants('gemv_fma') == 1, m
    qlinear(torch.randn(1, 256, device=device, dtype=torch.bfloat16), w.q, w.scale, w.bias, 4, 64, w.shape)
    assert kernel_variants('gemv') + kernel_variants('gemv_fma') == 2
    print('prompt lengths compile no new kernel variants')


@triton_modes('interpret', 'compiled')
def test_attn_window_kernels():
    """
    Sliding-window causal prefill (`attn_prefill(..., window=W)`) and rolling-buffer sliding-window decode
    (`attn_window_decode`) in bf16/f32 and fp8 KV against the composed `Ops.sdpa_window_causal` /
    `Ops.sdpa_window_at` references, including queries spanning the window boundary and multi-token verify (`T > 1`).
    """

    from ..backends.torch import TorchOps
    from ..backends.torch_triton import attn_prefill
    from ..backends.torch_triton import attn_window_decode

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    ops_ref = TorchOps(device, triton=False)
    torch.manual_seed(9)
    B, H, KV, D = 1, 6, 2, 32
    scale = D ** -0.5
    window = 24

    # Windowed causal prefill
    for past, T in ((0, 10), (0, 60), (20, 15), (40, 35)):
        L = past + T
        q = torch.randn(B, H, T, D, device=device)
        k = torch.randn(B, KV, L, D, device=device)
        v = torch.randn(B, KV, L, D, device=device)
        ref = ops_ref.sdpa_window_causal(q, k, v, scale, past, window)
        out = attn_prefill(q, k, v, scale, past, window=window)
        e = ((out - ref).abs().max() / ref.abs().max()).item()
        assert e < 1e-4, ('prefill_window', past, T, e)

    # Rolling-buffer decode: buffer length L > slots, window starting at `base`
    slots = window - 1 + 16
    buf_len = slots + 20
    kbuf = torch.randn(B, KV, buf_len, D, device=device)
    vbuf = torch.randn(B, KV, buf_len, D, device=device)
    ops_fp8 = TorchOps(device, triton=False, kv_dtype='fp8')
    kq, ks = ops_fp8._fp8_quant(kbuf)  # noqa
    vq, vs = ops_fp8._fp8_quant(vbuf)  # noqa
    kd = ops_fp8._fp8_dequant(kq, ks, torch.float32)  # noqa
    vd = ops_fp8._fp8_dequant(vq, vs, torch.float32)  # noqa

    for T in (1, 4, 16):
        q = torch.randn(B, H, T, D, device=device)
        for base_i in (0, 11):
            for p in (0, 5, window - 1, 200):
                base = ops_ref.scalar(base_i)
                pos = ops_ref.scalar(p)
                ref = ops_ref.sdpa_window_at(q, (kbuf, vbuf), base, slots, pos, scale=scale, window=window)
                out = attn_window_decode(q, kbuf, vbuf, base, slots, pos, scale, window, splits=4)
                e = ((out - ref).abs().max() / ref.abs().max()).item()
                assert e < 1e-4, ('decode_window', T, base_i, p, e)

                ref_fp8 = ops_ref.sdpa_window_at(q, (kd, vd), base, slots, pos, scale=scale, window=window)
                out_fp8 = attn_window_decode(q, kq, vq, base, slots, pos, scale, window, splits=4, ks=ks, vs=vs)
                e_fp8 = ((out_fp8 - ref_fp8).abs().max() / ref_fp8.abs().max()).item()
                assert e_fp8 < 1e-4, ('decode_window_fp8', T, base_i, p, e_fp8)

    print('sliding-window prefill and rolling decode kernels match composed references')
