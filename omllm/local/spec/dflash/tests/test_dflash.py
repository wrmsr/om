# ruff: noqa: N803 N806
"""
DFlash / DFlash-2 speculative drafter (spec/dflash/): config parsing, sibling/nested assistant discovery, native
NVFP4 projection fusion (`kv_proj`, `gate_up_proj`), exact greedy equivalence to plain target decoding across both
target and drafter sliding-window boundaries, temperature-sampled candidate-selector rejection sampling, prefix-cache
snapshot/restore, prompt-lookup fallback wrapping, DI serving engine wiring, and zero-graph-break `torch.compile`
tracing (bf16 & fp8 KV).
"""
import json
import os.path
import tempfile
import typing as ta

import numpy as np
import pytest

from ....api import generate
from ....arch.loading import load_qwen35
from ....backends.inject import BackendConfig
from ....decode.inject import DecodeConfig
from ....decode.sampling import Sampler
from ....inject.inject import create_engine
from ....load.inject import LoadConfig
from ....load.weights import open_source
from ....models.muse.arch.tests.checkpoints import _nvfp4_2d
from ....models.muse.arch.tests.checkpoints import write_muse_checkpoint
from ....models.muse.arch.tests.checkpoints import write_safetensors
from ....models.muse.load.sources import MuseHFSource
from ....ops.base import Ops
from ....ops.reference import NumpyOps
from ....prefix.cache import PrefixCache
from ....prefix.inject import PrefixConfig
from ....serve.inject import ServeConfig
from ....serve.serving import Request
from ....tests.tritonmodes import triton_modes
from ...inject import SpecConfig
from ...lookup import LookupDraftSource
from ...registry import head_draft_source
from ..config import DFlashConfig
from ..config import dflash_config_from_hf
from ..drafter import DFlashDrafter
from ..source import DFlashDraftSource


##


RELEASED_DFLASH2_CONFIG: ta.Mapping[str, ta.Any] = {
    'architectures': ['DFlash2DraftModel'],
    'model_type': 'qwen3',
    'hidden_size': 6656,
    'intermediate_size': 19968,
    'num_hidden_layers': 5,
    'num_attention_heads': 32,
    'num_key_value_heads': 8,
    'head_dim': 128,
    'rms_norm_eps': 1e-5,
    'rope_parameters': {'rope_theta': 500000.0, 'rope_type': 'default'},
    'vocab_size': 202048,
    'hidden_act': 'silu',
    'attention_bias': False,
    'sliding_window': 2048,
    'use_sliding_window': True,
    'layer_types': ['sliding_attention'] * 5,
    'dflash_config': {
        'block_size': 16,
        'mask_token_id': 201818,
        'target_layer_ids': [1, 13, 25, 37, 49],
        'conv_kernel_size': 2,
        'conv_group_size': 16,
        'selector_rank': 256,
        'selector_top_k': 16,
    },
}


def dflash_test_config(
        *,
        conv_kernel_size: int = 2,
        selector_rank: int = 16,
        sliding_window: int | None = 8,
        block_size: int = 8,
        **overrides: ta.Any,
) -> dict[str, ta.Any]:
    cfg: dict[str, ta.Any] = {
        'architectures': ['DFlash2DraftModel'],
        'model_type': 'qwen3',
        'hidden_size': 64,
        'intermediate_size': 128,
        'num_hidden_layers': 2,
        'num_attention_heads': 4,
        'num_key_value_heads': 2,
        'head_dim': 32,
        'rms_norm_eps': 1e-5,
        'rope_parameters': {'rope_theta': 500000.0, 'rope_type': 'default'},
        'vocab_size': 320,
        'hidden_act': 'silu',
        'attention_bias': False,
        'sliding_window': sliding_window,
        'use_sliding_window': sliding_window is not None,
        'layer_types': [('sliding_attention' if sliding_window is not None else 'full_attention')] * 2,
        'dflash_config': {
            'block_size': block_size,
            'mask_token_id': 270,
            'target_layer_ids': [1, 4, 6],
            'conv_kernel_size': conv_kernel_size,
            'conv_group_size': 16,
            'selector_rank': selector_rank,
            'selector_top_k': 8,
        },
    }
    cfg.update(overrides)
    return cfg


