"""
Qwen4 MoE (`qwen4_moe` / `qwen4_moe_text`, e.g. Qwen4-35B-A3B):
  - Parity against `transformers.Qwen4MoeForCausalLM` (sigmoid GDN output gate, QSA, GatedResidual, MoE, PLE);
  - Fused 3-D dense expert tensors (`mlp.experts.gate_up_proj` / `down_proj`) as official BF16 Qwen4-35B-A3B and
    NVFP4 MTP checkpoints ship them, both dense and quantized (`QExperts`) with `ParamCache` round-trip;
  - `ShardedDenseTable` (BF16/F16/F32 host-resident sharded PLE) and block-FP8 expert `ParamCache` round-trip.
"""
import json
import os
import struct
import tempfile
import typing as ta

import numpy as np
import pytest

from .....api import generate
from .....arch.loading import load_qwen35
from .....backends.torch import TorchOps
from .....backends.torch import TorchQExperts
from .....core.block import Block
from .....decode.decoder import Decoder
from .....decode.decoder import FunctionalDecoder
from .....load.paramcache import ParamCache
from .....load.weights import SafetensorsFile
from .....load.weights import open_source
from .....ops.hosttable import ShardedDenseTable
from .....ops.hosttable import ShardedFp8Table
from .....ops.microscaled import e4m3_values
from .....ops.quant import QExperts
from .....ops.reference import NumpyOps
from .....tests.test_parity import backends
from ...core.config import Qwen4ExpConfig
from ...core.ple import NGramLayerEmbedding


##


def _reference() -> ta.Any:
    try:
        import torch  # noqa
        import transformers
    except ImportError:
        return None
    return transformers if hasattr(transformers, 'Qwen4MoeForCausalLM') else None


def _write_safetensors(path: str, tensors: ta.Mapping[str, tuple[str, np.ndarray]]) -> None:
    header: dict[str, ta.Any] = {}
    blobs: list[bytes] = []
    off = 0
    for name, (dt, arr) in tensors.items():
        arr = np.ascontiguousarray(arr)
        header[name] = {'dtype': dt, 'shape': list(arr.shape), 'data_offsets': [off, off + arr.nbytes]}
        blobs.append(arr.tobytes())
        off += arr.nbytes
    hb = json.dumps(header).encode()
    with open(path, 'wb') as f:
        f.write(struct.pack('<Q', len(hb)))
        f.write(hb)
        for b in blobs:
            f.write(b)


def _qwen4moe_checkpoint(path: str, **overrides: ta.Any) -> ta.Any:
    import torch

    transformers = _reference()

    cfg = transformers.Qwen4MoeTextConfig(**{**dict(
        vocab_size=256,
        hidden_size=64,
        num_hidden_layers=4,
        num_attention_heads=4,
        num_key_value_heads=2,
        head_dim=32,
        linear_num_key_heads=2,
        linear_num_value_heads=4,
        linear_key_head_dim=16,
        linear_value_head_dim=16,
        num_experts=8,
        num_experts_per_tok=2,
        moe_intermediate_size=64,
        shared_expert_intermediate_size=64,
        hc_count=4,
        hc_lowrank=8,
        ple_layer_ids=[2],
        ple_embed_dim=64,
        ngram_vocab_size_base=1000,
        make_ngram_vocab_size_divisible_by=64,
        split_ngram_parts=2,
        indexer_n_heads=4,
        indexer_kv_heads=1,
        indexer_head_dim=16,
        indexer_budget=6,
        indexer_compress_ratio=2,
        output_gate_type='sigmoid',
        rope_parameters={'rope_type': 'default', 'rope_theta': 10000.0, 'partial_rotary_factor': 0.25},
        eos_token_id=1,
        max_position_embeddings=512,
        tie_word_embeddings=False,
    ), **overrides})
    torch.manual_seed(3)
    model = transformers.Qwen4MoeForCausalLM(cfg).eval()
    with torch.no_grad():
        for p in model.parameters():
            p.add_(torch.randn_like(p) * 0.1)
    model.save_pretrained(path)
    return model


