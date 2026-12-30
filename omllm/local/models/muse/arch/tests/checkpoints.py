# ruff: noqa: N803 N806
"""
Synthetic Muse Glimmer 1.5 checkpoints for tests: random weights in the layout of the released checkpoint -- nested
`muse_glimmer` (`model.language_model.*`) or flat `muse_glimmer_text` (`model.*`), in dense F32 or ModelOpt 2-D
NVFP4 (`weight` U8 + `weight_scale` F8_E4M3 + `weight_scale_2` F32, sharing `weight_scale_2` across fused projections
as in the released checkpoint) -- written with numpy alone.
"""
import json
import os.path
import struct
import typing as ta

import numpy as np

from .....tokenizer import PRE_REGEX
from .....tokenizer import bytes_to_unicode


##


TEST_SPECIAL_TOKENS = (
    '<|begin_of_text|>',
    '<|end_of_text|>',
    '<|start|>',
    '<|message|>',
    '<|eom|>',
    '<|eot|>',
)


def muse_test_config(*, flat: bool = False, **overrides: ta.Any) -> dict[str, ta.Any]:
    """
    A small Muse Glimmer text config: 8 layers in the released 3:1 schedule (layers 0,1,2,4,5,6 local sliding window
    of 8 with RoPE; layers 3,7 global NoPE), 4 query / 2 KV heads of dim 32, hidden 64, MLP 128, vocab 320.
    """

    tc: dict[str, ta.Any] = dict(
        model_type='muse_glimmer_text',
        vocab_size=320,
        hidden_size=64,
        intermediate_size=128,
        num_hidden_layers=8,
        num_attention_heads=4,
        num_key_value_heads=2,
        head_dim=32,
        sliding_window=8,
        layer_types=['sliding_attention', 'sliding_attention', 'sliding_attention', 'full_attention'] * 2,
        layer_rope_theta=[500000.0, 500000.0, 500000.0, 0.0] * 2,
        rope_parameters={'rope_type': 'default', 'rope_theta': 500000.0},
        max_position_embeddings=2048,
        rms_norm_eps=1e-5,
        post_norm_eps=1e-8,
        qk_scale_factor=3.87,
        output_multiplier=0.19611613513818404,
        final_logit_softcapping=20.0,
        hidden_activation='silu',
        attention_bias=False,
        tie_word_embeddings=False,
        bos_token_id=260,
        eos_token_id=261,
        pad_token_id=266,
    )
    tc.update(overrides)
    if flat:
        return tc
    return {
        'model_type': 'muse_glimmer',
        'architectures': ['MuseGlimmerForConditionalGeneration'],
        'text_config': tc,
    }


RELEASED_CONFIG: ta.Mapping[str, ta.Any] = {
    'model_type': 'muse_glimmer',
    'architectures': ['MuseGlimmerForConditionalGeneration'],
    'text_config': {
        'model_type': 'muse_glimmer_text',
        'vocab_size': 202048,
        'hidden_size': 6656,
        'intermediate_size': 19968,
        'num_hidden_layers': 52,
        'num_attention_heads': 32,
        'num_key_value_heads': 2,
        'head_dim': 128,
        'sliding_window': 2048,
        'layer_types': ['sliding_attention', 'sliding_attention', 'sliding_attention', 'full_attention'] * 13,
        'layer_rope_theta': [500000.0, 500000.0, 500000.0, 0] * 13,
        'rope_parameters': {'rope_type': 'default', 'rope_theta': 500000.0},
        'max_position_embeddings': 1048576,
        'rms_norm_eps': 1e-5,
        'post_norm_eps': 1e-8,
        'qk_scale_factor': 3.87,
        'output_multiplier': 0.19611613513818404,
        'final_logit_softcapping': 20.0,
        'hidden_activation': 'silu',
        'attention_bias': False,
        'tie_word_embeddings': False,
        'bos_token_id': 200000,
        'eos_token_id': 200001,
        'pad_token_id': 200018,
    },
}


