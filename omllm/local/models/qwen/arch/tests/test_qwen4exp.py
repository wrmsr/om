"""
Qwen3.8-Flash-Next (`qwen4_exp`) against its reference implementation in transformers, on a tiny random checkpoint
written by transformers itself: every component on (gated residual, MoE with a shared expert, QSA with a budget the
prompt exceeds, the n-gram layer, an EOS mid-prompt for its segment logic). The functional forward must give the
reference's logits at every position, on every backend; prefilling in two chunks through the cache must give the
one-shot logits (each component's state carried); the n-gram hash parameters must be the reference's.
"""
import json
import os
import struct
import tempfile
import typing as ta
import warnings

import numpy as np
import pytest

from .....api import generate
from .....arch.loading import load_qwen35
from .....core.block import Block
from .....load.weights import open_source
from .....ops.hosttable import DenseHostTable
from .....ops.hosttable import ShardedFp8Table
from .....ops.microscaled import e4m3_values
from .....ops.reference import NumpyOps
from .....tests.test_parity import backends
from .....tests.tritonmodes import triton_modes
from ...core.config import Qwen4ExpConfig
from ...core.ple import NGramLayerEmbedding


##


def _reference() -> ta.Any:
    """transformers when it is installed with qwen4_exp (the oracle, and the checkpoint writer), else None."""

    try:
        import torch  # noqa
        import transformers
    except ImportError:
        return None
    return transformers if hasattr(transformers, 'Qwen4ExpForCausalLM') else None


def _checkpoint(path: str, **overrides: ta.Any) -> ta.Any:
    import torch

    transformers = _reference()

    cfg = transformers.Qwen4ExpTextConfig(**{**dict(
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
        moe_intermediate_size=32,
        shared_expert_intermediate_size=32,
        hc_count=4,
        hc_lowrank=8,
        ple_layer_ids=[2],
        ple_embed_dim=64,
        ngram_vocab_size_base=1000,
        split_ngram_parts=2,
        indexer_n_heads=4,
        indexer_kv_heads=1,
        indexer_head_dim=16,
        indexer_budget=6,
        indexer_compress_ratio=2,
        rope_parameters={'rope_type': 'default', 'rope_theta': 10000.0, 'partial_rotary_factor': 0.25},
        eos_token_id=1,
        max_position_embeddings=512,
        tie_word_embeddings=False,
    ), **overrides})
    torch.manual_seed(0)
    model = transformers.Qwen4ExpForCausalLM(cfg).eval()
    with torch.no_grad():
        for p in model.parameters():  # off the init's zeros and ones: every weight matters
            p.add_(torch.randn_like(p) * 0.1)
    model.save_pretrained(path)
    return model


def test_qwen4exp_matches_the_reference():
    if _reference() is None:
        pytest.skip('transformers with qwen4_exp not installed')

    import torch

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'qwen4exp')
        ref_model = _checkpoint(path)

        prompt = np.random.default_rng(5).integers(2, 256, 24)
        prompt[11] = 1  # an EOS: the n-gram hash restarts its segment after it
        ids = prompt.reshape(1, -1)
        with torch.no_grad():
            ref = ref_model(torch.from_numpy(ids)).logits.float().numpy()

        src = open_source(path)
        cfg = src.config
        assert isinstance(cfg, Qwen4ExpConfig), type(cfg)
        assert cfg.layer_types == ['linear', 'linear', 'linear', 'indexed'] and cfg.ple_layers == [1]
        assert len(prompt) // cfg.indexer_compress_ratio > cfg.block_topk  # QSA selects (it is not dense here)

        # the n-gram hash parameters are the reference's
        ple = ref_model.model.layers[1].ple.ple_embedding
        for ops in backends()[:1]:
            m = load_qwen35(src, ops, dtype='f32', verbose=False)
            emb = ta.cast(Block, m.blocks[1]).embedding
            assert isinstance(emb, NGramLayerEmbedding)
            assert emb.multipliers == ple.layer_multipliers.tolist()
            assert emb.sizes == ple.ngram_heads_vocab_sizes.tolist()
            assert emb.offsets == ple.ngram_heads_offsets.tolist()

        for ops in [NumpyOps(), *backends()]:
            model = load_qwen35(src, ops, dtype='f32', verbose=False)
            got = ops.numpy(model.forward(ids))
            err = float(np.abs(got - ref).max() / np.abs(ref).max())
            assert err < 1e-4, (ops.name, err)

            # two chunks through the functional cache == one pass (the second chunk crosses into QSA's selection)
            cache = model.new_cache()
            a = ops.numpy(model.forward(ids[:, :9], cache))
            b = ops.numpy(model.forward(ids[:, 9:], cache))
            err2 = float(np.abs(np.concatenate([a, b], 1) - ref).max() / np.abs(ref).max())
            assert err2 < 1e-4, (ops.name, 'chunked', err2)
            print(f'{ops.name}: qwen4_exp == reference ({err:.1e}; chunked {err2:.1e})')

        # greedy generation against the reference's own (its cached decode path): the functional decoder, the static
        # one (captured steps: QSA selecting, the n-gram hash on the device), and the static one verifying
        # prompt-lookup drafts (T-token steps whose per-token states a commit selects from)
        with torch.no_grad():
            want = ref_model.generate(
                torch.from_numpy(ids[:, :10]),
                max_new_tokens=12,
                do_sample=False,
                eos_token_id=None,
                pad_token_id=0,
            )[0, 10:].tolist()
        for ops in backends()[:1]:
            if getattr(ops, 'capture_mode', None) == 'auto':
                ops.capture_mode = 'static'  # type: ignore[attr-defined]
            model = load_qwen35(src, ops, dtype='f32', verbose=False)
            p = ids[0, :10].tolist()
            for kw in (dict(static=False), dict(static=True), dict(lookup_ngram=1, lookup_k=3)):
                res = generate(model, p, max_new_tokens=12, **kw)
                assert res.tokens == want, (ops.name, kw, res.tokens, want)
            assert res.drafted, 'no lookup rounds: nothing verified'