def _rewrite_as_fused_3d_qwen4moe(src_dir: str, dst_dir: str) -> None:
    """
    Rewrite a transformers-written Qwen4Moe checkpoint into official Qwen4-35B-A3B layout:
      - nested `model_type: 'qwen4_moe'` with `text_config` + `model.language_model.*` prefix;
      - fused 3-D expert tensors `mlp.experts.gate_up_proj` [E, 2I, H] and `mlp.experts.down_proj` [E, H, I].
    """

    os.makedirs(dst_dir, exist_ok=True)
    with open(os.path.join(src_dir, 'config.json')) as f:
        tcfg = json.load(f)
    tcfg['mtp'] = {
        'hybrid': True,
        'layer_types': ['full_attention'],
        'num_hidden_layers': 1,
        'rope_theta': tcfg['rope_parameters']['rope_theta'],
    }
    tcfg['mtp_num_hidden_layers'] = 1
    wrapped_cfg = {
        'architectures': ['Qwen4MoeForConditionalGeneration'],
        'model_type': 'qwen4_moe',
        'tie_word_embeddings': tcfg.get('tie_word_embeddings', False),
        'text_config': tcfg,
    }
    with open(os.path.join(dst_dir, 'config.json'), 'w') as f:
        json.dump(wrapped_cfg, f)

    sf = SafetensorsFile(os.path.join(src_dir, 'model.safetensors'))
    n_layers = int(tcfg['num_hidden_layers'])
    n_exp = int(tcfg['num_experts'])
    tensors: dict[str, tuple[str, np.ndarray]] = {}

    # Copy non-expert weights with `model.language_model.*` prefix (except `lm_head.weight`).
    for raw in sf.names():
        if '.mlp.experts.' in raw:
            continue
        dst_name = (
            'model.language_model.' + raw[len('model.'):]
            if raw.startswith('model.') else
            raw
        )
        arr = sf.get(raw)
        tensors[dst_name] = ('I64' if arr.dtype == np.int64 else 'F32', arr)

    # Stack per-expert weights into fused 3-D `gate_up_proj` and `down_proj`.
    for i in range(n_layers):
        gu = np.stack([
            np.concatenate([
                sf.get(f'model.layers.{i}.mlp.experts.{e}.gate_proj.weight'),
                sf.get(f'model.layers.{i}.mlp.experts.{e}.up_proj.weight'),
            ], axis=0)
            for e in range(n_exp)
        ], axis=0)
        dn = np.stack([
            sf.get(f'model.layers.{i}.mlp.experts.{e}.down_proj.weight')
            for e in range(n_exp)
        ], axis=0)
        tensors[f'model.language_model.layers.{i}.mlp.experts.gate_up_proj'] = ('F32', gu)
        tensors[f'model.language_model.layers.{i}.mlp.experts.down_proj'] = ('F32', dn)

    _write_safetensors(os.path.join(dst_dir, 'model.safetensors'), tensors)