def muse_tokenizer_json(vocab_size: int = 320) -> dict[str, ta.Any]:
    """Toy tokenizer.json matching Muse Glimmer's split pattern, `ignore_merges`, and framing specials."""

    b2u = bytes_to_unicode()
    vocab = {b2u[i]: i for i in range(256)}
    merges = [('t', 'h'), ('th', 'e'), ('i', 'n'), (b2u[ord(' ')], 'the')]
    for a, b in merges:
        vocab[a + b] = len(vocab)

    specials = [*TEST_SPECIAL_TOKENS]
    specials += [f'<|unused_{i}|>' for i in range(len(vocab) + len(specials), vocab_size)]

    return {
        'model': {
            'type': 'BPE',
            'vocab': vocab,
            'merges': [f'{a} {b}' for a, b in merges],
            'ignore_merges': True,
        },
        'added_tokens': [
            {'id': len(vocab) + i, 'content': t, 'special': True}
            for i, t in enumerate(specials)
        ],
        'pre_tokenizer': {
            'type': 'Sequence',
            'pretokenizers': [
                {'type': 'Split', 'pattern': {'Regex': PRE_REGEX['inkling2']}, 'behavior': 'Isolated', 'invert': False},
                {'type': 'ByteLevel', 'add_prefix_space': False, 'trim_offsets': True, 'use_regex': False},
            ],
        },
    }


def write_safetensors(path: str, tensors: ta.Mapping[str, tuple[str, np.ndarray]]) -> None:
    """name -> (safetensors dtype, array): 'F32' float32, 'BF16' uint16 bit patterns, 'U8' / 'F8_E4M3' uint8 bytes."""

    header: dict[str, ta.Any] = {}
    blobs = []
    off = 0
    for name, (dtype, arr) in tensors.items():
        arr = np.ascontiguousarray(arr)
        header[name] = {'dtype': dtype, 'shape': list(arr.shape), 'data_offsets': [off, off + arr.nbytes]}
        blobs.append(arr.tobytes())
        off += arr.nbytes

    hb = json.dumps(header).encode()
    with open(path, 'wb') as f:
        f.write(struct.pack('<Q', len(hb)))
        f.write(hb)
        for b in blobs:
            f.write(b)


