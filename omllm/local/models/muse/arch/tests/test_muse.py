"""
Muse Glimmer 1.5 (`muse_glimmer` / `muse_glimmer_text`): config parsing, source loading (dense nested, dense flat,
and ModelOpt 2-D NVFP4 with native projection fusion and vision-tower skipping), sliding-window bounded KV state,
black-box float32 parity against `transformers.MuseGlimmerForConditionalGeneration`, multi-token speculative verify
and `PrefixCache` across sliding-window wraparound, zero-graph-break `torch.compile` tracing (bf16 & fp8 KV), and
injector wiring.
"""
import json
import os.path
import tempfile
import typing as ta

import numpy as np
import pytest

from .....api import generate
from .....arch.loading import load_qwen35
from .....arch.registry import architecture_for
from .....backends.inject import BackendConfig
from .....core.block import Block
from .....core.cache import Cache
from .....core.model import Qwen35
from .....decode.decoder import Decoder
from .....decode.inject import DecodeConfig
from .....inject.inject import create_engine
from .....load.inject import LoadConfig
from .....load.weights import open_source
from .....ops.base import Ops
from .....ops.reference import NumpyOps
from .....prefix.cache import PrefixCache
from .....prefix.inject import PrefixConfig
from .....serve.inject import ServeConfig
from .....spec.inject import SpecConfig
from .....spec.oracle import OracleDraftSource
from .....tests.test_parity import rel_err
from .....tests.tritonmodes import triton_modes
from ...core.config import MuseConfig
from ...core.config import muse_config_from_hf
from ...load.sources import MuseHFSource
from ..muse import MuseArchitecture
from .checkpoints import RELEASED_CONFIG
from .checkpoints import muse_test_config
from .checkpoints import muse_tokenizer_json
from .checkpoints import write_muse_checkpoint


##


def _load(path: str, ops: Ops, *, dtype: str = 'f32') -> Qwen35:
    return load_qwen35(open_source(path), ops, dtype=dtype, verbose=False)


def test_config_forms():
    c = muse_config_from_hf(RELEASED_CONFIG, generation_config={'eos_token_id': [200001, 200008]})
    assert (c.vocab_size, c.hidden_size, c.intermediate_size) == (202048, 6656, 19968)
    assert (c.num_layers, c.num_attention_heads, c.num_key_value_heads, c.head_dim) == (52, 32, 2, 128)
    assert c.sliding_window == 2048 and c.rope_theta == 500000.0
    assert c.qk_scale_factor == pytest.approx(3.87)
    assert c.output_multiplier == pytest.approx(0.19611613513818404)
    assert c.final_logit_softcapping == pytest.approx(20.0)
    assert (c.rms_norm_eps, c.post_norm_eps) == (1e-5, 1e-8)
    assert c.eos_ids == (200001, 200008) and c.eos_id == 200001
    assert [i for i in range(52) if not c.is_local(i)] == list(range(3, 52, 4))
    assert [i for i in range(52) if c.uses_rope(i)] == [i for i in range(52) if i % 4 != 3]

    flat = muse_config_from_hf(muse_test_config(flat=True))
    assert (flat.num_layers, flat.sliding_window, flat.head_dim) == (8, 8, 32)
    assert [i for i in range(8) if not flat.is_local(i)] == [3, 7]

    for bad, why in (
            (dict(hidden_activation='gelu'), 'activation'),
            (dict(attention_bias=True), 'attention_bias'),
            (dict(rope_parameters={'rope_type': 'yarn', 'rope_theta': 500000.0}), 'rope_type'),
            (dict(layer_types=['sliding_attention', 'unknown'] * 4), 'layer_types'),
            (dict(layer_rope_theta=[500000.0, 10000.0] * 4), 'multiple nonzero'),
    ):
        with pytest.raises(ValueError, match=why):
            muse_config_from_hf(muse_test_config(flat=True, **bad))


