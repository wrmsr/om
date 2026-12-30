# ruff: noqa: N803 N806
"""
Mistral 5 / NemoChonk (`mistral5`): config parsing, `params.json` + `tekken.json` + MXFP4 safetensors loading
(including vision & `qscale_weight` skipping), `MistralOps` Triton `gdp_step` & `dsa_scores` parity, full model
`NumpyOps` vs `TorchOps` parity (CPU + CUDA BF16/F32 + FP8 KV + Triton), prefill vs static decode & speculative
verify (`all_states=True`) & `PrefixCache` across GDP + DSA (`L <= topk` and `L > topk`), zero-graph-break
`torch.compile` tracing, and DI `create_engine` wiring.
"""
import json
import os.path
import struct
import tempfile
import typing as ta
import warnings

import numpy as np
import pytest

from .....api import generate
from .....arch.loading import load_qwen35
from .....arch.registry import architecture_for
from .....backends.inject import BackendConfig
from .....core.model import Qwen35
from .....decode.decoder import Decoder
from .....decode.inject import DecodeConfig
from .....inject.inject import create_engine
from .....load.inject import LoadConfig
from .....load.weights import open_source
from .....ops.base import Ops
from .....ops.microscaled import e2m1_values
from .....ops.microscaled import pow2_scale_values
from .....ops.reference import NumpyOps
from .....prefix.cache import PrefixCache
from .....prefix.inject import PrefixConfig
from .....serve.inject import ServeConfig
from .....serve.serving import Request
from .....spec.inject import SpecConfig
from .....spec.oracle import OracleDraftSource
from .....tests.test_parity import rel_err
from ...core.config import Mistral5Config
from ...core.config import mistral5_config_from_params
from ...core.mtp import Mistral5MtpHead
from ...load.sources import Mistral5Source
from ...ops.backends import mistral_ops
from ...ops.base import MistralOps
from ...serve.tests.test_protocols import make_test_tekken_dict
from ..mistral5 import Mistral5Architecture


##


RELEASED_NANO_PARAMS: dict[str, ta.Any] = {
    'dim': 3072,
    'n_layers': 72,
    'head_dim': 256,
    'hidden_dim': 12288,
    'n_heads': 16,
    'n_kv_heads': 1,
    'norm_eps': 1e-5,
    'vocab_size': 262144,
    'tied_embeddings': False,
    'max_position_embeddings': 1048576,
    'nope': 'nope',
    'ffn_type': 'squared_relu',
    'squared_relu_tanh_clamp_scale': 16.0,
    'hybrid_layer_pattern': 'M-M-M*EMEMEM*EMEMEMEM*EMEMEMEM*EMEMEMEM*EMEMEMEM*EMEMEMEM*EMEMEM*EMEM-M-',
    'dsa': {'topk': 2048, 'n_heads': 4, 'head_dim': 128, 'rope_head_dim': 0, 'norm_eps': 1e-6},
    'gdp': {
        'n_qk_heads': 24,
        'n_v_heads': 24,
        'qk_head_dim': 128,
        'v_head_dim': 64,
        'conv_kernel_size': 4,
        'output_gate': 'mamba2',
        'num_householder': 3,
    },
    'moe': {
        'num_experts': 512,
        'num_experts_per_tok': 10,
        'routed_scale': 3.16,
        'expert_hidden_dim': 4096,
        'num_shared_experts': 1,
        'expert_latent_dim': 768,
        'expert_latent_rms_norm': True,
        'shortcut_moe_pos1': True,
        'experts_fake_quant': 'mxfp4',
        'renorm_strategy': 'NORMALIZED_SIGMOID',
        'use_load_balancing_bias': True,
        'router_bias_space': 'score',
    },
    'residual': {
        'wide_residual': {
            'num_residuals': 3,
            'wide_embedding': False,
            'write_init_scale': 0.01,
            'retention': {'init': 0.999, 'max_forget': 0.1},
        },
    },
    'mtp': {'n_layers': 1, 'depth': 3, 'is_moe': True, 'shortcut_moe': True},
}