def write_dflash_checkpoint(
        path: str,
        cfg: ta.Mapping[str, ta.Any] | None = None,
        *,
        seed: int = 10,
        nvfp4: bool = False,
) -> dict[str, ta.Any]:
    cfg = dict(cfg if cfg is not None else dflash_test_config())
    dc_raw = cfg['dflash_config']
    rng = np.random.default_rng(seed)

    H = int(cfg['hidden_size'])
    I = int(cfg['intermediate_size'])  # noqa: E741
    L = int(cfg['num_hidden_layers'])
    Hq = int(cfg['num_attention_heads'])
    Hkv = int(cfg['num_key_value_heads'])
    D = int(cfg['head_dim'])
    V = int(cfg['vocab_size'])
    n_taps = len(dc_raw['target_layer_ids'])
    conv_k = int(dc_raw.get('conv_kernel_size', 0))
    conv_g = int(dc_raw.get('conv_group_size', 16))
    sel_r = int(dc_raw.get('selector_rank', 0))

    t: dict[str, tuple[str, np.ndarray]] = {}

    def put_dense(name: str, shape: tuple[int, ...], *, scale: float = 0.08) -> None:
        t[name] = ('F32', (rng.standard_normal(shape) * scale).astype(np.float32))

    def put_norm(name: str, size: int) -> None:
        t[name] = ('F32', (0.5 + rng.standard_normal((size,)) * 0.05).astype(np.float32))

    def put_lin(name: str, N: int, K: int, *, outer: float | None = None) -> None:
        if nvfp4:
            for suf, pair in _nvfp4_2d(rng, N, K, outer=outer, scalar_outer=True).items():
                t[name + suf] = pair
        else:
            put_dense(name, (N, K))

    put_lin('fc.weight', H, n_taps * H)
    put_norm('hidden_norm.weight', H)
    put_norm('norm.weight', H)

    for i in range(L):
        p = f'layers.{i}.'
        put_norm(p + 'input_layernorm.weight', H)
        put_norm(p + 'post_attention_layernorm.weight', H)
        put_norm(p + 'self_attn.q_norm.weight', D)
        put_norm(p + 'self_attn.k_norm.weight', D)

        qkv_outer = float(rng.uniform(0.008, 0.02))
        put_lin(p + 'self_attn.q_proj.weight', Hq * D, H, outer=qkv_outer)
        put_lin(p + 'self_attn.k_proj.weight', Hkv * D, H, outer=qkv_outer)
        put_lin(p + 'self_attn.v_proj.weight', Hkv * D, H, outer=qkv_outer)
        put_lin(p + 'self_attn.o_proj.weight', H, Hq * D)

        gu_outer = float(rng.uniform(0.008, 0.02))
        put_lin(p + 'mlp.gate_proj.weight', I, H, outer=gu_outer)
        put_lin(p + 'mlp.up_proj.weight', I, H, outer=gu_outer)
        put_lin(p + 'mlp.down_proj.weight', H, I)

        if conv_k > 0:
            G = H // conv_g
            for cname in ('attention_conv', 'mlp_conv'):
                bk = np.zeros((2, conv_k, H), dtype=np.float32)
                bk[:, 0, :] = 0.35 + rng.standard_normal((2, H)).astype(np.float32) * 0.05
                bk[:, 1, :] = rng.standard_normal((2, H)).astype(np.float32) * 0.05
                t[p + f'{cname}.base_kernel'] = ('F32', bk)
                put_dense(p + f'{cname}.kernel_projection.weight', (2 * conv_k * G, H), scale=0.03)

    if sel_r > 0:
        put_dense('candidate_selector.hidden_projection.weight', (sel_r, H), scale=0.03)
        put_dense('candidate_selector.predecessor_codebook', (V, sel_r), scale=0.2)
        put_dense('candidate_selector.successor_codebook', (V, sel_r), scale=0.5)

    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, 'config.json'), 'w') as f:
        json.dump(cfg, f)
    write_safetensors(os.path.join(path, 'model.safetensors'), t)
    return cfg