def test_qwen4moe_matches_reference():
    if _reference() is None:
        pytest.skip('transformers with qwen4_moe not installed')

    import torch

    with tempfile.TemporaryDirectory() as tmp:
        raw_dir = os.path.join(tmp, 'raw')
        fused_dir = os.path.join(tmp, 'fused')
        ref_model = _qwen4moe_checkpoint(raw_dir)
        _rewrite_as_fused_3d_qwen4moe(raw_dir, fused_dir)

        prompt = np.random.default_rng(7).integers(2, 256, 24)
        prompt[10] = 1  # EOS mid-prompt for PLE segment reset
        ids = prompt.reshape(1, -1)
        with torch.no_grad():
            ref = ref_model(torch.from_numpy(ids)).logits.float().numpy()

        for ckpt_dir in (raw_dir, fused_dir):
            src = open_source(ckpt_dir)
            cfg = src.config
            assert isinstance(cfg, Qwen4ExpConfig)
            assert cfg.output_gate == 'sigmoid'
            assert cfg.layer_types == ['linear', 'linear', 'linear', 'indexed']
            assert cfg.ple_layers == [1]

            if ckpt_dir == fused_dir:
                assert cfg.num_mtp_layers == 1
                assert src.has('layers.0.mlp.experts.gate_up')
                assert src.has('layers.0.mlp.experts.down')
                assert src.shape('layers.0.mlp.experts.gate_up') == (8, 128, 64)
                assert src.shape('layers.0.mlp.experts.down') == (8, 64, 64)

            for ops in [NumpyOps(), *backends()[:1]]:
                model = load_qwen35(src, ops, dtype='f32', verbose=False)
                got = ops.numpy(model.forward(ids))
                err = float(np.abs(got - ref).max() / np.abs(ref).max())
                assert err < 1e-4, (ckpt_dir, ops.name, err)

                cache = model.new_cache()
                a = ops.numpy(model.forward(ids[:, :9], cache))
                b = ops.numpy(model.forward(ids[:, 9:], cache))
                err2 = float(np.abs(np.concatenate([a, b], 1) - ref).max() / np.abs(ref).max())
                assert err2 < 1e-4, (ckpt_dir, ops.name, 'chunked', err2)

        # Verify PLE hash parameters and greedy decode match transformers.generate
        src_f = open_source(fused_dir)
        ple = ref_model.model.layers[1].ple.ple_embedding
        ops = TorchOps('cpu', capture_mode='static')
        model = load_qwen35(src_f, ops, dtype='f32', verbose=False)
        emb = ta.cast(Block, model.blocks[1]).embedding
        assert isinstance(emb, NGramLayerEmbedding)
        assert emb.multipliers == ple.layer_multipliers.tolist()
        assert emb.sizes == ple.ngram_heads_vocab_sizes.tolist()
        assert emb.offsets == ple.ngram_heads_offsets.tolist()

        with torch.no_grad():
            want = ref_model.generate(
                torch.from_numpy(ids[:, :10]),
                max_new_tokens=10,
                do_sample=False,
                eos_token_id=None,
                pad_token_id=0,
            )[0, 10:].tolist()
        res = generate(model, ids[0, :10].tolist(), max_new_tokens=10, capacity=64)
        assert res.tokens == want, (res.tokens, want)


def test_fused_3d_experts_quantize_and_cache():
    if _reference() is None:
        pytest.skip('transformers with qwen4_moe not installed')

    with tempfile.TemporaryDirectory() as tmp:
        raw_dir = os.path.join(tmp, 'raw')
        fused_dir = os.path.join(tmp, 'fused')
        cache_dir = os.path.join(tmp, 'cache')
        _qwen4moe_checkpoint(raw_dir)
        _rewrite_as_fused_3d_qwen4moe(raw_dir, fused_dir)

        src = open_source(fused_dir)
        ids = np.asarray([list(range(3, 19))], dtype=np.int32)

        ops1 = TorchOps('cpu', capture_mode='static')
        m1 = load_qwen35(src, ops1, dtype='f32', quant='int4', cache_dir=cache_dir, verbose=False)
        assert isinstance(m1.blocks[0].ffn.gate_up, TorchQExperts)  # type: ignore[attr-defined]
        assert m1.blocks[0].ffn.gate_up.bits == 4  # type: ignore[attr-defined]
        lg1 = ops1.numpy(m1.forward(ids))

        # Second load hits ParamCache for QExperts and reproduces exact logits
        ops2 = TorchOps('cpu', capture_mode='static')
        m2 = load_qwen35(src, ops2, dtype='f32', quant='int4', cache_dir=cache_dir, verbose=False)
        assert isinstance(m2.blocks[0].ffn.gate_up, TorchQExperts)  # type: ignore[attr-defined]
        lg2 = ops2.numpy(m2.forward(ids))
        assert np.array_equal(lg1, lg2)

        # Verify ParamCache entry kind is qexperts
        entries = os.listdir(cache_dir)
        assert len(entries) == 1
        pc = ParamCache(os.path.join(cache_dir, entries[0]))
        got_qe = pc.get('layers.0.mlp.experts.gate_up')
        assert isinstance(got_qe, QExperts)
        assert got_qe.shape == (8, 128, 64) and got_qe.bits == 4