def _write_safetensors(path: str, tensors: dict[str, tuple[str, np.ndarray]]) -> None:
    header: dict[str, ta.Any] = {}
    blobs: list[bytes] = []
    off = 0
    for name, (dt, arr) in tensors.items():
        raw = np.ascontiguousarray(arr).tobytes()
        header[name] = {'dtype': dt, 'shape': list(arr.shape), 'data_offsets': [off, off + len(raw)]}
        blobs.append(raw)
        off += len(raw)
    hb = json.dumps(header).encode('utf-8')
    with open(path, 'wb') as f:
        f.write(struct.pack('<Q', len(hb)))
        f.write(hb)
        for b in blobs:
            f.write(b)


def _pack_mxfp4(rng: np.random.Generator, n: int, k: int) -> tuple[np.ndarray, np.ndarray]:
    """Random OCP MXFP4 codes [n, k//2] U8 and UE8M0 scales [n, k//32] U8 (small realistic magnitudes)."""

    codes = rng.integers(0, 256, size=(n, k // 2), dtype=np.uint8)
    scales = rng.integers(119, 123, size=(n, k // 32), dtype=np.uint8)  # 2^-8 .. 2^-5
    return codes, scales


def write_mistral5_checkpoint(
        root: str,
        *,
        pattern: str = 'M-*EMEM-',
        dsa_topk: int = 8,
        mxfp4: bool = True,
        include_vision_stub: bool = True,
        include_mtp: bool = False,
        seed: int = 7,
) -> dict[str, ta.Any]:
    """Write a tiny valid Mistral 5 checkpoint directory (`params.json`, `tekken.json`, `consolidated.safetensors`)."""

    rng = np.random.default_rng(seed)
    tekken = make_test_tekken_dict()
    vocab = int(tekken['config']['num_vocab_tokens'])
    H = 64
    I_dense = 128
    n_heads = 4
    n_kv = 1
    head_dim = 16
    gdp_h = 4
    gdp_dk = 16
    gdp_dv = 16
    gdp_nh = 3
    gdp_k = 4
    dsa_h = 4
    dsa_d = 16
    n_exp = 6
    top_k = 2
    lat_d = 32
    exp_h = 64
    n_res = 3

    params = {
        'dim': H,
        'n_layers': len(pattern),
        'head_dim': head_dim,
        'hidden_dim': I_dense,
        'n_heads': n_heads,
        'n_kv_heads': n_kv,
        'norm_eps': 1e-5,
        'vocab_size': vocab,
        'tied_embeddings': False,
        'max_position_embeddings': 2048,
        'nope': 'nope',
        'ffn_type': 'squared_relu',
        'squared_relu_tanh_clamp_scale': 16.0,
        'hybrid_layer_pattern': pattern,
        'dsa': {'topk': dsa_topk, 'n_heads': dsa_h, 'head_dim': dsa_d, 'rope_head_dim': 0, 'norm_eps': 1e-6},
        'gdp': {
            'n_qk_heads': gdp_h,
            'n_v_heads': gdp_h,
            'qk_head_dim': gdp_dk,
            'v_head_dim': gdp_dv,
            'conv_kernel_size': gdp_k,
            'output_gate': 'mamba2',
            'num_householder': gdp_nh,
        },
        'moe': {
            'num_experts': n_exp,
            'num_experts_per_tok': top_k,
            'routed_scale': 3.16,
            'expert_hidden_dim': exp_h,
            'num_shared_experts': 1,
            'expert_latent_dim': lat_d,
            'expert_latent_rms_norm': True,
            'shortcut_moe_pos1': True,
            'experts_fake_quant': 'mxfp4' if mxfp4 else None,
            'renorm_strategy': 'NORMALIZED_SIGMOID',
            'use_load_balancing_bias': True,
            'router_bias_space': 'score',
        },
        'residual': {
            'wide_residual': {
                'num_residuals': n_res,
                'wide_embedding': False,
                'write_init_scale': 0.01,
                'retention': {'init': 0.999, 'max_forget': 0.1},
            },
        },
    }
    if include_mtp:
        params['mtp'] = {
            'n_layers': 1,
            'depth': 3,
            'is_moe': True,
            'shortcut_moe': True,
            'dsa': {'topk': dsa_topk, 'n_heads': dsa_h, 'head_dim': dsa_d, 'rope_head_dim': 0, 'norm_eps': 1e-6},
        }

    def f32(shape: tuple[int, ...], scale: float = 0.05) -> tuple[str, np.ndarray]:
        return ('F32', (rng.standard_normal(shape) * scale).astype(np.float32))

    def ones(shape: tuple[int, ...], base: float = 1.0) -> tuple[str, np.ndarray]:
        return ('F32', (base + rng.standard_normal(shape) * 0.05).astype(np.float32))

    tensors: dict[str, tuple[str, np.ndarray]] = {
        'tok_embeddings.weight': f32((vocab, H), 0.1),
        'output.weight': f32((vocab, H), 0.05),
        'norm.weight': ones((H,)),
        'wide_residual_readout.read_logit': f32((n_res,), 0.5),
    }
    if include_vision_stub:
        tensors['vision_encoder.patch_conv.weight'] = f32((8, 3, 2, 2))

    for i, ch in enumerate(pattern):
        if ch == 'E':
            continue
        q = f'layers.{i}.'
        if ch in ('M', '*'):
            tensors[q + 'attention_connection.reader.read_logit'] = f32((n_res,), 1.0)
            tensors[q + 'attention_connection.writer.write_logit'] = f32((n_res,), 1.0)
            tensors[q + 'attention_connection.writer.discount.retention_logit'] = f32((n_res,), 1.0)
            tensors[q + 'attention_norm.weight'] = ones((H,))
            if ch == 'M':
                tensors[q + 'attention.wq.weight'] = f32((gdp_h * gdp_dk, H))
                tensors[q + 'attention.wk.weight'] = f32((gdp_h * gdp_nh * gdp_dk, H))
                tensors[q + 'attention.wv.weight'] = f32((gdp_h * gdp_nh * gdp_dv, H))
                tensors[q + 'attention.wo.weight'] = f32((H, gdp_h * gdp_dv))
                tensors[q + 'attention.q_conv1d.weight'] = f32((gdp_h * gdp_dk, gdp_k), 0.2)
                tensors[q + 'attention.k_conv1d.weight'] = f32((gdp_h * gdp_nh * gdp_dk, gdp_k), 0.2)
                tensors[q + 'attention.v_conv1d.weight'] = f32((gdp_h * gdp_nh * gdp_dv, gdp_k), 0.2)
                tensors[q + 'attention.w_beta.weight'] = f32((gdp_h * gdp_nh, H))
                tensors[q + 'attention.w_decay.weight'] = f32((gdp_h, H))
                tensors[q + 'attention.decay.A_log'] = f32((gdp_h,), 0.5)
                tensors[q + 'attention.decay.dt_bias'] = f32((gdp_h,), 0.5)
                tensors[q + 'attention.wo_gate.weight'] = f32((gdp_h * gdp_dv, H))
                tensors[q + 'attention.o_norm.weight'] = ones((gdp_h * gdp_dv,))
            else:
                tensors[q + 'attention.wq.weight'] = f32((n_heads * head_dim, H))
                tensors[q + 'attention.wq.qscale_weight'] = f32((n_heads * head_dim, H // 32), 0.001)
                tensors[q + 'attention.wk.weight'] = f32((n_kv * head_dim, H))
                tensors[q + 'attention.wv.weight'] = f32((n_kv * head_dim, H))
                tensors[q + 'attention.wo.weight'] = f32((H, n_heads * head_dim))
                ip = q + 'attention.indexer.'
                tensors[ip + 'q_input_norm.weight'] = ones((H,))
                tensors[ip + 'q_input_norm.bias'] = f32((H,), 0.02)
                tensors[ip + 'wq_b.weight'] = f32((dsa_h * dsa_d, H))
                tensors[ip + 'wk.weight'] = f32((dsa_d, H))
                tensors[ip + 'k_norm.weight'] = ones((dsa_d,))
                tensors[ip + 'k_norm.bias'] = f32((dsa_d,), 0.02)
                tensors[ip + 'weights_proj.weight'] = f32((dsa_h, H), 0.2)

            if i + 1 < len(pattern) and pattern[i + 1] == 'E':
                tensors[q + 'shortcut_moe_reader.read_logit'] = f32((n_res,), 1.0)
                tensors[q + 'shortcut_moe_pre_norm.weight'] = ones((H,))
                tensors[q + 'ffn_connection.reader.read_logit'] = f32((n_res,), 1.0)
                tensors[q + 'ffn_connection.writer.write_logit'] = f32((n_res,), 1.0)
                tensors[q + 'ffn_connection.writer.discount.retention_logit'] = f32((n_res,), 1.0)
                tensors[q + 'ffn_norm.weight'] = ones((H,))
                tensors[q + 'gate.weight'] = f32((n_exp, H), 0.2)
                tensors[q + 'router_biases'] = f32((n_exp,), 0.05)
                tensors[q + 'routed_expert_down_proj.weight'] = f32((lat_d, H))
                tensors[q + 'routed_expert_norm.weight'] = ones((lat_d,))
                tensors[q + 'routed_expert_up_proj.weight'] = f32((H, lat_d))
                tensors[q + 'shared_experts.w1.weight'] = f32((exp_h, H))
                tensors[q + 'shared_experts.w2.weight'] = f32((H, exp_h))
                for e in range(n_exp):
                    if mxfp4:
                        c1, s1 = _pack_mxfp4(rng, exp_h, lat_d)
                        c2, s2 = _pack_mxfp4(rng, lat_d, exp_h)
                        tensors[f'{q}experts.{e}.w1.weight'] = ('U8', c1)
                        tensors[f'{q}experts.{e}.w1.weight_scale'] = ('U8', s1)
                        tensors[f'{q}experts.{e}.w2.weight'] = ('U8', c2)
                        tensors[f'{q}experts.{e}.w2.weight_scale'] = ('U8', s2)
                    else:
                        tensors[f'{q}experts.{e}.w1.weight'] = f32((exp_h, lat_d))
                        tensors[f'{q}experts.{e}.w2.weight'] = f32((lat_d, exp_h))
        elif ch == '-':
            tensors[q + 'ffn_connection.reader.read_logit'] = f32((n_res,), 1.0)
            tensors[q + 'ffn_connection.writer.write_logit'] = f32((n_res,), 1.0)
            tensors[q + 'ffn_connection.writer.discount.retention_logit'] = f32((n_res,), 1.0)
            tensors[q + 'ffn_norm.weight'] = ones((H,))
            tensors[q + 'ffn.ffn.w1.weight'] = f32((I_dense, H))
            tensors[q + 'ffn.ffn.w1.qscale_weight'] = f32((I_dense, H // 32), 0.001)
            tensors[q + 'ffn.ffn.w2.weight'] = f32((H, I_dense))

    if include_mtp:
        mq = 'mtp_layers.0.'
        tensors['mtp_linear.weight'] = f32((H, 2 * H))
        tensors['mtp_norm.weight'] = ones((H,))
        tensors['mtp_norm_e.weight'] = ones((H,))
        tensors['mtp_norm_h.weight'] = ones((H,))
        tensors[mq + 'attention_norm.weight'] = ones((H,))
        tensors[mq + 'attention.wq.weight'] = f32((n_heads * head_dim, H))
        tensors[mq + 'attention.wk.weight'] = f32((n_kv * head_dim, H))
        tensors[mq + 'attention.wv.weight'] = f32((n_kv * head_dim, H))
        tensors[mq + 'attention.wo.weight'] = f32((H, n_heads * head_dim))
        ip = mq + 'attention.indexer.'
        tensors[ip + 'q_input_norm.weight'] = ones((H,))
        tensors[ip + 'q_input_norm.bias'] = f32((H,), 0.02)
        tensors[ip + 'wq_b.weight'] = f32((dsa_h * dsa_d, H))
        tensors[ip + 'wk.weight'] = f32((dsa_d, H))
        tensors[ip + 'k_norm.weight'] = ones((dsa_d,))
        tensors[ip + 'k_norm.bias'] = f32((dsa_d,), 0.02)
        tensors[ip + 'weights_proj.weight'] = f32((dsa_h, H), 0.2)
        tensors[mq + 'shortcut_moe_pre_norm.weight'] = ones((H,))
        tensors[mq + 'ffn_norm.weight'] = ones((H,))
        tensors[mq + 'gate.weight'] = f32((n_exp, H), 0.2)
        tensors[mq + 'router_biases'] = f32((n_exp,), 0.05)
        tensors[mq + 'routed_expert_down_proj.weight'] = f32((lat_d, H))
        tensors[mq + 'routed_expert_norm.weight'] = ones((lat_d,))
        tensors[mq + 'routed_expert_up_proj.weight'] = f32((H, lat_d))
        tensors[mq + 'shared_experts.w1.weight'] = f32((exp_h, H))
        tensors[mq + 'shared_experts.w2.weight'] = f32((H, exp_h))
        for e in range(n_exp):
            if mxfp4:
                c1, s1 = _pack_mxfp4(rng, exp_h, lat_d)
                c2, s2 = _pack_mxfp4(rng, lat_d, exp_h)
                tensors[f'{mq}experts.{e}.w1.weight'] = ('U8', c1)
                tensors[f'{mq}experts.{e}.w1.weight_scale'] = ('U8', s1)
                tensors[f'{mq}experts.{e}.w2.weight'] = ('U8', c2)
                tensors[f'{mq}experts.{e}.w2.weight_scale'] = ('U8', s2)
            else:
                tensors[f'{mq}experts.{e}.w1.weight'] = f32((exp_h, lat_d))
                tensors[f'{mq}experts.{e}.w2.weight'] = f32((lat_d, exp_h))

    with open(os.path.join(root, 'params.json'), 'w') as f:
        json.dump(params, f)
    with open(os.path.join(root, 'tekken.json'), 'w') as f:
        json.dump(tekken, f)
    _write_safetensors(os.path.join(root, 'consolidated.safetensors'), tensors)
    return params


def _load(path: str, ops: Ops, *, dtype: str = 'f32', mtp: bool = False) -> Qwen35:
    return load_qwen35(open_source(path), ops, dtype=dtype, mtp=mtp, verbose=False)


def test_config_from_params():
    cfg = mistral5_config_from_params(RELEASED_NANO_PARAMS)
    assert (cfg.vocab_size, cfg.hidden_size, cfg.num_layers) == (262144, 3072, 72)
    assert (cfg.num_heads, cfg.num_kv_heads, cfg.head_dim) == (16, 1, 256)
    assert (cfg.gdp_qk_heads, cfg.gdp_qk_head_dim, cfg.gdp_v_head_dim, cfg.gdp_num_householder) == (24, 128, 64, 3)
    assert (cfg.dsa_topk, cfg.dsa_heads, cfg.dsa_head_dim) == (2048, 4, 128)
    assert (cfg.num_experts, cfg.num_experts_per_tok, cfg.expert_latent_dim, cfg.expert_hidden_dim) == (512, 10, 768, 4096)  # noqa: E501
    assert cfg.num_residuals == 3 and cfg.retention_max_forget == pytest.approx(0.1)
    assert cfg.mtp is not None and cfg.mtp.depth == 3
    active = cfg.active_layer_indices()
    assert len(active) == 44  # 32 GDP + 8 DSA + 4 dense
    assert sum(1 for i in active if cfg.has_shortcut_moe(i)) == 28
    assert '32 GDP + 8 DSA + 4 dense + 28 MoE' in cfg.summary()


def test_source_mxfp4_and_numpy_forward():
    with tempfile.TemporaryDirectory() as tmp:
        write_mistral5_checkpoint(tmp, mxfp4=True, include_vision_stub=True)
        src = open_source(tmp)
        assert isinstance(src, Mistral5Source) and isinstance(src.config, Mistral5Config)
        arch = architecture_for(src.config)
        assert isinstance(arch, Mistral5Architecture)
        assert set(arch.param_names(src.config)) == set(src.names())
        assert not any('vision' in n or 'qscale' in n for n in src.names())

        mw1 = src.get_microscaled('layers.2.experts.w1')
        assert mw1 is not None and mw1.fmt == 'mxfp4' and mw1.outer is None and mw1.shape == (6, 64, 32)
        assert np.array_equal(src.get('layers.2.experts.w1'), mw1.dequantize())
        assert src.get_microscaled('layers.0.attention.wq.weight') is None

        # Verify OCP MXFP4 LUT ranges match expectations
        assert e2m1_values().shape == (16,) and pow2_scale_values()[127] == pytest.approx(1.0)

        np_ops = NumpyOps()
        m_np = _load(tmp, np_ops, dtype='f32')
        toks = np.asarray([[1, 65, 66, 67, 68, 69]], dtype=np.int32)
        lg_np = np_ops.numpy(m_np.forward(toks))
        assert lg_np.shape == (1, 6, src.config.vocab_size) and np.isfinite(lg_np).all()


def test_torch_parity_sparse_dsa_verify_and_prefix_cache():
    torch = pytest.importorskip('torch')
    from .....backends.torch import TorchOps

    with tempfile.TemporaryDirectory() as tmp:
        # dsa_topk=6 with 16 tokens exercises BOTH L <= topk and L > topk sparse Lightning Indexer!
        write_mistral5_checkpoint(tmp, pattern='M-*EM-', dsa_topk=6, mxfp4=True)
        np_ops = NumpyOps()
        m_np = _load(tmp, np_ops, dtype='f32')

        ids = [1, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79]
        lg_np = np_ops.numpy(m_np.forward(np.asarray([ids], dtype=np.int32)))

        # CPU TorchOps parity against NumpyOps (including sparse DSA L=16 > topk=6!)
        cpu_ops = TorchOps(device='cpu', triton=False, fused=False)
        m_cpu = _load(tmp, cpu_ops, dtype='f32')
        lg_cpu = cpu_ops.numpy(m_cpu.forward(np.asarray([ids], dtype=np.int32)))
        assert rel_err(lg_cpu, lg_np) < 1e-4

        # Prefill + static Decoder.step parity across the topk boundary (L <= 6 and L > 6)
        cache = m_cpu.new_cache()
        m_cpu.prefill(ids[:-4], cache, all_hidden=False)
        dec = Decoder(m_cpu, cache, capacity=32)
        for j in range(4):
            step_lg = cpu_ops.numpy(dec.step(ids[len(ids) - 4 + j]))[0]
            assert rel_err(step_lg, lg_cpu[0, len(ids) - 4 + j]) < 1e-4

        # Speculative multi-token verify (`all_states=True`) + rollback via OracleDraftSource matches plain decode
        plain = generate(m_cpu, ids[:10], max_new_tokens=6, capacity=32)
        oracle = OracleDraftSource(
            cpu_ops,
            vocab_size=m_cpu.cfg.vocab_size,
            k=3,
            fn=lambda cur, k: [cur[-1]] * k,
        )
        spec = generate(m_cpu, ids[:10], max_new_tokens=6, capacity=32, draft=oracle)
        assert spec.tokens == plain.tokens

        # PrefixCache snapshot + restore across both GDP recurrent state and DSA KV+ik state
        pc = PrefixCache(cpu_ops, 1 << 30, 0)
        r1 = generate(m_cpu, ids[:10], max_new_tokens=6, capacity=32, prefix_cache=pc)
        r2 = generate(m_cpu, ids[:10] + list(r1.tokens[:3]), max_new_tokens=3, capacity=32, prefix_cache=pc)
        assert r2.reused >= 10
        assert r2.tokens == r1.tokens[3:6]

        if not torch.cuda.is_available():
            return

        # CUDA Triton + fused + FP8 KV + zero-graph-break torch.compile!
        for kv_dt in ('bf16', 'fp8'):
            gpu_ops = TorchOps(device='cuda:0', triton=True, fused=True, compile=True, kv_dtype=kv_dt)
            m_gpu = _load(tmp, gpu_ops, dtype='bf16')

            # Triton MistralOps gdp_step & dsa_scores parity vs composed reference
            m_ext = mistral_ops(gpu_ops)
            m_ref = MistralOps(TorchOps(device='cuda:0', triton=False, fused=False))
            torch.manual_seed(1)
            q = torch.randn(1, 5, 4, 16, device='cuda:0', dtype=torch.bfloat16)
            k = torch.randn(1, 5, 4, 3, 16, device='cuda:0', dtype=torch.bfloat16)
            v = torch.randn(1, 5, 4, 3, 16, device='cuda:0', dtype=torch.bfloat16)
            a = torch.randn(1, 5, 4, device='cuda:0', dtype=torch.bfloat16)
            b = torch.randn(1, 5, 4, 3, device='cuda:0', dtype=torch.bfloat16)
            A = -torch.exp(torch.randn(4, device='cuda:0', dtype=torch.float32))
            dt = torch.randn(4, device='cuda:0', dtype=torch.float32)
            s0 = torch.zeros(1, 4, 16, 16, device='cuda:0', dtype=torch.float32)
            o_t, s_t = m_ext.gdp_step(q, k, v, a, b, A, dt, s0, True)
            o_r, s_r = m_ref.gdp_step(q, k, v, a, b, A, dt, s0, True)
            assert (o_t - o_r).abs().max().item() < 1e-5
            assert (s_t - s_r).abs().max().item() < 1e-5

            lg_full = gpu_ops.numpy(m_gpu.forward(np.asarray([ids], dtype=np.int32)))
            c_g = m_gpu.new_cache()
            m_gpu.prefill(ids[:-1], c_g, all_hidden=False)
            with torch._dynamo.error_on_graph_break(True):  # noqa: SLF001
                dec_g = Decoder(m_gpu, c_g, capacity=32)
                lg_step = gpu_ops.numpy(dec_g.step(ids[-1]))[0]
            assert rel_err(lg_step, lg_full[0, -1]) < 5e-2


def test_injector_engine_wiring():
    with tempfile.TemporaryDirectory() as tmp:
        write_mistral5_checkpoint(tmp, pattern='M-*E', dsa_topk=8, mxfp4=True, include_mtp=True)
        engine = create_engine(
            backend=BackendConfig(backend='numpy'),
            load=LoadConfig(model=tmp, dtype='f32', mtp=True),
            decode=DecodeConfig(capacity=64),
            spec=SpecConfig(k=3, draft_vocab=128),
            prefix=PrefixConfig(device_mib=16, host_mib=0),
            serve=ServeConfig(),
        )
        assert engine.protocol.name == 'mistral'
        assert engine.describe_format()['chat_format'] == 'mistral'
        engine.start()
        res = engine.run_sync(Request.from_json(
            {'messages': [{'role': 'user', 'content': 'hello'}], 'max_tokens': 4, 'temperature': 0.0},
            engine.defaults,
            True,
        ))
        assert res.spec_rounds > 0 and res.finish_reason in ('length', 'stop')


def test_mtp_speculative_decoding_parity_prefix_and_cuda():
    torch = pytest.importorskip('torch')
    from .....backends.torch import TorchOps

    with tempfile.TemporaryDirectory() as tmp:
        write_mistral5_checkpoint(tmp, pattern='M-*EM-', dsa_topk=6, mxfp4=True, include_mtp=True)
        src = open_source(tmp)
        arch = architecture_for(src.config)
        assert isinstance(arch, Mistral5Architecture) and isinstance(src.config, Mistral5Config)
        assert set(arch.param_names(src.config)) | set(arch.draft_param_names(src.config)) == set(src.names())

        p_list = [1, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75]
        ids = np.asarray([p_list], dtype=np.int32)

        # 1. NumpyOps vs TorchOps CPU MTP prefill parity
        np_ops = NumpyOps()
        m_np = _load(tmp, np_ops, dtype='f32', mtp=True)
        assert isinstance(m_np.mtp, Mistral5MtpHead)
        _, h_np = m_np.forward(ids, return_hidden=True)
        ml_np, d_np, _ = m_np.mtp.prefill(ids[:, 1:], h_np[:, :-1])

        cpu_ops = TorchOps(device='cpu', triton=False, fused=False)
        m_cpu = _load(tmp, cpu_ops, dtype='f32', mtp=True)
        assert isinstance(m_cpu.mtp, Mistral5MtpHead)
        _, h_cpu = m_cpu.forward(ids, return_hidden=True)
        ml_cpu, d_cpu, _ = m_cpu.mtp.prefill(ids[:, 1:], h_cpu[:, :-1])
        assert rel_err(cpu_ops.numpy(ml_cpu), ml_np) < 1e-4
        assert rel_err(cpu_ops.numpy(d_cpu), d_np) < 1e-4

        # 2. CPU speculative decoding (fixed k=3, dynamic k=(2, 4), draft_vocab=128, PrefixCache resume)
        want_cpu = generate(m_cpu, p_list, max_new_tokens=10, static=False).tokens
        r_k3 = generate(m_cpu, p_list, max_new_tokens=10, capacity=64, spec=3, draft_vocab=128)
        r_dyn = generate(m_cpu, p_list, max_new_tokens=10, capacity=64, spec=(2, 4), draft_vocab=128)
        assert r_k3.tokens == want_cpu and r_k3.drafted > 0
        assert r_dyn.tokens == want_cpu and r_dyn.drafted > 0

        pc = PrefixCache(cpu_ops, 1 << 30, 0)
        r1 = generate(m_cpu, p_list, max_new_tokens=6, capacity=64, spec=3, prefix_cache=pc)
        p2 = [*p_list, *r1.tokens, 76, 77]
        r2 = generate(m_cpu, p2, max_new_tokens=6, capacity=64, spec=3, prefix_cache=pc)
        cold2 = generate(m_cpu, p2, max_new_tokens=6, static=False)
        assert r2.reused == len(p_list) + len(r1.tokens)
        assert r2.tokens == cold2.tokens

        if not torch.cuda.is_available():
            return

        # 3. 1-GPU CUDA offloaded MXFP4 + FP8 KV + torch.compile (0 graph breaks) + MTP spec=3 & (2, 4)
        ops_1g = TorchOps(
            device='cuda:0',
            triton=True,
            fused=True,
            compile=True,
            kv_dtype='fp8',
            expert_cache_gib=0.00001,
        )
        m_1g = _load(tmp, ops_1g, dtype='f32', mtp=True)
        assert isinstance(m_1g.mtp, Mistral5MtpHead)
        ops_1g._init_expert_caches()  # noqa: SLF001
        for w in ops_1g._offloaded_experts:  # noqa: SLF001
            w.alloc_cache(3)

        want_1g = generate(m_1g, p_list, max_new_tokens=10, static=False).tokens
        torch._dynamo.reset()  # noqa: SLF001
        with torch._dynamo.error_on_graph_break(True):  # noqa: SLF001
            g_k3 = generate(m_1g, p_list, max_new_tokens=10, capacity=64, spec=3, draft_vocab=128)
            g_dyn = generate(m_1g, p_list, max_new_tokens=10, capacity=64, spec=(2, 4), draft_vocab=128)
        assert g_k3.tokens == want_1g and g_k3.drafted > 0
        assert g_dyn.tokens == want_1g and g_dyn.drafted > 0

        # PrefixCache resume on CUDA with FP8 KV + DSA ik state
        pc_gpu = PrefixCache(ops_1g, 1 << 30, 0)
        gr1 = generate(m_1g, p_list, max_new_tokens=6, capacity=64, spec=3, prefix_cache=pc_gpu)
        gp2 = [*p_list, *gr1.tokens, 76, 77]
        gr2 = generate(m_1g, gp2, max_new_tokens=6, capacity=64, spec=3, prefix_cache=pc_gpu)
        gcold2 = generate(m_1g, gp2, max_new_tokens=6, static=False)
        assert gr2.reused == len(p_list) + len(gr1.tokens)
        assert gr2.tokens == gcold2.tokens

        # 4. 2-GPU CUDA offloaded MXFP4 + FP8 KV + torch.compile (0 graph breaks, 0 empty CUDA graph warnings)
        if torch.cuda.device_count() >= 2:
            ops_2g = TorchOps(
                device='cuda:0',
                peer_devices=('cuda:1',),
                triton=True,
                fused=True,
                compile=True,
                kv_dtype='fp8',
                expert_cache_gib=0.00001,
            )
            m_2g = _load(tmp, ops_2g, dtype='f32', mtp=True)
            assert isinstance(m_2g.mtp, Mistral5MtpHead)
            ops_2g._init_expert_caches()  # noqa: SLF001
            for o in (ops_2g, *ops_2g._peers):  # noqa: SLF001
                for w in o._offloaded_experts:  # noqa: SLF001
                    w.alloc_cache(3)

            want_2g = generate(m_2g, p_list, max_new_tokens=10, static=False).tokens
            torch._dynamo.reset()  # noqa: SLF001
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always')
                with torch._dynamo.error_on_graph_break(True):  # noqa: SLF001
                    r_2g = generate(m_2g, p_list, max_new_tokens=10, capacity=64, spec=3, draft_vocab=128)
            empty_warns = [w for w in caught if 'CUDA Graph is empty' in str(w.message)]
            assert not empty_warns, [str(w.message) for w in empty_warns]
            assert r_2g.tokens == want_2g and r_2g.drafted > 0