def _make_pair(
        root: str,
        *,
        nvfp4: bool = False,
        nested: bool = False,
        conv_kernel_size: int = 2,
        selector_rank: int = 16,
        sliding_window: int | None = 8,
) -> tuple[str, str]:
    model_dir = os.path.join(root, 'muse-tiny')
    draft_dir = os.path.join(model_dir, 'assistant') if nested else (model_dir + '-assistant')
    write_muse_checkpoint(model_dir, nvfp4=nvfp4)
    write_dflash_checkpoint(
        draft_dir,
        dflash_test_config(
            conv_kernel_size=conv_kernel_size,
            selector_rank=selector_rank,
            sliding_window=sliding_window,
        ),
        nvfp4=nvfp4,
    )
    return model_dir, draft_dir


##


def test_dflash_config_and_source():
    c = dflash_config_from_hf(RELEASED_DFLASH2_CONFIG)
    assert (c.hidden_size, c.intermediate_size, c.num_layers) == (6656, 19968, 5)
    assert (c.num_attention_heads, c.num_key_value_heads, c.head_dim) == (32, 8, 128)
    assert (c.block_size, c.drafts, c.mask_token_id) == (16, 15, 201818)
    assert c.target_layer_ids == (1, 13, 25, 37, 49)
    assert (c.conv_kernel_size, c.conv_group_size) == (2, 16)
    assert (c.selector_rank, c.selector_top_k) == (256, 16)
    assert [c.layer_window(i) for i in range(5)] == [2048] * 5

    # Invalid configs refused cleanly
    for mut, why in (
            ({'hidden_act': 'gelu'}, 'activation'),
            ({'attention_bias': True}, 'attention_bias'),
            ({'dflash_config': {'block_size': 1, 'mask_token_id': 0, 'target_layer_ids': [1]}}, 'block_size'),
            ({'dflash_config': {'block_size': 8, 'mask_token_id': 0, 'target_layer_ids': [5, 1]}}, 'ascending'),
            (
                {
                    'dflash_config': {
                        'block_size': 8,
                        'mask_token_id': 0,
                        'target_layer_ids': [1],
                        'conv_kernel_size': 3,
                    },
                },
                'conv_kernel_size',
            ),
    ):
        bad = dict(dflash_test_config(), **mut)
        with pytest.raises(ValueError, match=why):
            dflash_config_from_hf(bad)

    # Sibling (-assistant), nested (/assistant), and explicit draft_path discovery + NVFP4 native fusion
    with tempfile.TemporaryDirectory() as tmp:
        model_dir, draft_dir = _make_pair(tmp, nvfp4=True, nested=False)
        src = open_source(model_dir)
        assert isinstance(src, MuseHFSource) and isinstance(src.config.draft, DFlashConfig)
        assert src.has('mtp.fc.weight') and src.has('mtp.layers.0.self_attn.k_proj.weight')
        assert src.get_microscaled_matrix('mtp.fc.weight') is not None
        assert src.get_microscaled_matrix('mtp.candidate_selector.hidden_projection.weight') is None

        # Explicit draft_path also works
        src_exp = MuseHFSource(model_dir, draft_path=draft_dir)
        assert src_exp.config.draft == src.config.draft

        try:
            from ....backends.torch import TorchMicroscaledWeight
            from ....backends.torch import TorchOps
        except ImportError:
            return

        ops = TorchOps('cpu', triton=False)
        model = load_qwen35(src, ops, dtype='f32', mtp=True, verbose=False)
        assert isinstance(model.mtp, DFlashDrafter)
        d0 = model.mtp.layers[0]
        assert isinstance(d0._wq, TorchMicroscaledWeight)  # noqa: SLF001
        assert isinstance(d0._wkv, TorchMicroscaledWeight)  # noqa: SLF001
        assert isinstance(d0._w_gate_up, TorchMicroscaledWeight)  # noqa: SLF001
        assert model.mtp.selector is not None
        assert not isinstance(model.mtp.selector._hidden_proj, TorchMicroscaledWeight)  # noqa: SLF001

    with tempfile.TemporaryDirectory() as tmp:
        model_dir, _ = _make_pair(tmp, nvfp4=False, nested=True)
        src = open_source(model_dir)
        assert isinstance(src, MuseHFSource) and src.config.draft is not None