def test_source_and_structure():
    with tempfile.TemporaryDirectory() as tmp:
        write_muse_checkpoint(tmp, nvfp4=False, flat=False, include_vision_stub=True)
        src = open_source(tmp)
        assert isinstance(src, MuseHFSource) and isinstance(src.config, MuseConfig)

        cfg = src.config
        arch = architecture_for(cfg)
        assert isinstance(arch, MuseArchitecture)
        names = arch.param_names(cfg)
        assert set(names) == set(src.names()), set(names) ^ set(src.names())
        assert not any('vision' in n for n in src.names())

        # Zero-centered per-layer norms have +1 applied; final norm is non-centered
        assert abs(float(src.get('layers.0.input_layernorm.weight').mean()) - 1.0) < 0.1
        assert abs(float(src.get('norm.weight').mean()) - 1.0) < 0.1

        # Flat checkpoint loads identically for the same seed
        with tempfile.TemporaryDirectory() as tmp_flat:
            write_muse_checkpoint(tmp_flat, nvfp4=False, flat=True)
            src_flat = open_source(tmp_flat)
            assert set(src_flat.names()) == set(src.names())
            for n in ('embed_tokens.weight', 'layers.0.input_layernorm.weight', 'lm_head.weight'):
                assert np.array_equal(src_flat.get(n), src.get(n))

        # NVFP4 checkpoint exposes 2-D MicroscaledMatrix and fuses qkvg + gate_up natively on Torch
        with tempfile.TemporaryDirectory() as tmp_fp4:
            write_muse_checkpoint(tmp_fp4, nvfp4=True, include_vision_stub=True)
            src_fp4 = open_source(tmp_fp4)
            mm_q = src_fp4.get_microscaled_matrix('layers.0.self_attn.q_proj.weight')
            assert mm_q is not None and mm_q.fmt == 'nvfp4' and mm_q.shape == (128, 64)
            assert np.array_equal(src_fp4.get('layers.0.self_attn.q_proj.weight'), mm_q.dequantize())
            assert src_fp4.get_microscaled_matrix('layers.0.input_layernorm.weight') is None

            # NumpyOps falls back to dense dequantized weights transparently
            np_ops = NumpyOps()
            m_np = load_qwen35(src_fp4, np_ops, dtype='f32', verbose=False)
            logits_np = np_ops.numpy(m_np.forward(np.asarray([[1, 2, 3]])))
            assert logits_np.shape == (1, 3, cfg.vocab_size) and np.isfinite(logits_np).all()

            try:
                from .....backends.torch import TorchMicroscaledWeight
                from .....backends.torch import TorchOps
            except ImportError:
                return
            t_ops = TorchOps('cpu', triton=False)
            m_t = load_qwen35(src_fp4, t_ops, dtype='f32', verbose=False)
            assert isinstance(m_t.embed, TorchMicroscaledWeight)
            assert isinstance(m_t.head._weight, TorchMicroscaledWeight)  # type: ignore[attr-defined]  # noqa: SLF001
            blk0 = m_t.blocks[0]
            assert isinstance(blk0, Block)
            attn0, mlp0 = blk0.mixer, blk0.ffn
            assert isinstance(attn0._wqkvg, TorchMicroscaledWeight)  # type: ignore[attr-defined]  # noqa: SLF001
            assert isinstance(mlp0._w_gate_up, TorchMicroscaledWeight)  # type: ignore[attr-defined]  # noqa: SLF001
            logits_t = t_ops.numpy(m_t.forward(np.asarray([[1, 2, 3]])))
            assert rel_err(logits_t, logits_np) < 1e-4


def test_local_layers_keep_a_window():
    """
    Local sliding-window layers keep at most `window - 1` keys/values in functional caches, snapshots, and static
    decoder buffers (whose rolling capacity is `window - 1 + max_t`), while global NoPE layers grow with context.
    """

    with tempfile.TemporaryDirectory() as tmp:
        write_muse_checkpoint(tmp)
        ops = NumpyOps()
        model = _load(tmp, ops)
        cfg = model.cfg
        assert isinstance(cfg, MuseConfig)
        kept = cfg.sliding_window - 1

        local = [cfg.is_local(i) for i in range(cfg.num_layers)]
        assert sum(local) == 6 and len(local) == 8

        def kv_lens(states: ta.Sequence[ta.Any]) -> tuple[set[int], set[int]]:
            lens = [int(states[i][0].shape[2]) for i in range(cfg.num_layers)]
            return {n for n, loc in zip(lens, local) if loc}, {n for n, loc in zip(lens, local) if not loc}

        ids = np.arange(1, 29, dtype=np.int64).reshape(1, -1)
        cache = model.new_cache()
        model.forward(ids[:, :3], cache)
        assert kv_lens(cache.layers) == ({3}, {3})
        model.forward(ids[:, 3:20], cache)
        assert kv_lens(cache.layers) == ({kept}, {20})

        for capacity in (32, 128):
            dec = Decoder(model, cache.snapshot(ops), capacity=capacity)
            states = [st for _, st in dec._layers(dec.flat)]  # noqa
            # RunningKvStateLayout allocates a small rolling ring buffer independent of full `capacity`
            local_lens, global_lens = kv_lens(states)
            assert global_lens == {capacity}
            assert max(local_lens) < capacity
            exported = dec.export_cache()
            assert kv_lens(exported.layers) == ({kept}, {20})

        # Starting a decoder before the window has filled and stepping well past 3 * window (triggers make_room!)
        short = model.new_cache()
        model.forward(ids[:, :3], short)
        dec = Decoder(model, short, capacity=64)
        want_full = ops.numpy(model.forward(ids))
        got_steps = np.concatenate([ops.numpy(dec.step(int(t))) for t in ids[0, 3:]], 0)
        assert rel_err(got_steps, want_full[0, 3:]) < 1e-4