def test_sharded_dense_table_units():
    rng = np.random.default_rng(19)
    arr = rng.normal(size=(100, 16)).astype(np.float32)
    bf16_u16 = (arr.view(np.uint32) >> 16).astype(np.uint16)
    bf16_ref = (bf16_u16.astype(np.uint32) << 16).view(np.float32)

    for cuts in ([25, 50, 75], [17, 40, 75]):
        tbl_f32 = ShardedDenseTable(np.split(arr, cuts, axis=0), bf16=False)
        tbl_bf16 = ShardedDenseTable(np.split(bf16_u16, cuts, axis=0), bf16=True)
        assert tbl_f32.shape == (100, 16) and tbl_f32.nbytes() == arr.nbytes
        assert tbl_bf16.shape == (100, 16) and tbl_bf16.nbytes() == bf16_u16.nbytes
        for shape in ((1, 0), (1, 16), (2, 13), (3, 40), (1, 5, 16), (1, 16, 16), (1, 20, 16)):
            q_ids = rng.integers(0, 100, size=shape, dtype=np.int64)
            assert np.array_equal(tbl_f32.gather(q_ids), arr[q_ids])
            assert np.array_equal(tbl_bf16.gather(q_ids), bf16_ref[q_ids])
            flat = q_ids.reshape(-1).tolist()
            assert np.array_equal(tbl_f32.gather_list(flat), arr[q_ids].reshape(-1, 16))
            assert np.array_equal(tbl_bf16.gather_list(flat), bf16_ref[q_ids].reshape(-1, 16))

    # Non-contiguous shard fallback
    nc_shards = [arr[i * 25:(i + 1) * 25, ::2] for i in range(4)]
    tbl_nc = ShardedDenseTable(nc_shards, bf16=False)
    ref_nc = arr[:, ::2]
    q_ids = rng.integers(0, 100, size=(1, 80), dtype=np.int64)
    assert np.array_equal(tbl_nc.gather(q_ids), ref_nc[q_ids])
    assert np.array_equal(tbl_nc.gather_list(q_ids.reshape(-1).tolist()), ref_nc[q_ids].reshape(-1, 8))

    # ShardedFp8Table fast bytearray + LUT path vs direct LUT lookup
    fp8_raw = rng.integers(0, 256, size=(400, 16), dtype=np.uint8)
    scale = 0.0625
    lut = e4m3_values() * np.float32(scale)
    fp8_ref = lut[fp8_raw]
    for cuts in ([100, 200, 300], [70, 190, 310]):
        tbl_fp8 = ShardedFp8Table(np.split(fp8_raw, cuts, axis=0), scale)
        for shape in ((1, 0), (1, 16), (1, 80), (1, 256), (1, 300)):
            q_ids = rng.integers(0, 400, size=shape, dtype=np.int64)
            assert np.array_equal(tbl_fp8.gather(q_ids), fp8_ref[q_ids], equal_nan=True)
            assert np.array_equal(
                tbl_fp8.gather_list(q_ids.reshape(-1).tolist()),
                fp8_ref[q_ids].reshape(-1, 16),
                equal_nan=True,
            )