def test_dflash_exact_greedy_parity_and_variants():
    """
    Greedy speculative decoding with DFlash-2 (and DFlash-1 without conv/selector) matches plain greedy decoding
    token-for-token across target and drafter sliding-window wraparound on NumpyOps and TorchOps.
    """

    backends: list[Ops] = [NumpyOps()]
    try:
        import torch

        from ....backends.torch import TorchOps

        backends.append(TorchOps('cpu', capture_mode='static', triton=False))
        if torch.cuda.is_available():
            backends.append(TorchOps('cuda', triton=True))
    except ImportError:
        pass

    prompt = [5, 12, 33, 7, 19, 44, 8, 21, 9, 14]  # > sliding_window=8

    for variant, kw in (
            ('dflash2_nvfp4', dict(nvfp4=True, conv_kernel_size=2, selector_rank=16, sliding_window=8)),
            ('dflash1_dense', dict(nvfp4=False, conv_kernel_size=0, selector_rank=0, sliding_window=None)),
    ):
        with tempfile.TemporaryDirectory() as tmp:
            model_dir, _ = _make_pair(tmp, **kw)
            src = open_source(model_dir)

            for ops in backends:
                m_plain = load_qwen35(src, ops, dtype='f32', mtp=False, verbose=False)
                m_spec = load_qwen35(src, ops, dtype='f32', mtp=True, verbose=False)

                plain = generate(m_plain, prompt, max_new_tokens=20, capacity=64)
                spec = generate(m_spec, prompt, max_new_tokens=20, spec=7, capacity=64)
                assert spec.tokens == plain.tokens, (variant, ops.name, spec.tokens, plain.tokens)
                assert spec.drafted > 0 and spec.rounds > 0

                # Smaller draft length k < block_size - 1 also matches
                spec4 = generate(m_spec, prompt, max_new_tokens=16, spec=4, capacity=64)
                assert spec4.tokens == plain.tokens[:16], (variant, ops.name, 'k=4')


def test_dflash_sampled_prefix_cache_lookup_and_di():
    """
    Temperature-sampled lossless rejection sampling (with and without CandidateSelector), multi-turn PrefixCache
    snapshot/restore of drafter KV across sliding-window boundary, LookupDraftSource wrapping DFlashDraftSource, and
    DI `create_engine` serving with `SpecConfig(k=7)`.
    """

    try:
        from ....backends.torch import TorchOps

        ops: Ops = TorchOps('cpu', capture_mode='static', triton=False)
    except ImportError:
        ops = NumpyOps()

    with tempfile.TemporaryDirectory() as tmp:
        model_dir, _ = _make_pair(tmp, nvfp4=True, conv_kernel_size=2, selector_rank=16, sliding_window=8)
        src = open_source(model_dir)
        model = load_qwen35(src, ops, dtype='f32', mtp=True, verbose=False)

        prompt = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]

        # 1. Sampled generation (temperature > 0 with top_p / top_k) via DFlashCandidateSelector
        res_s = generate(
            model,
            prompt,
            max_new_tokens=14,
            spec=7,
            capacity=64,
            sampler=Sampler(temperature=0.8, top_p=0.95, top_k=16, seed=7),
        )
        assert len(res_s.tokens) == 14 and res_s.drafted > 0

        # Also exercise sampled drafting without a candidate selector (full-vocab softmax branch)
        with tempfile.TemporaryDirectory() as tmp1:
            m1_dir, _ = _make_pair(tmp1, nvfp4=False, conv_kernel_size=0, selector_rank=0, sliding_window=None)
            m1 = load_qwen35(open_source(m1_dir), ops, dtype='f32', mtp=True, verbose=False)
            res_s1 = generate(
                m1,
                prompt,
                max_new_tokens=10,
                spec=5,
                capacity=64,
                sampler=Sampler(temperature=0.8, top_p=0.95, top_k=16, seed=9),
            )
            assert len(res_s1.tokens) == 10 and res_s1.drafted > 0

        # 2. PrefixCache snapshot & multi-turn resume (both target and drafter KV cached!)
        pc = PrefixCache(ops, 1 << 30, 0)
        r1 = generate(model, prompt, max_new_tokens=14, spec=7, capacity=64, prefix_cache=pc)
        r2 = generate(model, prompt + list(r1.tokens[:6]), max_new_tokens=8, spec=7, capacity=64, prefix_cache=pc)
        assert r2.reused >= len(prompt)
        assert r2.tokens == r1.tokens[6:14]

        # 3. LookupDraftSource wrapping DFlashDraftSource
        sampler = Sampler()
        sampler.bind(ops)
        from ....decode.processors import CompositeLogitProcessor

        base_src = head_draft_source(
            model,
            sampler=sampler,
            processor=CompositeLogitProcessor(ops, []),
            k=7,
        )
        assert isinstance(base_src, DFlashDraftSource)
        wrapped = LookupDraftSource(ops, vocab_size=model.cfg.vocab_size, wrapped=base_src, ngram=3, k=7)
        rep_prompt = [1, 2, 3, 4, 5, 6, 7, 1, 2, 3]
        r_plain = generate(model, rep_prompt, max_new_tokens=12, capacity=64)
        r_wrap = generate(model, rep_prompt, max_new_tokens=12, capacity=64, draft=wrapped)
        assert r_wrap.tokens == r_plain.tokens

        # 4. DI `create_engine` with SpecConfig(k=7)
        engine = create_engine(
            backend=BackendConfig(backend='numpy'),
            load=LoadConfig(model=model_dir, dtype='f32', mtp=True),
            decode=DecodeConfig(capacity=64),
            spec=SpecConfig(k=7),
            prefix=PrefixConfig(device_mib=16, host_mib=0),
            serve=ServeConfig(),
        )
        assert isinstance(engine.protocol.name, str) and engine.protocol.name == 'muse'
        engine.start()
        req = Request.from_json(
            {'messages': [{'role': 'user', 'content': 'Hi'}], 'max_tokens': 12},
            engine.defaults,
            engine.enable_thinking,
            engine.protocol.reasoning_effort,
        )
        res_e = engine.run_sync(req)
        assert res_e.completion_tokens == len(res_e.ids) > 0