def _nvfp4_2d(
        rng: np.random.Generator,
        N: int,
        K: int,
        *,
        outer: float | None = None,
        scalar_outer: bool = False,
) -> dict[str, tuple[str, np.ndarray]]:
    """ModelOpt 2-D NVFP4 weight [N, K]: U8 codes [N, K/2], F8_E4M3 scales [N, K/16], F32 weight_scale_2."""

    exp = rng.integers(5, 9, (N, K // 16), dtype=np.uint8)
    man = rng.integers(0, 8, (N, K // 16), dtype=np.uint8)
    s2_val = float(outer if outer is not None else rng.uniform(0.008, 0.025))
    s2 = np.asarray(s2_val, dtype=np.float32) if scalar_outer else np.asarray([s2_val], dtype=np.float32)
    return {
        '': ('U8', rng.integers(0, 256, (N, K // 2), dtype=np.uint8)),
        '_scale': ('F8_E4M3', (exp << 3) | man),
        '_scale_2': ('F32', s2),
    }


def write_muse_checkpoint(
        path: str,
        cfg: ta.Mapping[str, ta.Any] | None = None,
        *,
        seed: int = 0,
        nvfp4: bool = False,
        flat: bool = False,
        include_vision_stub: bool = False,
) -> dict[str, ta.Any]:
    """
    Write a Muse Glimmer checkpoint directory at `path`: config.json, generation_config.json, tokenizer.json, and
    model.safetensors. When `nvfp4=True`, every 2-D linear/embedding weight is ModelOpt NVFP4 with shared
    `weight_scale_2` across q/k/v/gate and across gate/up (as in the released checkpoint).
    """

    cfg = dict(cfg if cfg is not None else muse_test_config(flat=flat))
    tc = cfg.get('text_config', cfg)
    rng = np.random.default_rng(seed)

    V = int(tc['vocab_size'])
    H = int(tc['hidden_size'])
    I = int(tc['intermediate_size'])  # noqa: E741
    L = int(tc['num_hidden_layers'])
    Hq = int(tc['num_attention_heads'])
    Hkv = int(tc['num_key_value_heads'])
    D = int(tc['head_dim'])

    P = 'model.' if flat else 'model.language_model.'
    t: dict[str, tuple[str, np.ndarray]] = {}

    def put_dense(name: str, shape: tuple[int, ...], *, scale: float = 0.08) -> None:
        t[name] = ('F32', (rng.standard_normal(shape) * scale).astype(np.float32))

    def put_linear(
            name: str,
            N: int,
            K: int,
            *,
            scale: float = 0.08,
            outer: float | None = None,
            scalar_outer: bool = False,
    ) -> None:
        if nvfp4:
            for suf, pair in _nvfp4_2d(rng, N, K, outer=outer, scalar_outer=scalar_outer).items():
                t[name + suf] = pair
        else:
            put_dense(name, (N, K), scale=scale)

    def put_zero_norm(name: str) -> None:
        # Zero-centered in HF checkpoints (effective weight = 1 + w)
        t[name] = ('F32', (rng.standard_normal((H,)) * 0.1).astype(np.float32))

    put_linear(P + 'embed_tokens.weight', V, H, scale=0.5)
    t[P + 'norm.weight'] = ('F32', (1.0 + rng.standard_normal((H,)) * 0.1).astype(np.float32))
    put_linear('lm_head.weight', V, H, scale=0.08)

    for i in range(L):
        lp = f'{P}layers.{i}.'
        put_zero_norm(lp + 'input_layernorm.weight')
        put_zero_norm(lp + 'post_attention_layernorm.weight')
        put_zero_norm(lp + 'pre_feedforward_layernorm.weight')
        put_zero_norm(lp + 'post_feedforward_layernorm.weight')

        qkvg_outer = float(rng.uniform(0.01, 0.02))
        put_linear(lp + 'self_attn.q_proj.weight', Hq * D, H, outer=qkvg_outer)
        put_linear(lp + 'self_attn.k_proj.weight', Hkv * D, H, outer=qkvg_outer)
        put_linear(lp + 'self_attn.v_proj.weight', Hkv * D, H, outer=qkvg_outer)
        put_linear(lp + 'self_attn.gate_proj.weight', Hq * D, H, outer=qkvg_outer)
        put_linear(lp + 'self_attn.o_proj.weight', H, Hq * D)

        gu_outer = float(rng.uniform(0.01, 0.02))
        put_linear(lp + 'mlp.gate_proj.weight', I, H, outer=gu_outer, scalar_outer=True)
        put_linear(lp + 'mlp.up_proj.weight', I, H, outer=gu_outer, scalar_outer=True)
        put_linear(lp + 'mlp.down_proj.weight', H, I, scalar_outer=True)

    if include_vision_stub:
        t['model.vision_tower.patch_embedder.weight'] = ('F32', np.zeros((4, 4), dtype=np.float32))
        t['model.vision_adapter.fc1.weight'] = ('F32', np.zeros((4, 4), dtype=np.float32))

    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, 'config.json'), 'w') as f:
        json.dump(cfg, f)
    with open(os.path.join(path, 'generation_config.json'), 'w') as f:
        json.dump({'bos_token_id': int(tc['bos_token_id']), 'eos_token_id': [int(tc['eos_token_id']), 265]}, f)
    with open(os.path.join(path, 'tokenizer.json'), 'w') as f:
        json.dump(muse_tokenizer_json(V), f)
    write_safetensors(os.path.join(path, 'model.safetensors'), t)
    return cfg