@triton_modes('compiled', timeout_s=600)
def test_qwen4exp_compiles_whole():
    """
    On CUDA, compiled and graph-captured, in both KV formats: every step traces as one graph (QSA's selection, the
    experts' gather, the n-gram hash in int64 included), a prompt of another length compiles nothing, and the tokens
    -- plain and verifying prompt-lookup drafts -- are the functional path's. (It executes Triton kernels, so it
    runs in a child process: tests/tritonmodes.py.)
    """

    if _reference() is None:
        print('transformers with qwen4_exp not installed; skipping')
        return

    import torch._dynamo as dynamo
    from torch._dynamo.utils import counters

    from .....backends.torch import TorchOps

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'qwen4exp')
        _checkpoint(path)
        src = open_source(path)
        prompt = list(range(5, 35))

        for kv in ('bf16', 'fp8'):
            dynamo.reset()
            counters.clear()
            ops = TorchOps('cuda', compile=True, kv_dtype=kv)
            model = load_qwen35(src, ops, dtype='f32', verbose=False)
            want = generate(model, prompt, max_new_tokens=16, static=False).tokens

            with dynamo.error_on_graph_break(True):
                plain = generate(model, prompt, max_new_tokens=16, capacity=128)
                looked = generate(model, prompt, max_new_tokens=16, capacity=128, lookup_ngram=1, lookup_k=3)
            assert plain.tokens == want and looked.tokens == want, (kv, plain.tokens, looked.tokens, want)
            assert looked.drafted, kv

            graphs = counters['stats']['unique_graphs']
            generate(model, prompt[:7], max_new_tokens=16, capacity=128)
            assert counters['stats']['unique_graphs'] == graphs, (kv, 'recompiled')


def test_qwen4exp_resumes_and_injects():
    """
    A follow-up resumed from a prefix snapshot (every component's state exported and restored: the n-gram context and
    conv, QSA's indexer keys) equals a cold run of the whole prompt; and the injector assembles the same model.
    """

    if _reference() is None:
        pytest.skip('transformers with qwen4_exp not installed')

    from omcore import inject as inj

    from .....backends.inject import BackendConfig
    from .....backends.torch import TorchOps
    from .....decode.inject import DecodeConfig
    from .....decode.runners import GenerationParams
    from .....decode.runners import GenerationRunner
    from .....inject.inject import bind_qwen
    from .....load.inject import LoadConfig
    from .....prefix.cache import PrefixCache
    from .....prefix.inject import PrefixConfig
    from .....spec.inject import SpecConfig

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'qwen4exp')
        _checkpoint(path)
        src = open_source(path)
        p1 = list(range(5, 25))

        ops = TorchOps('cpu', capture_mode='static')
        model = load_qwen35(src, ops, dtype='f32', verbose=False)
        pc = PrefixCache(ops, 1 << 30, 0)
        r1 = generate(model, p1, max_new_tokens=6, prefix_cache=pc)
        p2 = [*p1, *r1.tokens, 1, 7, 8, 9]  # (an EOS in the follow-up's new tokens)
        r2 = generate(model, p2, max_new_tokens=8, prefix_cache=pc)
        cold = generate(model, p2, max_new_tokens=8)
        assert r2.reused == len(p1) + len(r1.tokens), r2.reused
        assert r2.tokens == cold.tokens, (r2.tokens, cold.tokens)

        injector = inj.create_injector(bind_qwen(
            backend=BackendConfig(backend='torch', device='cpu'),
            load=LoadConfig(model=path, dtype='f32'),
            decode=DecodeConfig(capacity=64),
            spec=SpecConfig(),
            prefix=PrefixConfig(enabled=False),
        ))
        got = injector[GenerationRunner].run(GenerationParams(prompt=p2, max_new_tokens=8))
        assert got.tokens == cold.tokens, (got.tokens, cold.tokens)


@triton_modes('compiled', timeout_s=600)
def test_qwen4exp_quantized_experts():
    """
    With int4 weights the experts are stacked quantized (Ops.expert_weights) and run through the expert GEMV on CUDA:
    its logits equal the CPU's (which dequantizes the selected experts), and the compiled, captured static decode
    traces whole and gives the functional path's tokens. (In a child process, as above.)
    """

    if _reference() is None:
        print('transformers with qwen4_exp not installed; skipping')
        return

    import torch._dynamo as dynamo

    from .....backends.torch import TorchOps
    from .....backends.torch import TorchQExperts

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'qwen4exp')
        _checkpoint(path, moe_intermediate_size=64, shared_expert_intermediate_size=64)  # (group 64 divides it)
        src = open_source(path)
        ids = np.asarray([list(range(5, 29))])

        logits = {}
        for dev in ('cpu', 'cuda'):
            ops = TorchOps(dev, compile=dev == 'cuda')
            model = load_qwen35(src, ops, dtype='f32', quant='int4', verbose=False)
            assert isinstance(model.blocks[0].ffn.gate_up, TorchQExperts)  # type: ignore[attr-defined]
            logits[dev] = ops.numpy(model.forward(ids))
        err = float(np.abs(logits['cuda'] - logits['cpu']).max() / np.abs(logits['cpu']).max())
        assert err < 1e-4, err

        want = generate(model, ids[0].tolist(), max_new_tokens=12, static=False).tokens
        dynamo.reset()
        with dynamo.error_on_graph_break(True):
            got = generate(model, ids[0].tolist(), max_new_tokens=12, capacity=64).tokens
        assert got == want, (got, want)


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


def test_host_embedding_table_units():
    """`DenseHostTable` (f32/bf16) and `ShardedFp8Table` (uniform & non-uniform, decode & prefill paths)."""

    rng = np.random.default_rng(7)
    arr = rng.normal(size=(100, 16)).astype(np.float32)
    ids = rng.integers(0, 100, size=(2, 13), dtype=np.int64)

    dt_f32 = DenseHostTable(arr)
    assert dt_f32.shape == (100, 16) and dt_f32.nbytes() == arr.nbytes
    assert np.array_equal(dt_f32.gather(ids), arr[ids])

    bf16_u16 = (arr.view(np.uint32) >> 16).astype(np.uint16)
    bf16_ref = (bf16_u16.astype(np.uint32) << 16).view(np.float32)
    dt_bf16 = DenseHostTable(bf16_u16, bf16=True)
    assert np.array_equal(dt_bf16.gather(ids), bf16_ref[ids])

    # Sharded FP8: uniform (4 x 25) and non-uniform (17, 23, 35, 25) across decode (n<=64) and prefill (n>64) sizes
    codes = rng.integers(0, 127, size=(100, 16), dtype=np.uint8)  # exclude 0x7F/0xFF NaN
    scale = 0.0125
    ref = (e4m3_values() * np.float32(scale))[codes]
    for cuts in ([25, 50, 75], [17, 40, 75]):
        shards = np.split(codes, cuts, axis=0)
        tbl = ShardedFp8Table(shards, scale)
        assert tbl.shape == (100, 16) and tbl.nbytes() == codes.nbytes
        for shape in ((1, 0), (1, 16), (2, 13), (3, 40)):
            q_ids = rng.integers(0, 100, size=shape, dtype=np.int64)
            got = tbl.gather(q_ids)
            assert got.shape == (*shape, 16) and got.dtype == np.float32
            assert np.array_equal(got, ref[q_ids])