@triton_modes('compiled', timeout_s=300)
def test_dflash_compiled_zero_graph_breaks():
    """
    NVFP4 Muse + NVFP4 DFlash-2 on CUDA with `TorchOps('cuda', compile=True)` for both `bf16` and `fp8` KV under
    `torch._dynamo.error_on_graph_break(True)`: greedy & sampled draft steps, KV write steps, and target verify steps
    all trace with zero graph breaks and zero recompiles across varying prompt lengths and window wraparound.
    """

    import torch
    import torch._dynamo as dynamo

    if not torch.cuda.is_available():
        pytest.skip('CUDA not available')

    from ....backends.torch import TorchOps

    counters = dynamo.utils.counters
    with tempfile.TemporaryDirectory() as tmp:
        model_dir, _ = _make_pair(tmp, nvfp4=True, conv_kernel_size=2, selector_rank=16, sliding_window=8)
        src = open_source(model_dir)
        prompt = np.random.default_rng(31).integers(0, src.config.vocab_size, 12).tolist()

        for kv_dtype in ('bf16', 'fp8'):
            dynamo.reset()
            counters.clear()

            ops = TorchOps('cuda', compile=True, kv_dtype=kv_dtype)
            model = load_qwen35(src, ops, dtype='bf16', mtp=True, verbose=False)

            with dynamo.error_on_graph_break(True):
                # Warm up greedy + sampled at short prompt
                generate(model, prompt[:2], max_new_tokens=16, spec=7, capacity=64)
                generate(
                    model,
                    prompt[:2],
                    max_new_tokens=12,
                    spec=7,
                    capacity=64,
                    sampler=Sampler(temperature=0.8, top_p=0.95, top_k=16, seed=1),
                )

            graphs = counters['stats']['unique_graphs']
            assert graphs >= 4, f'kv={kv_dtype}: expected >= 4 compiled graphs (verify, write, greedy/sampled draft)'

            # Longer prompt crossing both target & drafter sliding windows must not recompile
            r_spec = generate(model, prompt, max_new_tokens=18, spec=7, capacity=64)
            r_samp = generate(
                model,
                prompt,
                max_new_tokens=14,
                spec=7,
                capacity=64,
                sampler=Sampler(temperature=0.8, top_p=0.95, top_k=16, seed=2),
            )
            assert r_spec.drafted > 0 and r_samp.drafted > 0
            again = counters['stats']['unique_graphs']
            assert again == graphs, f'kv={kv_dtype}: {again - graphs} steps recompiled'
            print(f'dflash2 nvfp4 kv={kv_dtype}: {graphs} compiled graphs, 0 graph breaks, 0 recompiles')