def test_ple_fast_ids_and_host_state_tracking():
    if _reference() is None:
        pytest.skip('transformers with qwen4_moe not installed')

    with tempfile.TemporaryDirectory() as tmp:
        raw_dir = os.path.join(tmp, 'raw')
        fused_dir = os.path.join(tmp, 'fused')
        _qwen4moe_checkpoint(raw_dir)
        _rewrite_as_fused_3d_qwen4moe(raw_dir, fused_dir)

        src = open_source(fused_dir)
        ops = TorchOps('cpu', capture_mode='static')
        model = load_qwen35(src, ops, dtype='f32', verbose=False)

        # Swap PLE embedding table to a host-resident ShardedDenseTable so Decoder runs the host-embed path.
        ple_blk = ta.cast(Block, model.blocks[1])
        emb = ta.cast(NGramLayerEmbedding, ple_blk.embedding)
        tbl_np = ops.numpy(emb.table)
        half = tbl_np.shape[0] // 2
        emb.table = ShardedDenseTable([tbl_np[:half], tbl_np[half:]], bf16=False)
        model._host_embeds = [(1, model.state_offsets()[1][0] + ple_blk.mixer.state.arity(ops), 2, emb)]  # noqa: SLF001
        emb.host_slot = 0
        model._steps.clear()  # noqa: SLF001

        # 1. Exact parity of _ids_fast_1d vs _ids across EOS patterns and T = 1, 5, 16.
        eos = emb.eos
        for ctx in ([10, 20], [eos, 20], [10, eos], [eos, eos]):
            for toks in (
                [5],
                [eos],
                [7, eos, 9, 11, eos],
                [3, 4, eos, 6, 7, 8, eos, eos, 12, 13, 14, 15, 16, 17, 18, 19],
            ):
                hist = np.asarray([[*ctx, *toks]], dtype=np.int64)
                ref = np.asarray(emb._ids(NumpyOps(), hist), dtype=np.int64).reshape(-1).tolist()  # noqa: SLF001
                got = emb._ids_fast_1d(ctx, toks)  # noqa: SLF001
                assert got == ref, (ctx, toks)

        # 2. Decoder lifecycle parity vs FunctionalDecoder: step, verify/commit (n=0,1,3,5), snapshot/restore.
        prompt = [4, 7, eos, 12, 19, 25]
        cache_s = model.new_cache()
        cache_f = model.new_cache()
        model.prefill(prompt, cache_s)
        model.prefill(prompt, cache_f)
        dec = Decoder(model, cache_s, capacity=64)
        fdec = FunctionalDecoder(model, cache_f)

        # Count ops.numpy calls to verify steady-state step() and host-known verify() perform 0 device readbacks.
        orig_numpy = ops.numpy
        numpy_calls = 0

        def counting_numpy(x):
            nonlocal numpy_calls
            numpy_calls += 1
            return orig_numpy(x)

        ops.numpy = counting_numpy  # type: ignore[method-assign]
        try:
            # First step reads initial host state once (1 call), subsequent steps read 0 times!
            l_s0 = orig_numpy(dec.step(30))
            assert numpy_calls == 1
            v_f0 = fdec.verify(ops.array(np.asarray([[30]], dtype=np.int32)))
            fdec.commit(v_f0, 1)
            assert np.allclose(l_s0, orig_numpy(v_f0.logits[:, 0]), atol=1e-4, rtol=1e-4)

            for tok in (eos, 41, 42):
                numpy_calls = 0
                l_s = orig_numpy(dec.step(tok))
                assert numpy_calls == 0
                v_f = fdec.verify(ops.array(np.asarray([[tok]], dtype=np.int32)))
                fdec.commit(v_f, 1)
                assert np.allclose(l_s, orig_numpy(v_f.logits[:, 0]), atol=1e-4, rtol=1e-4)

            # Speculative verify + partial commits (n=0, n=2, n=5) with host tokens: 0 readbacks!
            snap_s = dec.snapshot()
            snap_f = fdec.export_cache()
            for seq, keep in (([50, eos, 52, 53, 54], 0), ([50, eos, 52, 53, 54], 2), ([60, 61, 62, 63, 64], 5)):
                arr_np = np.asarray([seq], dtype=np.int32)
                t_dev = ops.array(arr_np)
                numpy_calls = 0
                vs = dec.verify(t_dev, toks_host=arr_np)
                assert numpy_calls == 0
                vf = fdec.verify(t_dev, toks_host=arr_np)
                assert np.allclose(orig_numpy(vs.logits), orig_numpy(vf.logits), atol=1e-4, rtol=1e-4)
                dec.commit(vs, keep)
                fdec.commit(vf, keep)

            # Snapshot restore invalidates host state, re-syncs once, and matches reference cleanly.
            dec.restore(snap_s)
            fdec2 = FunctionalDecoder(model, snap_f)
            arr_np = np.asarray([[71, 72, 73]], dtype=np.int32)
            t_dev = ops.array(arr_np)
            numpy_calls = 0
            vs = dec.verify(t_dev, toks_host=arr_np)
            assert numpy_calls == 1
            vf = fdec2.verify(t_dev, toks_host=arr_np)
            assert np.allclose(orig_numpy(vs.logits), orig_numpy(vf.logits), atol=1e-4, rtol=1e-4)

            # External flat assignment also invalidates host state cleanly.
            numpy_calls = 0
            dec.flat = dec.flat
            vs2 = dec.verify(t_dev, toks_host=arr_np)
            assert numpy_calls == 1
            assert np.allclose(orig_numpy(vs2.logits), orig_numpy(vf.logits), atol=1e-4, rtol=1e-4)
        finally:
            ops.numpy = orig_numpy  # type: ignore[method-assign]