def test_parity_against_transformers():
    """
    Black-box exact float32 parity against `transformers.MuseGlimmerForConditionalGeneration` (imported only here):
    prefill across 3.5 sliding windows, multi-chunk prefill, functional decode, static `Decoder` across window
    wraparound (`make_room`), multi-token verify/commit (`OracleDraftSource`), `PrefixCache` snapshot/restore, and
    NVFP4 native loading on CPU & CUDA (bf16 & fp8 KV).
    """

    try:
        import torch
        from transformers import MuseGlimmerConfig
        from transformers import MuseGlimmerForConditionalGeneration
        from transformers import MuseGlimmerTextConfig
        from transformers import MuseGlimmerVisionConfig
    except ImportError:
        pytest.skip('transformers with MuseGlimmerForConditionalGeneration not installed')

    from .....backends.torch import TorchOps

    torch.manual_seed(0)
    tc_dict = muse_test_config(flat=True)
    hf_cfg = MuseGlimmerConfig(
        text_config=MuseGlimmerTextConfig(**tc_dict),
        vision_config=MuseGlimmerVisionConfig(
            hidden_size=16,
            intermediate_size=32,
            num_hidden_layers=1,
            num_attention_heads=2,
            layer_types=['full_attention'],
        ),
    )
    hf_model = MuseGlimmerForConditionalGeneration(hf_cfg).to(torch.float32).eval()

    seq_len = 28  # 3.5x sliding_window=8
    ids = np.random.default_rng(42).integers(0, tc_dict['vocab_size'], (1, seq_len), dtype=np.int64)
    with torch.no_grad():
        hf_logits = hf_model(input_ids=torch.from_numpy(ids)).logits.numpy()

    with tempfile.TemporaryDirectory() as tmp:
        hf_model.save_pretrained(tmp)
        with open(os.path.join(tmp, 'tokenizer.json'), 'w') as f:
            json.dump(muse_tokenizer_json(tc_dict['vocab_size']), f)

        # 1. Exact parity on NumpyOps and TorchOps (CPU + CUDA if present)
        backend_list: list[Ops] = [NumpyOps(), TorchOps('cpu', capture_mode='static', triton=False)]
        if torch.cuda.is_available():
            backend_list.append(TorchOps('cuda', triton=True))

        for ops in backend_list:
            model = _load(tmp, ops, dtype='f32')

            # Full prefill
            got_full = ops.numpy(model.forward(ids))
            e_full = rel_err(got_full, hf_logits)
            assert e_full < 1e-4, (ops.name, 'full', e_full)

            # Multi-chunk prefill past sliding window
            cache = Cache(model.cfg)
            parts = [ops.numpy(model.forward(ids[:, s:min(s + 5, seq_len)], cache)) for s in range(0, seq_len, 5)]
            e_chunk = rel_err(np.concatenate(parts, 1), hf_logits)
            assert e_chunk < 1e-4, (ops.name, 'chunked', e_chunk)

            # Static Decoder starting before window fills and crossing multiple make_room compactions
            c3 = Cache(model.cfg)
            model.forward(ids[:, :3], c3)
            dec = Decoder(model, c3, capacity=64)
            step_logits = np.concatenate([ops.numpy(dec.step(int(t))) for t in ids[0, 3:]], 0)
            e_dec = rel_err(step_logits, hf_logits[0, 3:])
            assert e_dec < 1e-4, (ops.name, 'decoder', e_dec)

            # Multi-token speculative verify/commit across window boundary matches plain greedy decode
            plain = generate(model, ids[0, :5].tolist(), max_new_tokens=20, capacity=64)
            oracle = OracleDraftSource(
                ops,
                vocab_size=model.cfg.vocab_size,
                k=4,
                fn=lambda cur, k: [cur[-1]] * k,
            )
            spec = generate(model, ids[0, :5].tolist(), max_new_tokens=20, capacity=64, draft=oracle)
            assert spec.tokens == plain.tokens, (ops.name, 'spec_verify', spec.tokens, plain.tokens)

            # PrefixCache snapshot & restore across sliding window boundary
            pc = PrefixCache(ops, 1 << 30, 0)
            r1 = generate(model, ids[0, :14].tolist(), max_new_tokens=10, capacity=64, prefix_cache=pc)
            r2 = generate(
                model,
                ids[0, :14].tolist() + list(r1.tokens[:5]),
                max_new_tokens=5,
                capacity=64,
                prefix_cache=pc,
            )
            assert r2.reused >= 14
            assert r2.tokens == r1.tokens[5:10], (ops.name, 'prefix_cache')

        # 2. CUDA FP8 KV decode: Triton kernels match composed FP8 exactly on prefill & first step (later
        # autoregressive steps can flip an E4M3 rounding boundary from 1-ULP f32 differences), and stay close to f32.
        if torch.cuda.is_available():
            fp8_prefill, fp8_outs = {}, {}
            for tr in (False, True):
                ops_fp8 = TorchOps('cuda', triton=tr, kv_dtype='fp8')
                m_fp8 = _load(tmp, ops_fp8, dtype='f32')
                c_fp8 = Cache(m_fp8.cfg)
                fp8_prefill[tr] = ops_fp8.numpy(m_fp8.forward(ids[:, :10], c_fp8))
                dec_fp8 = Decoder(m_fp8, c_fp8, capacity=64)
                fp8_outs[tr] = np.concatenate([ops_fp8.numpy(dec_fp8.step(int(t))) for t in ids[0, 10:]], 0)
            assert rel_err(fp8_prefill[True], fp8_prefill[False]) < 1e-4
            assert rel_err(fp8_outs[True][:1], fp8_outs[False][:1]) < 1e-4
            assert rel_err(fp8_outs[True], fp8_outs[False]) < 2e-2
            l2_err = float(np.linalg.norm(fp8_outs[True] - hf_logits[0, 10:]) / np.linalg.norm(hf_logits[0, 10:]))
            assert l2_err < 0.25, l2_err