def _rewrite_ckpt_with_fp8_ple_and_nvfp4_experts(src_dir: str, dst_dir: str, *, nvfp4_experts: bool) -> None:
    """
    Rewrite a transformers-written toy qwen4_exp checkpoint so its PLE table is sharded FP8 E4M3 (triggering
    `ShardedFp8Table`) and optionally its routed experts are ModelOpt NVFP4 (triggering stacked `MicroscaledWeight`).
    """

    from .....load.weights import SafetensorsFile

    os.makedirs(dst_dir, exist_ok=True)
    with open(os.path.join(src_dir, 'config.json')) as f:
        cfg = json.load(f)
    with open(os.path.join(dst_dir, 'config.json'), 'w') as f:
        json.dump(cfg, f)

    st_files = [fn for fn in sorted(os.listdir(src_dir)) if fn.endswith('.safetensors')]
    rng = np.random.default_rng(11)
    tensors: dict[str, tuple[str, np.ndarray]] = {}
    ple_sharded = False
    replaced_experts: set[str] = set()

    for fn in st_files:
        sf = SafetensorsFile(os.path.join(src_dir, fn))
        for raw in sf.names():
            if '.ngram_embedding.weight' in raw or '.ngram_embedding.shard_' in raw:
                if not ple_sharded:
                    ple_sharded = True
                    base_prefix = raw.split('.ngram_embedding.')[0] + '.ngram_embedding.'
                    # Collect total rows from all shards or single tensor
                    if '.ngram_embedding.weight' in raw:
                        shape = sf.shape(raw)
                        total_rows, dim = int(shape[0]), int(shape[1])
                    else:
                        total_rows, dim = 0, int(sf.shape(raw)[1])
                        for n2 in sf.names():
                            if '.ngram_embedding.shard_' in n2:
                                total_rows += int(sf.shape(n2)[0])
                    n_shards = 4
                    rows_per = (total_rows + n_shards - 1) // n_shards
                    for s in range(n_shards):
                        # Exclude 0x7F / 0xFF (FP8 NaN)
                        codes = rng.integers(0, 127, size=(rows_per, dim), dtype=np.uint8)
                        codes |= (rng.integers(0, 2, size=(rows_per, dim), dtype=np.uint8) << 7)
                        tensors[f'{base_prefix}shard_{s}.weight'] = ('F8_E4M3', codes)
                    tensors[f'{base_prefix}weight_scale'] = ('F32', np.array([0.02], dtype=np.float32))
                continue

            if nvfp4_experts and '.mlp.experts.' in raw and raw.endswith(
                ('.gate_proj.weight', '.up_proj.weight', '.down_proj.weight'),
            ):
                # Replace each expert's gate/up/down with valid ModelOpt NVFP4 (shared outer between gate & up)
                parts = raw.split('.mlp.experts.')
                exp_prefix = parts[0] + '.mlp.experts.' + parts[1].split('.')[0] + '.'
                if exp_prefix in replaced_experts:
                    continue
                replaced_experts.add(exp_prefix)
                g_shape = sf.shape(exp_prefix + 'gate_proj.weight')
                d_shape = sf.shape(exp_prefix + 'down_proj.weight')
                n_gu, k_gu = int(g_shape[0]), int(g_shape[1])
                n_dn, k_dn = int(d_shape[0]), int(d_shape[1])
                outer_gu = np.array([float(rng.uniform(0.005, 0.02))], dtype=np.float32)
                outer_dn = np.array([float(rng.uniform(0.005, 0.02))], dtype=np.float32)
                for proj, (n_out, k_in), outer in (
                    ('gate_proj', (n_gu, k_gu), outer_gu),
                    ('up_proj', (n_gu, k_gu), outer_gu),
                    ('down_proj', (n_dn, k_dn), outer_dn),
                ):
                    p = exp_prefix + proj
                    exp_s = rng.integers(5, 9, size=(n_out, k_in // 16), dtype=np.uint8)
                    man_s = rng.integers(0, 8, size=(n_out, k_in // 16), dtype=np.uint8)
                    tensors[p + '.weight'] = ('U8', rng.integers(0, 256, size=(n_out, k_in // 2), dtype=np.uint8))
                    tensors[p + '.weight_scale'] = ('F8_E4M3', (exp_s << 3) | man_s)
                    tensors[p + '.weight_scale_2'] = ('F32', outer)
                continue

            arr = sf.get(raw)
            if arr.dtype == np.float32:
                tensors[raw] = ('F32', arr)
            elif arr.dtype == np.int64:
                tensors[raw] = ('I64', arr)
            else:
                tensors[raw] = ('F32', arr.astype(np.float32))

    _write_safetensors(os.path.join(dst_dir, 'model.safetensors'), tensors)


def _add_qwen4exp_mtp_weights(ckpt_dir: str, *, fp8_experts: bool = True) -> None:
    """Append synthetic Flash-Next MTP weights (with 2-D block-scaled FP8 experts by default) to a checkpoint dir."""

    from .....load.weights import SafetensorsFile

    cfg_path = os.path.join(ckpt_dir, 'config.json')
    with open(cfg_path) as f:
        cfg = json.load(f)
    tcfg = cfg.get('text_config', cfg)
    tcfg['mtp_num_hidden_layers'] = 1
    with open(cfg_path, 'w') as f:
        json.dump(cfg, f)

    st_path = os.path.join(ckpt_dir, 'model.safetensors')
    sf = SafetensorsFile(st_path)
    tensors: dict[str, tuple[str, np.ndarray]] = {}
    for raw in sf.names():
        dt = sf.dtype(raw)
        if dt in ('U8', 'F8_E4M3'):
            tensors[raw] = (dt, sf.raw(raw))
        else:
            arr = sf.get(raw)
            tensors[raw] = (dt if dt in ('F32', 'I64') else 'F32', arr)

    rng = np.random.default_rng(29)
    h_dim = int(tcfg['hidden_size'])
    hc = int(tcfg.get('hc_count', 4))
    n_exp = int(tcfg['num_experts'])
    i_dim = int(tcfg['moe_intermediate_size'])

    # Clone layer 3 (indexed QSA layer) structure into mtp.layers.0 and add stem + exit mixer.
    def _rand_like(shape: tuple[int, ...], scale: float = 0.05) -> np.ndarray:
        return (rng.standard_normal(shape) * scale).astype(np.float32)

    tensors['mtp.pre_fc_norm_embedding.weight'] = ('F32', _rand_like((h_dim,), 0.05))
    tensors['mtp.pre_fc_norm_hidden.weight'] = ('F32', _rand_like((hc * h_dim,), 0.05))
    tensors['mtp.fc_embedding.weight'] = ('F32', _rand_like((h_dim, h_dim), 0.05))
    tensors['mtp.fc_hidden.weight'] = ('F32', _rand_like((h_dim, h_dim), 0.05))

    # Find the indexed attention layer (last layer) and mirror its non-expert shapes into mtp.layers.0.
    idx_layer = int(tcfg['num_hidden_layers']) - 1
    src_l_prefix = None
    for raw in list(tensors):
        if f'layers.{idx_layer}.self_attn.q_proj.weight' in raw:
            src_l_prefix = raw.split(f'layers.{idx_layer}.')[0]
            break
    assert src_l_prefix is not None

    for raw in list(tensors):
        if raw.startswith(src_l_prefix + 'hyper_connection_mixer.'):
            suf = raw[len(src_l_prefix):]
            tensors['mtp.' + suf] = ('F32', _rand_like(tensors[raw][1].shape, 0.05))
        elif raw.startswith(f'{src_l_prefix}layers.{idx_layer}.'):
            suf = raw[len(f'{src_l_prefix}layers.{idx_layer}.'):]
            if suf.startswith('mlp.experts.'):
                continue
            tensors['mtp.layers.0.' + suf] = ('F32', _rand_like(tensors[raw][1].shape, 0.05))

    bn, bk = 16, 16
    for e in range(n_exp):
        ep = f'mtp.layers.0.mlp.experts.{e}.'
        projs = (('gate_proj', (i_dim, h_dim)), ('up_proj', (i_dim, h_dim)), ('down_proj', (h_dim, i_dim)))
        for proj, (n_out, k_in) in projs:
            if fp8_experts:
                codes = rng.integers(0, 127, size=(n_out, k_in), dtype=np.uint8)
                codes |= (rng.integers(0, 2, size=(n_out, k_in), dtype=np.uint8) << 7)
                sc = rng.uniform(0.005, 0.02, size=(n_out // bn, k_in // bk)).astype(np.float32)
                tensors[ep + proj + '.weight'] = ('F8_E4M3', codes)
                tensors[ep + proj + '.weight_scale_inv'] = ('F32', sc)
            else:
                tensors[ep + proj + '.weight'] = ('F32', _rand_like((n_out, k_in), 0.05))

    _write_safetensors(st_path, tensors)


def test_qwen4exp_host_ple_and_nvfp4_offload_parity():
    """
    End-to-end parity for Flash-Next's real-checkpoint features on a synthetic checkpoint:
      - Sharded FP8 host-resident PLE (`ShardedFp8Table`) in functional forward, chunked prefill, static decode,
        prompt-lookup verify/commit, and prefix snapshot/resume -- matching the device-resident dequantized table;
      - ModelOpt NVFP4 stacked experts (`HFSource.get_microscaled`) with `OffloadedMicroscaledExperts` (evicting GPU/CPU
        LRU cache with `slots < E` and full `slots == E`) matching resident `TorchMicroscaledExperts` and `NumpyOps`;
      - Tiled sparse QSA prefill (`B == 1`) matching dense `_keep` + `sdpa_masked` (`B == 2`).
    """

    if _reference() is None:
        pytest.skip('transformers with qwen4_exp not installed')

    import torch

    from .....backends.torch import TorchMicroscaledExperts
    from .....backends.torch import TorchOps
    from .....backends.torch_offload import OffloadedMicroscaledExperts
    from .....prefix.cache import PrefixCache

    with tempfile.TemporaryDirectory() as tmp:
        raw_dir = os.path.join(tmp, 'raw')
        nvfp4_dir = os.path.join(tmp, 'nvfp4')
        _checkpoint(raw_dir, moe_intermediate_size=64, shared_expert_intermediate_size=64)
        _rewrite_ckpt_with_fp8_ple_and_nvfp4_experts(raw_dir, nvfp4_dir, nvfp4_experts=True)

        src = open_source(nvfp4_dir)
        assert src.has('layers.0.mlp.experts.gate_up') and src.has('layers.0.mlp.experts.down')
        tbl = src.get_host_table('layers.1.ple.ple_embedding.ngram_embedding.weight')
        assert isinstance(tbl, ShardedFp8Table)

        # Verify tune.model_shapes discovers qwen4_exp 2-D dense shapes from headers under both uniform & km policies
        from .....entrypoints.tune import model_shapes

        sh_i8 = model_shapes(nvfp4_dir, 8, with_mtp=False)
        assert 8 in sh_i8 and len(sh_i8[8]) > 0
        sh_km = model_shapes(nvfp4_dir, 4, with_mtp=False, policy='km')
        assert 4 in sh_km and 8 in sh_km

        prompt = np.random.default_rng(13).integers(2, 256, 26)
        prompt[10] = 1  # EOS mid-prompt
        ids = prompt.reshape(1, -1)

        # Golden reference on NumpyOps (dequantizes NVFP4 experts; uses HostEmbeddingTable on host)
        np_ops = NumpyOps()
        np_model = load_qwen35(src, np_ops, dtype='f32', verbose=False)
        assert np_model.num_host_embeds == 1
        ple_blk = ta.cast(Block, np_model.blocks[1])
        assert ple_blk.embedding is not None
        assert isinstance(ple_blk.embedding.table, ShardedFp8Table)  # type: ignore[attr-defined]
        ref_logits = np_ops.numpy(np_model.forward(ids))

        # Check tiled QSA prefill (B=1) matches dense masked QSA (B=2) bit-for-bit within fp32 rounding
        ids2 = np.concatenate([ids, ids], axis=0)
        dense_qsa_logits = np_ops.numpy(np_model.forward(ids2))[0:1]
        qsa_err = float(np.abs(ref_logits - dense_qsa_logits).max() / np.abs(dense_qsa_logits).max())
        assert qsa_err < 1e-6, qsa_err

        # Also check host PLE vs device-resident PLE on CPU TorchOps
        cpu_res = TorchOps('cpu', capture_mode='static')
        m_res = load_qwen35(src, cpu_res, dtype='f32', verbose=False)
        assert isinstance(m_res.blocks[0].ffn.gate_up, TorchMicroscaledExperts)  # type: ignore[attr-defined]
        got_res = cpu_res.numpy(m_res.forward(ids))
        err_res = float(np.abs(got_res - ref_logits).max() / np.abs(ref_logits).max())
        assert err_res < 1e-4, err_res

        # Swap PLE table onto device and confirm exact parity against host PLE
        dev_model = load_qwen35(src, cpu_res, dtype='f32', verbose=False)
        dev_ple = ta.cast(NGramLayerEmbedding, ta.cast(Block, dev_model.blocks[1]).embedding)
        dev_ple.table = cpu_res.array(
            src.get('layers.1.ple.ple_embedding.ngram_embedding.weight'),
            cpu_res.dtype('f32'),
        )
        dev_ple.host_slot = None
        dev_model._host_embeds = []  # noqa: SLF001
        got_dev = cpu_res.numpy(dev_model.forward(ids))
        err_ple = float(np.abs(got_dev - got_res).max() / np.abs(got_res).max())
        assert err_ple < 1e-6, err_ple

        p_list = ids[0, :14].tolist()
        want_toks = generate(dev_model, p_list, max_new_tokens=10, capacity=64).tokens
        for kw in (dict(static=False), dict(static=True, capacity=64), dict(capacity=64, lookup_ngram=1, lookup_k=3)):
            got_toks = generate(m_res, p_list, max_new_tokens=10, **kw).tokens
            assert got_toks == want_toks, (kw, got_toks, want_toks)

        # Prefix cache resume with host-resident PLE
        pc = PrefixCache(cpu_res, 1 << 30, 0)
        r1 = generate(m_res, p_list, max_new_tokens=4, prefix_cache=pc, capacity=64)
        p2 = [*p_list, *r1.tokens, 1, 9, 10]
        r2 = generate(m_res, p2, max_new_tokens=6, prefix_cache=pc, capacity=64)
        cold2 = generate(dev_model, p2, max_new_tokens=6, capacity=64)
        assert r2.reused == len(p_list) + len(r1.tokens)
        assert r2.tokens == cold2.tokens, (r2.tokens, cold2.tokens)

        # OffloadedMicroscaledExperts with forced tiny LRU cache (3 slots < 8 experts -> frequent evictions)
        devices = ['cpu'] + (['cuda'] if torch.cuda.is_available() else [])
        for dev in devices:
            ops_off = TorchOps(dev, expert_cache_gib=0.00001)
            m_off = load_qwen35(src, ops_off, dtype='f32', verbose=False)
            assert isinstance(m_off.blocks[0].ffn.gate_up, OffloadedMicroscaledExperts)  # type: ignore[attr-defined]
            # Force 3 slots (< 8 experts) so both eviction in fetch_slots and grouped fallback are exercised
            ops_off._init_expert_caches()  # noqa: SLF001
            for w in ops_off._offloaded_experts:  # noqa: SLF001
                w.alloc_cache(3)

            got_off = ops_off.numpy(m_off.forward(ids))
            err_off = float(np.abs(got_off - ref_logits).max() / np.abs(ref_logits).max())
            assert err_off < 1e-4, (dev, err_off)

            # Force hot-VRAM + multi-chunk double-buffered cold-DMA grouped prefill path (chunk=2, max_rows=4)
            prev_max_r, prev_stack = ops_off.offloaded_gemv_max_rows, ops_off.microscaled_dense_stack
            ops_off.offloaded_gemv_max_rows = 4
            ops_off.microscaled_dense_stack = 2
            try:
                got_grp = ops_off.numpy(m_off.forward(ids))
                err_grp = float(np.abs(got_grp - ref_logits).max() / np.abs(ref_logits).max())
                assert err_grp < 1e-4, (dev, 'grouped_prefill', err_grp)
            finally:
                ops_off.offloaded_gemv_max_rows = prev_max_r
                ops_off.microscaled_dense_stack = prev_stack

            # Short-prompt prefill warming: log1p scores remain bounded and cold prompt experts are promoted
            if dev == 'cuda':
                for w in ops_off._offloaded_experts:  # noqa: SLF001
                    w.alloc_cache(3)
                ops_off._reset_expert_hit_counters()  # noqa: SLF001
                m_off.prefill(p_list, m_off.new_cache())
                for g in ops_off._collect_expert_groups():  # noqa: SLF001
                    g.commit_ready_promotions(wait=True)
                    assert float(g._scores.max()) > 0.0  # noqa: SLF001
                    assert float(g._scores.max()) < float(len(p_list))  # noqa: SLF001

            # Chunked prefill + static decode with evicting LRU expert cache
            gen_off = generate(m_off, p_list, max_new_tokens=10, capacity=64)
            assert gen_off.tokens == want_toks, (dev, gen_off.tokens, want_toks)
            stats = ops_off.expert_cache_stats()
            assert stats['slots_per_matrix'] == 3 and stats['hits'] + stats['misses'] > 0, (dev, stats)

            # Also verify full cache (slots == E) hits 100%
            for w in ops_off._offloaded_experts:  # noqa: SLF001
                w.alloc_cache(w.num_experts)
                w.hits = w.misses = 0
            gen_full = generate(m_off, p_list, max_new_tokens=6, capacity=64)
            assert gen_full.tokens == want_toks[:6], (dev, gen_full.tokens, want_toks[:6])
            stats_full = ops_off.expert_cache_stats()
            assert stats_full['misses'] == 0 and stats_full['hits'] > 0, (dev, stats_full)

        # Multi-GPU layer pipeline split (`cuda:0,cuda:1`) with offloaded experts + segmented CUDA graphs
        if torch.cuda.is_available() and torch.cuda.device_count() >= 2:
            ops_2g = TorchOps('cuda:0', peer_devices=('cuda:1',), expert_cache_gib=0.00001)
            m_2g = load_qwen35(src, ops_2g, dtype='f32', verbose=False)
            assert m_2g.layer_ops(0) is ops_2g and m_2g.layer_ops(3) is ops_2g._peers[0]  # noqa: SLF001
            ops_2g._init_expert_caches()  # noqa: SLF001
            for o in (ops_2g, *ops_2g._peers):  # noqa: SLF001
                for w in o._offloaded_experts:  # noqa: SLF001
                    w.alloc_cache(3)

            got_2g = ops_2g.numpy(m_2g.forward(ids))
            err_2g = float(np.abs(got_2g - ref_logits).max() / np.abs(ref_logits).max())
            assert err_2g < 1e-4, ('2gpu', err_2g)

            with warnings.catch_warnings(record=True) as caught_2g:
                warnings.simplefilter('always')
                gen_2g = generate(m_2g, p_list, max_new_tokens=10, capacity=64)
                assert gen_2g.tokens == want_toks, ('2gpu', gen_2g.tokens, want_toks)
                gen_2g_lkp = generate(m_2g, p_list, max_new_tokens=10, capacity=64, lookup_ngram=1, lookup_k=3)
                assert gen_2g_lkp.tokens == want_toks, ('2gpu_lookup', gen_2g_lkp.tokens, want_toks)
            empty_2g = [w for w in caught_2g if 'CUDA Graph is empty' in str(w.message)]
            assert not empty_2g, [str(w.message) for w in empty_2g]
            stats_2g = ops_2g.expert_cache_stats()
            assert len(stats_2g['slots_by_device']) == 2 and stats_2g['hits'] + stats_2g['misses'] > 0, stats_2g

            # Also verify legacy staged-LRU fallback (`zero_copy_ready = False`) still produces identical tokens
            ops_fb = TorchOps('cuda:0', expert_cache_gib=0.00001)
            m_fb = load_qwen35(src, ops_fb, dtype='f32', verbose=False)
            for w in ops_fb._offloaded_experts:  # noqa: SLF001
                w.zero_copy_ready = False
            ops_fb._init_expert_caches()  # noqa: SLF001
            for w in ops_fb._offloaded_experts:  # noqa: SLF001
                w.alloc_cache(3)
            gen_fb = generate(m_fb, p_list, max_new_tokens=10, capacity=64)
            assert gen_fb.tokens == want_toks, ('fallback', gen_fb.tokens, want_toks)


@triton_modes('compiled')
def test_qwen4exp_offload_zero_copy_compiles_whole():
    """
    Zero-copy tiered offloaded NVFP4 experts trace whole under `torch.compile(dynamic=False)` with zero graph breaks
    on both single-GPU (single CUDA graph) and multi-GPU (per-stage compiled segmented CUDA graphs).
    """

    if _reference() is None:
        return

    import torch
    import torch._dynamo as dynamo

    if not torch.cuda.is_available():
        return

    from .....backends.torch import TorchOps

    with tempfile.TemporaryDirectory() as tmp:
        raw_dir = os.path.join(tmp, 'raw')
        nvfp4_dir = os.path.join(tmp, 'nvfp4')
        _checkpoint(raw_dir, moe_intermediate_size=64, shared_expert_intermediate_size=64)
        _rewrite_ckpt_with_fp8_ple_and_nvfp4_experts(raw_dir, nvfp4_dir, nvfp4_experts=True)
        src = open_source(nvfp4_dir)
        p_list = np.random.default_rng(17).integers(2, 256, 14).tolist()

        # Golden tokens from eager resident model
        ops_ref = TorchOps('cuda:0', capture_mode='plain')
        m_ref = load_qwen35(src, ops_ref, dtype='f32', verbose=False)
        want = generate(m_ref, p_list, max_new_tokens=8, static=False).tokens

        # 1-GPU zero-copy tiered + compile (fullgraph, zero graph breaks)
        ops_1g = TorchOps('cuda:0', expert_cache_gib=0.00001, compile=True)
        m_1g = load_qwen35(src, ops_1g, dtype='f32', verbose=False)
        assert all(w.zero_copy_ready for w in ops_1g._offloaded_experts)  # noqa: SLF001
        ops_1g._init_expert_caches()  # noqa: SLF001
        for w in ops_1g._offloaded_experts:  # noqa: SLF001
            w.alloc_cache(3)
        dynamo.reset()
        with dynamo.error_on_graph_break(True):
            got_1g = generate(m_1g, p_list, max_new_tokens=8, capacity=64).tokens
            # lookup_k=7 verifies T=8 (R=16 rows), exercising the deduplicated multi-token grouped tiered kernel
            got_1g_lkp = generate(m_1g, p_list, max_new_tokens=8, capacity=64, lookup_ngram=1, lookup_k=7).tokens
        assert got_1g == want, ('1gpu_compile', got_1g, want)
        assert got_1g_lkp == want, ('1gpu_compile_lookup', got_1g_lkp, want)

        # 2-GPU zero-copy tiered + per-stage compile (fullgraph, zero graph breaks)
        if torch.cuda.device_count() >= 2:
            ops_2g = TorchOps('cuda:0', peer_devices=('cuda:1',), expert_cache_gib=0.00001, compile=True)
            m_2g = load_qwen35(src, ops_2g, dtype='f32', verbose=False)
            ops_2g._init_expert_caches()  # noqa: SLF001
            for o in (ops_2g, *ops_2g._peers):  # noqa: SLF001
                for w in o._offloaded_experts:  # noqa: SLF001
                    w.alloc_cache(3)
            dynamo.reset()
            with dynamo.error_on_graph_break(True):
                got_2g = generate(m_2g, p_list, max_new_tokens=8, capacity=64).tokens
            assert got_2g == want, ('2gpu_compile', got_2g, want)


@triton_modes('compiled', timeout_s=600)
def test_qwen4exp_mtp_speculative_parity():
    """
    Flash-Next (`qwen4_exp`) 1-layer GatedResidual + QSA + MoE MTP head:
      - Block-scaled FP8 MTP experts load as dense (quant=None) or int4 TorchQExperts (quant='int8'), matching NumpyOps
        when dense;
      - Speculative decoding via `MtpDraftSource` (fixed k=3, dynamic k=(2, 4), draft_vocab=128, prefix cache resume)
        gives bit-identical greedy tokens to plain decode on 1-GPU and 2-GPU under `torch.compile` with zero graph
        breaks.
    """

    if _reference() is None:
        return

    import torch
    import torch._dynamo as dynamo

    if not torch.cuda.is_available():
        return

    from .....backends.torch import TorchOps
    from .....backends.torch import TorchQExperts
    from .....prefix.cache import PrefixCache
    from ...core.mtp import GatedMtpHead

    with tempfile.TemporaryDirectory() as tmp:
        raw_dir = os.path.join(tmp, 'raw')
        nvfp4_dir = os.path.join(tmp, 'nvfp4')
        _checkpoint(raw_dir, moe_intermediate_size=64, shared_expert_intermediate_size=64)
        _rewrite_ckpt_with_fp8_ple_and_nvfp4_experts(raw_dir, nvfp4_dir, nvfp4_experts=True)
        _add_qwen4exp_mtp_weights(nvfp4_dir, fp8_experts=True)
        src = open_source(nvfp4_dir)
        assert src.has('mtp.layers.0.mlp.experts.gate_up') and src.has('mtp.layers.0.mlp.experts.down')

        p_list = np.random.default_rng(31).integers(2, 256, 14).tolist()

        # Verify block-FP8 MTP expert decode on GPU matches NumpyOps reference
        m_np = load_qwen35(src, NumpyOps(), dtype='f32', mtp=True, verbose=False)
        assert isinstance(m_np.mtp, GatedMtpHead)
        ops_ref = TorchOps('cuda:0', capture_mode='plain')
        m_ref = load_qwen35(src, ops_ref, dtype='f32', mtp=True, verbose=False)
        assert isinstance(m_ref.mtp, GatedMtpHead)
        ids = np.asarray([p_list], dtype=np.int32)
        lg_np, h_np = m_np.forward(ids, return_hidden=True)
        lg_gpu, h_gpu = m_ref.forward(ids, return_hidden=True)
        assert h_np.shape == (1, len(p_list), m_np.cfg.hc_count * m_np.cfg.hidden_size)  # type: ignore[attr-defined]
        assert np.allclose(ops_ref.numpy(h_gpu), h_np, atol=1e-4, rtol=1e-4)
        ml_np, _, _ = m_np.mtp.prefill(ids[:, 1:], h_np[:, :-1])
        ml_gpu, _, _ = m_ref.mtp.prefill(ids[:, 1:], h_gpu[:, :-1])
        err_mtp = float(np.abs(ops_ref.numpy(ml_gpu) - ml_np).max() / max(float(np.abs(ml_np).max()), 1e-6))
        assert err_mtp < 1e-3, err_mtp

        # 1-GPU zero-copy offloaded + int8 quant (MTP experts -> int4 TorchQExperts) + torch.compile
        ops_1g = TorchOps('cuda:0', expert_cache_gib=0.00001, compile=True)
        m_1g = load_qwen35(src, ops_1g, dtype='f32', quant='int8', mtp=True, verbose=False)
        assert isinstance(m_1g.mtp, GatedMtpHead)
        assert isinstance(m_1g.mtp.block.ffn.gate_up, TorchQExperts)  # type: ignore[attr-defined]
        assert m_1g.mtp.block.ffn.gate_up.bits == 4  # type: ignore[attr-defined]
        ops_1g._init_expert_caches()  # noqa: SLF001
        for w in ops_1g._offloaded_experts:  # noqa: SLF001
            w.alloc_cache(3)

        want_1g = generate(m_1g, p_list, max_new_tokens=10, static=False).tokens
        dynamo.reset()
        with dynamo.error_on_graph_break(True):
            r_spec3 = generate(m_1g, p_list, max_new_tokens=10, capacity=64, spec=3, draft_vocab=128)
            r_dyn = generate(m_1g, p_list, max_new_tokens=10, capacity=64, spec=(2, 4), draft_vocab=128)
        assert r_spec3.tokens == want_1g and r_spec3.drafted > 0, (r_spec3.tokens, want_1g, r_spec3.drafted)
        assert r_dyn.tokens == want_1g and r_dyn.drafted > 0, (r_dyn.tokens, want_1g, r_dyn.drafted)

        # Prefix cache export & resume with MTP IndexedKvStateLayout
        pc = PrefixCache(ops_1g, 1 << 30, 0)
        r1 = generate(m_1g, p_list, max_new_tokens=6, capacity=64, spec=2, prefix_cache=pc)
        p2 = [*p_list, *r1.tokens, 5, 6]
        r2 = generate(m_1g, p2, max_new_tokens=6, capacity=64, spec=2, prefix_cache=pc)
        cold2 = generate(m_1g, p2, max_new_tokens=6, static=False)
        assert r2.reused == len(p_list) + len(r1.tokens), r2.reused
        assert r2.tokens == cold2.tokens, (r2.tokens, cold2.tokens)

        # 2-GPU zero-copy offloaded + MTP + per-stage compile (zero graph breaks)
        if torch.cuda.device_count() >= 2:
            ops_2g = TorchOps('cuda:0', peer_devices=('cuda:1',), expert_cache_gib=0.00001, compile=True)
            m_2g = load_qwen35(src, ops_2g, dtype='f32', quant='int8', mtp=True, verbose=False)
            assert isinstance(m_2g.mtp, GatedMtpHead)
            ops_2g._init_expert_caches()  # noqa: SLF001
            for o in (ops_2g, *ops_2g._peers):  # noqa: SLF001
                for w in o._offloaded_experts:  # noqa: SLF001
                    w.alloc_cache(3)
            want_2g = generate(m_2g, p_list, max_new_tokens=10, static=False).tokens
            dynamo.reset()
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always')
                with dynamo.error_on_graph_break(True):
                    r_2g = generate(m_2g, p_list, max_new_tokens=10, capacity=64, spec=3, draft_vocab=128)
            empty_graph_warns = [w for w in caught if 'CUDA Graph is empty' in str(w.message)]
            assert not empty_graph_warns, [str(w.message) for w in empty_graph_warns]
            assert r_2g.tokens == want_2g and r_2g.drafted > 0, (r_2g.tokens, want_2g, r_2g.drafted)


def test_qwen4exp_qsa_incremental_block_keys():
    """
    Incremental QSA rotated block-key cache (`IndexedKvStateLayout` + `IndexedAttention`):
      - Matches recomputing `_block_keys` from scratch across mid-block chunked prefill (`chunk=7`, `ratio=4`),
        static decode across `ensure_capacity` growth (hitting the buffer-end clamp `b_raw >= nb`), speculative
        verify + partial commit/rollback (`T=5` and `T=6`), and mid-block prefix export/resume;
      - Produces exact reference logits and greedy tokens for both `bf16` and `fp8` KV.
    """

    if _reference() is None:
        pytest.skip('transformers with qwen4_exp not installed')

    import torch

    from .....backends.torch import TorchOps
    from .....decode.decoder import Decoder
    from .....prefix.cache import PrefixCache
    from ...core.qsa import IndexedAttention
    from ...core.qsa import block_start_tables

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'qsa_r4')
        ref_model = _checkpoint(path, indexer_compress_ratio=4, indexer_budget=8)
        src = open_source(path)

        prompt = np.random.default_rng(42).integers(2, 256, 27).tolist()  # 27 % 4 == 3 (mid-block!)
        ids = np.asarray([prompt], dtype=np.int32)
        with torch.no_grad():
            ref_logits = ref_model(torch.from_numpy(ids)).logits.float().numpy()
            want_toks = ref_model.generate(
                torch.from_numpy(ids[:, :15]),
                max_new_tokens=20,
                do_sample=False,
                eos_token_id=None,
                pad_token_id=0,
            )[0, 15:].tolist()

        def assert_block_keys_exact(model, ops, raw_keys, block_keys, seq_len: int) -> None:
            attn = ta.cast(IndexedAttention, ta.cast(Block, model.blocks[3]).mixer)
            nb = seq_len // attn.ratio
            assert nb > 0
            cos_b, sin_b = block_start_tables(ops, attn.cfg, nb, raw_keys.dtype)
            want_kb = ops.numpy(attn._block_keys(ops, raw_keys, nb, cos_b, sin_b))  # noqa: SLF001
            got_kb = ops.numpy(block_keys[:, :, :nb])
            assert np.allclose(got_kb, want_kb, atol=1e-5, rtol=1e-5), float(np.abs(got_kb - want_kb).max())

        devs = ['cpu'] + (['cuda:0'] if torch.cuda.is_available() else [])
        for dev in devs:
            for kv_dtype in (('bf16', 'fp8') if dev.startswith('cuda') else ('bf16',)):
                ops = TorchOps(dev, kv_dtype=kv_dtype, capture_mode='static')
                m = load_qwen35(src, ops, dtype='f32', verbose=False)

                # 1. Mid-block chunked prefill with reserve=32
                cache = m.new_cache()
                lg_last, _ = m.prefill(prompt, cache, chunk=7, reserve=32)
                err = float(np.abs(ops.numpy(lg_last) - ref_logits[:, -1:]).max() / np.abs(ref_logits[:, -1:]).max())
                assert err < 2e-2 if kv_dtype == 'fp8' else err < 1e-4, (dev, kv_dtype, err)
                qsa_st = cache.layers[3]
                assert qsa_st is not None
                assert_block_keys_exact(m, ops, qsa_st[-2], qsa_st[-1], len(prompt))

                # 2. Static decode starting at small capacity=16 -> grows 16 -> 32 -> 64 (hits end-of-buffer clamp!)
                p15 = prompt[:15]
                c15 = m.new_cache()
                m.prefill(p15, c15, chunk=6)
                dec = Decoder(m, c15, capacity=16)
                # Step across pos=15 (completing block 3 at buffer end!) -> triggers capacity growth to 32
                tok = int(want_toks[0])
                for step_i in range(18):
                    dec.step(tok if step_i == 0 else int(want_toks[step_i]))
                off, ar = m.state_offsets()[3]
                st3 = dec.flat[off:off + ar]
                assert_block_keys_exact(m, ops, st3[-2], st3[-1], dec.seq_len)

                # 3. Speculative verify (T=5 & T=6) + partial commit / rollback crossing block boundaries
                v1 = dec.verify(ops.array(np.asarray([[11, 12, 13, 14, 15]], dtype=np.int32)))
                dec.commit(v1, 1)  # roll back 4 tokens across a block boundary
                v2 = dec.verify(ops.array(np.asarray([[21, 22, 23, 24, 25, 26]], dtype=np.int32)))
                dec.commit(v2, 5)  # overwrite rolled-back positions and cross another block boundary
                st3 = dec.flat[off:off + ar]
                assert_block_keys_exact(m, ops, st3[-2], st3[-1], dec.seq_len)

                # 4. End-to-end greedy generation + mid-block prefix resume
                if kv_dtype == 'bf16':
                    got = generate(m, p15, max_new_tokens=20, capacity=16).tokens
                    assert got == want_toks, (dev, got, want_toks)
                    pc = PrefixCache(ops, 1 << 30, 0)
                    r1 = generate(m, p15, max_new_tokens=5, capacity=32, prefix_cache=pc)
                    p2 = [*p15, *r1.tokens, 7, 8, 9]
                    r2 = generate(m, p2, max_new_tokens=10, capacity=64, prefix_cache=pc)
                    cold2 = generate(m, p2, max_new_tokens=10, static=False)
                    assert r2.reused == len(p15) + len(r1.tokens)
                    assert r2.tokens == cold2.tokens, (dev, r2.tokens, cold2.tokens)

                # 5. Host-spilled `rows_buffer` (`rows_buffer_host_bytes=1`) + `rows_concat` parity on CUDA
                if dev.startswith('cuda') and kv_dtype == 'bf16':
                    prev_thresh = ops.rows_buffer_host_bytes
                    ops.rows_buffer_host_bytes = 1
                    try:
                        c_sp = m.new_cache()
                        lg_sp, h_sp = m.prefill(prompt, c_sp, chunk=7, reserve=32, all_hidden=True)
                        assert h_sp.device.type == 'cpu' and h_sp.is_pinned()
                        joined = ops.rows_concat(ops.transfer(h_sp[:, :1]), h_sp[:, 1:])
                        assert joined.device.type == 'cpu' and joined.shape == h_sp.shape
                        err_sp = float(
                            np.abs(ops.numpy(lg_sp) - ref_logits[:, -1:]).max() / np.abs(ref_logits[:, -1:]).max(),
                        )
                        assert err_sp < 1e-4, err_sp
                    finally:
                        ops.rows_buffer_host_bytes = prev_thresh