@triton_modes('compiled', timeout_s=300)
def test_compiled_steps_trace_whole():
    """
    Synthetic NVFP4 Muse checkpoint compiled with `TorchOps('cuda', compile=True)` for both `bf16` and `fp8` KV under
    `torch._dynamo.error_on_graph_break(True)`: plain decode (T=1) and multi-token verify (T=5) trace with zero graph
    breaks and zero recompiles across sliding-window wraparound and varying prompt lengths.
    """

    import torch
    import torch._dynamo as dynamo

    if not torch.cuda.is_available():
        pytest.skip('CUDA not available')

    from .....backends.torch import TorchOps

    counters = dynamo.utils.counters
    with tempfile.TemporaryDirectory() as tmp:
        write_muse_checkpoint(tmp, nvfp4=True, include_vision_stub=True)
        src = open_source(tmp)
        prompt = np.random.default_rng(19).integers(0, src.config.vocab_size, 12).tolist()

        for kv_dtype in ('bf16', 'fp8'):
            dynamo.reset()
            counters.clear()

            ops = TorchOps('cuda', compile=True, kv_dtype=kv_dtype)
            model = load_qwen35(src, ops, dtype='bf16', verbose=False)

            def plain(p=prompt):
                return generate(model, p, max_new_tokens=18, capacity=64)

            def spec(p=prompt):
                rounds: list[int] = []

                def every_other(cur, k):
                    rounds.append(len(cur))
                    return [cur[-1]] * k if len(rounds) % 2 == 0 else []

                return generate(
                    model,
                    p,
                    max_new_tokens=18,
                    capacity=64,
                    draft=OracleDraftSource(ops, vocab_size=model.cfg.vocab_size, k=4, fn=every_other),
                )

            with dynamo.error_on_graph_break(True):
                plain(prompt[:1])
                spec(prompt[:1])

            graphs = counters['stats']['unique_graphs']
            assert graphs >= 2, f'kv={kv_dtype}: only {graphs} graphs compiled'

            # Subsequent calls with longer prompts crossing multiple sliding windows must not recompile
            r_plain = plain(prompt)
            r_spec = spec(prompt)
            assert r_spec.tokens == r_plain.tokens, f'kv={kv_dtype}: compiled spec != plain'
            again = counters['stats']['unique_graphs']
            assert again == graphs, f'kv={kv_dtype}: {again - graphs} steps recompiled'
            print(f'muse nvfp4 kv={kv_dtype}: {graphs} compiled graphs, 0 graph breaks, 0 recompiles')


def test_injector_wiring():
    with tempfile.TemporaryDirectory() as tmp:
        write_muse_checkpoint(tmp, nvfp4=True)
        engine = create_engine(
            backend=BackendConfig(backend='numpy'),
            load=LoadConfig(model=tmp, dtype='f32'),
            decode=DecodeConfig(capacity=64),
            spec=SpecConfig(),
            prefix=PrefixConfig(device_mib=16, host_mib=0),
            serve=ServeConfig(),
        )
        assert engine.protocol.name == 'muse'
        assert engine.describe_format()['chat_format'] == 'muse'
