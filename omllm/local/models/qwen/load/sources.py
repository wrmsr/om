# ruff: noqa: N803 N806 N812
"""
Weight loading for Qwen3.5-family text models (model_type `qwen3_5`, GGUF arch `qwen35`).

Two on-disk formats are supported, both produced by Ollama:

  1. GGUF                 -- manifest layer `application/vnd.ollama.image.model` (or any *.gguf path you pass directly)
  2. Ollama tensor blobs  -- manifest layers `application/vnd.ollama.image.tensor` (one packed-safetensors blob per
                             tensor, HF names, optionally MLX affine-quantized) plus `application/vnd.ollama.image.json`
                             blobs holding config.json / tokenizer.json.

Whatever the source, `TensorSource.get(name)` returns a float32 numpy array under a single canonical naming/layout
scheme so that `model.py` never has to know where the weights came from. The canonical scheme is HuggingFace's
text-model layout with *effective* values:

    embed_tokens.weight                                  [vocab, hidden]
    norm.weight                                          [hidden]     (already includes the +1)
    lm_head.weight                                       [vocab, hidden]   (absent => tied)
    layers.{i}.input_layernorm.weight                    (already includes the +1)
    layers.{i}.post_attention_layernorm.weight           (already includes the +1)
    layers.{i}.self_attn.q_proj.weight                   [n_head*2*head_dim, hidden]  per head: [q | gate]
    layers.{i}.self_attn.k_proj.weight                   [n_kv*head_dim, hidden]
    layers.{i}.self_attn.v_proj.weight                   [n_kv*head_dim, hidden]
    layers.{i}.self_attn.o_proj.weight                   [hidden, n_head*head_dim]
    layers.{i}.self_attn.q_norm.weight / k_norm.weight   [head_dim]  (already includes the +1)
    layers.{i}.linear_attn.in_proj_qkv.weight            [2*key_dim + value_dim, hidden]   [q | k | v]
    layers.{i}.linear_attn.in_proj_z.weight              [value_dim, hidden]
    layers.{i}.linear_attn.in_proj_b.weight              [n_v_heads, hidden]
    layers.{i}.linear_attn.in_proj_a.weight              [n_v_heads, hidden]
    layers.{i}.linear_attn.conv1d.weight                 [conv_dim, kernel]
    layers.{i}.linear_attn.A                             [n_v_heads]   == -exp(A_log)
    layers.{i}.linear_attn.dt_bias                       [n_v_heads]
    layers.{i}.linear_attn.norm.weight                   [head_v_dim]  (NO +1; gated norm)
    layers.{i}.linear_attn.out_proj.weight               [hidden, value_dim]
    layers.{i}.mlp.gate_proj.weight / up_proj.weight     [inter, hidden]
    layers.{i}.mlp.down_proj.weight                      [hidden, inter]

V-head order for the linear-attention tensors is HF *grouped* order ([G0v0..G0v{r-1}, G1v0..] where G = key head), so
q/k broadcast to V heads with repeat_interleave. The GGUF converter stores them *tiled*; the GGUF source undoes that.
"""
import concurrent.futures
import glob
import json
import os
import typing as ta

from omcore import check
from omcore import dataclasses as dc
from omcore import lang
from omcore.logs import all as logs

from ....load.gguffiles import GgufFile
from ....load.weights import MT_JSON
from ....load.weights import MT_TENSOR
from ....load.weights import NativeQuant
from ....load.weights import OllamaModel
from ....load.weights import SafetensorsFile
from ....load.weights import TensorSource
from ....ops.hosttable import HostEmbeddingTable
from ....ops.hosttable import ShardedDenseTable
from ....ops.hosttable import ShardedFp8Table
from ....ops.microscaled import BlockFp8Weight
from ....ops.microscaled import MicroscaledWeight
from ....ops.microscaled import e4m3_values
from ..core.config import Qwen4ExpConfig
from ..core.config import Qwen35Config


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


##


log = logs.get_module_logger(globals())


##


def mlx_affine_dequant(
    w_packed: np.ndarray,
    scales: np.ndarray,
    biases: np.ndarray | None,
    bits: int,
    group_size: int,
) -> np.ndarray:
    """
    MLX `mx.quantize` affine layout: uint32 words, `32//bits` values each, first value in the low bits, groups of
    `group_size` along the last axis with one scale (+bias) each.
    """

    check.state(w_packed.dtype == np.uint32)
    per_word = 32 // bits
    mask = (1 << bits) - 1
    shifts = (np.arange(per_word, dtype=np.uint32) * bits)[None, :]
    flat = w_packed.reshape(-1, 1)
    vals = (
        ((flat >> shifts) & mask)
        .astype(np.float32)
        .reshape(*w_packed.shape[:-1], w_packed.shape[-1] * per_word)
    )
    cols = vals.shape[-1]
    check.state(cols % group_size == 0, f'{(cols, group_size)=}')
    vals = vals.reshape(*vals.shape[:-1], cols // group_size, group_size)
    s = scales.astype(np.float32)[..., None]
    out = vals * s
    if biases is not None:
        out = out + biases.astype(np.float32)[..., None]
    return out.reshape(*w_packed.shape[:-1], cols)


def _untile_v_heads(
        x: np.ndarray,
        axis: int,
        num_k: int,
        r: int,
        d: int,
) -> np.ndarray:
    """Inverse of llama.cpp's `_reorder_v_heads`: tiled [r, num_k, d] -> grouped [num_k, r, d]."""

    if r == 1:
        return x
    shape = list(x.shape)
    axis = axis % x.ndim
    new = [*shape[:axis], r, num_k, d, *shape[axis + 1:]]
    x = x.reshape(new)
    perm = list(range(x.ndim))
    perm[axis], perm[axis + 1] = perm[axis + 1], perm[axis]
    return np.ascontiguousarray(x.transpose(perm)).reshape(shape)


class GGUFSource(TensorSource):
    """GGUF produced by llama.cpp's converter (arch `qwen35`)."""

    config: Qwen35Config

    def __init__(self, path: str | os.PathLike[str] | GgufFile) -> None:
        self.file = file = path if isinstance(path, GgufFile) else GgufFile(os.fspath(path))
        self.path: str = file.path
        self.reader = file.reader
        self._tensors = file.tensors
        arch = file.architecture
        if arch != 'qwen35':
            raise ValueError(f'unsupported GGUF architecture {arch!r} (want qwen35)')
        self.arch = arch
        # llama.cpp's converter always tiles the DeltaNet V heads; Ollama's records whether it did
        self.v_heads_tiled = bool(self.akv('ssm.v_head_reordered', True))
        self.config = self._build_config()
        self.tokenizer_spec = self._build_tokenizer_spec()
        self._canon = self._build_name_map()

    # metadata helpers

    def kv(self, key: str, default=None):
        return self.file.kv(key, default)

    def akv(self, key: str, default=None):
        return self.kv(f'{self.arch}.{key}', default)

    def _build_config(self) -> Qwen35Config:
        a = self.akv
        n_layer_all = int(a('block_count'))
        n_nextn = int(a('nextn_predict_layers', 0) or 0)
        n_layer = n_layer_all - n_nextn
        head_dim = int(a('attention.key_length'))
        n_head = a('attention.head_count')
        n_head = max(n_head) if isinstance(n_head, list) else int(n_head)
        n_kv = a('attention.head_count_kv')
        kv_per_layer = list(n_kv) if isinstance(n_kv, list) else None
        n_kv = max(n_kv) if isinstance(n_kv, list) else int(n_kv)
        layer_types = self._layer_types(n_layer, kv_per_layer)
        state = int(a('ssm.state_size'))
        n_v = int(a('ssm.time_step_rank'))
        n_k = int(a('ssm.group_count'))
        inner = int(a('ssm.inner_size'))
        check.state(inner == n_v * state, f'{(inner, n_v, state)=}')
        tokens = self.kv('tokenizer.ggml.tokens')
        vocab = int(a('vocab_size', len(tokens)) or len(tokens))
        emb = self._tensors['token_embd.weight']
        if vocab != int(emb.shape[1]):
            vocab = int(emb.shape[1])
        scaling_type = a('rope.scaling.type')
        rope_scaling = None
        if scaling_type and scaling_type != 'none':
            rope_scaling = {
                k.split('rope.scaling.')[-1]: a(k)
                for k in [
                    'rope.scaling.type',
                    'rope.scaling.factor',
                    'rope.scaling.original_context_length',
                    'rope.scaling.attn_factor',
                ]
                if a(k) is not None
            }
        return Qwen35Config(
            vocab_size=vocab,
            hidden_size=int(a('embedding_length')),
            num_layers=n_layer,
            intermediate_size=int(a('feed_forward_length')),
            rms_eps=float(a('attention.layer_norm_rms_epsilon')),
            num_heads=n_head,
            num_kv_heads=n_kv,
            head_dim=head_dim,
            rope_theta=float(a('rope.freq_base', 10000.0)),
            rope_dim=int(a('rope.dimension_count', head_dim // 4)),
            num_k_heads=n_k,
            num_v_heads=n_v,
            head_k_dim=state,
            head_v_dim=state,
            conv_kernel=int(a('ssm.conv_kernel')),
            layer_types=layer_types,
            context_length=int(a('context_length', 262144) or 262144),
            rope_scaling=rope_scaling,
            tied_embeddings='output.weight' not in self._tensors,
            num_mtp_layers=n_nextn,
            extra={
                'gguf_path': str(self.path),
                'n_nextn': n_nextn,
                'file_type': self.kv('general.file_type'),
            },
        )

    def _layer_types(self, n_layer: int, kv_per_layer: list[int] | None) -> list[str]:
        """
        Which blocks are Gated DeltaNet and which are full attention. The tensors themselves are the ground truth
        (`ssm_a` only exists in linear blocks); the metadata -- `attention.recurrent_layers` (llama.cpp), a per-layer
        `attention.head_count_kv` with zeros for recurrent blocks (llama.cpp and Ollama), or `full_attention_interval`
        -- is used to cross-check and as a fallback for files with no block tensors.
        """

        from_tensors: list[str] | None = None
        if f'blk.{n_layer - 1}.attn_norm.weight' in self._tensors:
            from_tensors = ['linear' if f'blk.{i}.ssm_a' in self._tensors else 'full' for i in range(n_layer)]
        recr = self.akv('attention.recurrent_layers')
        if recr is not None:
            from_meta = ['linear' if bool(r) else 'full' for r in list(recr)[:n_layer]]
        elif kv_per_layer is not None and len(kv_per_layer) >= n_layer:
            from_meta = ['linear' if int(k) == 0 else 'full' for k in kv_per_layer[:n_layer]]
        else:
            interval = int(self.akv('full_attention_interval', 4) or 4)
            from_meta = ['linear' if (i + 1) % interval else 'full' for i in range(n_layer)]
        if from_tensors is None:
            return from_meta
        if from_tensors != from_meta:
            log.warning('layer kinds from tensors disagree with metadata; trusting tensors')
        return from_tensors

    def _build_tokenizer_spec(self) -> dict:
        spec = self.file.tokenizer_spec()
        return {**spec, 'pre': spec['pre'] if spec['pre'] is not None else 'qwen2'}

    # name mapping GGUF -> canonical

    def _build_name_map(self) -> dict[str, tuple]:
        """
        canonical name -> (gguf name, post-processing tag).

        Two GGUF flavours exist for this arch: llama.cpp's converter and Ollama's own (convert_qwen3next.go). They agree
        on everything except the DeltaNet dt bias, which llama.cpp writes as `ssm_dt.bias` and Ollama as bare `ssm_dt`;
        where names differ the first present alternative wins. Ollama also records whether the V heads were tiled
        (`ssm.v_head_reordered`); llama.cpp always tiles, so the default is True.
        """

        c = self.config
        ts = self._tensors

        def first(*cands: str) -> str:
            for cand in cands:
                if cand in ts:
                    return cand
            return cands[0]

        m: dict[str, tuple] = {
            'embed_tokens.weight': ('token_embd.weight', None),
            'norm.weight': ('output_norm.weight', None),
        }
        if 'output.weight' in ts:
            m['lm_head.weight'] = ('output.weight', None)
        for i, lt in enumerate(c.layer_types):
            p = f'blk.{i}.'
            q = f'layers.{i}.'
            m[q + 'input_layernorm.weight'] = (p + 'attn_norm.weight', None)
            m[q + 'post_attention_layernorm.weight'] = (
                first(p + 'post_attention_norm.weight', p + 'attn_post_norm.weight'),
                None,
            )
            m[q + 'mlp.gate_proj.weight'] = (p + 'ffn_gate.weight', None)
            m[q + 'mlp.up_proj.weight'] = (p + 'ffn_up.weight', None)
            m[q + 'mlp.down_proj.weight'] = (p + 'ffn_down.weight', None)
            if lt == 'full':
                fused = (
                    p + 'attn_qkv.weight' in self._tensors and
                    p + 'attn_q.weight' not in self._tensors
                )
                if fused:
                    m[q + 'self_attn.q_proj.weight'] = (p + 'attn_qkv.weight', 'fused_q')
                    m[q + 'self_attn.k_proj.weight'] = (p + 'attn_qkv.weight', 'fused_k')
                    m[q + 'self_attn.v_proj.weight'] = (p + 'attn_qkv.weight', 'fused_v')
                else:
                    m[q + 'self_attn.q_proj.weight'] = (p + 'attn_q.weight', None)
                    m[q + 'self_attn.k_proj.weight'] = (p + 'attn_k.weight', None)
                    m[q + 'self_attn.v_proj.weight'] = (p + 'attn_v.weight', None)
                m[q + 'self_attn.o_proj.weight'] = (p + 'attn_output.weight', None)
                m[q + 'self_attn.q_norm.weight'] = (p + 'attn_q_norm.weight', None)
                m[q + 'self_attn.k_norm.weight'] = (p + 'attn_k_norm.weight', None)
            else:
                m[q + 'linear_attn.in_proj_qkv.weight'] = (p + 'attn_qkv.weight', 'untile_qkv_rows')
                m[q + 'linear_attn.in_proj_z.weight'] = (p + 'attn_gate.weight', 'untile_rows_dv')
                m[q + 'linear_attn.in_proj_b.weight'] = (p + 'ssm_beta.weight', 'untile_rows_1')
                m[q + 'linear_attn.in_proj_a.weight'] = (p + 'ssm_alpha.weight', 'untile_rows_1')
                m[q + 'linear_attn.conv1d.weight'] = (p + 'ssm_conv1d.weight', 'untile_conv')
                m[q + 'linear_attn.A'] = (p + 'ssm_a', 'untile_rows_1')
                m[q + 'linear_attn.dt_bias'] = (
                    first(p + 'ssm_dt.bias', p + 'ssm_dt', p + 'ssm_dt.weight'),
                    'untile_rows_1',
                )
                m[q + 'linear_attn.norm.weight'] = (p + 'ssm_norm.weight', None)
                m[q + 'linear_attn.out_proj.weight'] = (p + 'ssm_out.weight', 'untile_cols_dv')
        if c.num_mtp_layers:
            # the draft head is the block after the text stack: a full-attention block plus the `nextn` stem
            p = f'blk.{c.num_layers}.'
            q = 'mtp.layers.0.'
            m['mtp.fc.weight'] = (p + 'nextn.eh_proj.weight', None)
            m['mtp.pre_fc_norm_embedding.weight'] = (p + 'nextn.enorm.weight', None)
            m['mtp.pre_fc_norm_hidden.weight'] = (p + 'nextn.hnorm.weight', None)
            m['mtp.norm.weight'] = (
                first(p + 'nextn.shared_head_norm.weight', p + 'nextn.shared_head.norm.weight'),
                None,
            )
            m[q + 'input_layernorm.weight'] = (p + 'attn_norm.weight', None)
            m[q + 'post_attention_layernorm.weight'] = (
                first(p + 'post_attention_norm.weight', p + 'attn_post_norm.weight'),
                None,
            )
            m[q + 'mlp.gate_proj.weight'] = (p + 'ffn_gate.weight', None)
            m[q + 'mlp.up_proj.weight'] = (p + 'ffn_up.weight', None)
            m[q + 'mlp.down_proj.weight'] = (p + 'ffn_down.weight', None)
            m[q + 'self_attn.q_proj.weight'] = (p + 'attn_q.weight', None)
            m[q + 'self_attn.k_proj.weight'] = (p + 'attn_k.weight', None)
            m[q + 'self_attn.v_proj.weight'] = (p + 'attn_v.weight', None)
            m[q + 'self_attn.o_proj.weight'] = (p + 'attn_output.weight', None)
            m[q + 'self_attn.q_norm.weight'] = (p + 'attn_q_norm.weight', None)
            m[q + 'self_attn.k_norm.weight'] = (p + 'attn_k_norm.weight', None)
        missing = [(k, g) for k, (g, _) in m.items() if g not in ts]
        if missing:
            blocks = sorted({g.split('.')[1] for _, g in missing if g.startswith('blk.')}, key=int)[:2]
            have = [n for n in ts if any(n.startswith(f'blk.{b}.') for b in blocks)]
            raise KeyError(
                f'GGUF is missing {len(missing)} expected tensors, e.g. {missing[:4]}; '
                f'tensors present in the first affected blocks: {have}',
            )
        return m

    def names(self) -> list[str]:
        return list(self._canon.keys())

    def has(self, name: str) -> bool:
        return name in self._canon

    def shape(self, name: str) -> tuple[int, ...] | None:
        entry = self._canon.get(name)
        if entry is None:
            return None
        gname, tag = entry
        sh = tuple(reversed([int(d) for d in self._tensors[gname].shape]))
        c = self.config
        if tag == 'fused_q':
            return (c.num_heads * c.head_dim * 2, sh[1])
        if tag in ('fused_k', 'fused_v'):
            return (c.num_kv_heads * c.head_dim, sh[1])
        return sh

    def raw(self, gguf_name: str) -> np.ndarray:
        # gguf-py hands back numpy arrays in row-major (reversed ggml ne) order, i.e. HF [out, in].
        return self.file.dense(gguf_name)

    def get(self, name: str) -> np.ndarray:
        gname, tag = self._canon[name]
        x = self.raw(gname)
        c = self.config
        r = c.num_v_heads // c.num_k_heads
        if tag is None or (tag.startswith('untile_') and not self.v_heads_tiled):
            return x
        if tag.startswith('fused_'):
            nq = c.num_heads * c.head_dim * 2
            nk = c.num_kv_heads * c.head_dim
            if tag == 'fused_q':
                return x[:nq]
            if tag == 'fused_k':
                return x[nq:nq + nk]
            return x[nq + nk:nq + 2 * nk]
        if tag == 'untile_qkv_rows':
            qk = 2 * c.key_dim
            v = _untile_v_heads(x[qk:], 0, c.num_k_heads, r, c.head_v_dim)
            return np.concatenate([x[:qk], v], axis=0)
        if tag == 'untile_rows_dv':
            return _untile_v_heads(x, 0, c.num_k_heads, r, c.head_v_dim)
        if tag == 'untile_rows_1':
            return _untile_v_heads(x, 0, c.num_k_heads, r, 1)
        if tag == 'untile_cols_dv':
            return _untile_v_heads(x, 1, c.num_k_heads, r, c.head_v_dim)
        if tag == 'untile_conv':
            qk = 2 * c.key_dim
            v = _untile_v_heads(x[qk:], 0, c.num_k_heads, r, c.head_v_dim)
            return np.concatenate([x[:qk], v], axis=0)
        raise ValueError(tag)


class OllamaTensorSource(TensorSource):
    """Ollama's newer blob format: per-tensor packed safetensors with HF names."""

    config: Qwen35Config

    _PREFIXES = ('model.language_model.', 'model.')

    def __init__(self, om: OllamaModel) -> None:
        self.om = om
        self._layers: dict[str, dict] = {}
        for l in om.layers(MT_TENSOR):
            self._layers[self._canon_name(l['name'])] = l
        cfg_layer = next(
            (l for l in om.layers(MT_JSON) if l.get('name') == 'config.json'), None,
        )
        if cfg_layer is None:
            raise FileNotFoundError('config.json layer not found in manifest')
        with open(om.blob(cfg_layer['digest'])) as f:
            cfg = json.load(f)
        self.hf_config = cfg
        self.config = self._build_config(cfg)
        tok_layer = next(
            (l for l in om.layers(MT_JSON) if l.get('name') == 'tokenizer.json'), None,
        )
        tcfg_layer = next(
            (l for l in om.layers(MT_JSON) if l.get('name') == 'tokenizer_config.json'),
            None,
        )
        tok_json = None
        if tok_layer:
            with open(om.blob(tok_layer['digest'])) as f:
                tok_json = json.load(f)
        tcfg_json = None
        if tcfg_layer:
            with open(om.blob(tcfg_layer['digest'])) as f:
                tcfg_json = json.load(f)
        self.tokenizer_spec = {
            'kind': 'hf',
            'tokenizer_json': tok_json,
            'tokenizer_config': tcfg_json,
            'eos_id': cfg.get('eos_token_id'),
        }
        self._files: dict[str, SafetensorsFile] = {}

    @classmethod
    def _canon_name(cls, name: str) -> str:
        for p in cls._PREFIXES:
            if name.startswith(p):
                name = name[len(p):]
                break
        return name

    @classmethod
    def config_from_hf(cls, cfg: dict) -> Qwen35Config:
        """Our config from a Hugging Face config.json's contents."""

        return cls._build_config(cfg)

    @classmethod
    def _build_config(cls, cfg: dict) -> Qwen35Config:
        t = cfg.get('text_config', cfg)
        mt = str(t.get('model_type', cfg.get('model_type', '')))
        if mt.startswith(('qwen4_exp', 'qwen4_moe')):
            return cls._build_qwen4exp_config(cfg, t)
        rp = t.get('rope_parameters') or t.get('rope_scaling') or {}
        head_dim = t.get('head_dim') or t['hidden_size'] // t['num_attention_heads']
        prf = rp.get('partial_rotary_factor', t.get('partial_rotary_factor', 0.25))
        n_layer = t['num_hidden_layers']
        lts = t.get('layer_types')
        if lts is None:
            interval = t.get('full_attention_interval', 4)
            lts = [
                'full_attention' if (i + 1) % interval == 0 else 'linear_attention'
                for i in range(n_layer)
            ]
        layer_types = ['linear' if x == 'linear_attention' else 'full' for x in lts]
        rope_type = rp.get('rope_type', rp.get('type', 'default'))
        rope_scaling = None if rope_type in (None, 'default') else rp
        return Qwen35Config(
            vocab_size=t['vocab_size'],
            hidden_size=t['hidden_size'],
            num_layers=n_layer,
            intermediate_size=t['intermediate_size'],
            rms_eps=t.get('rms_norm_eps', 1e-6),
            num_heads=t['num_attention_heads'],
            num_kv_heads=t['num_key_value_heads'],
            head_dim=head_dim,
            rope_theta=float(rp.get('rope_theta', t.get('rope_theta', 10000.0))),
            rope_dim=int(head_dim * prf),
            num_k_heads=t['linear_num_key_heads'],
            num_v_heads=t['linear_num_value_heads'],
            head_k_dim=t['linear_key_head_dim'],
            head_v_dim=t['linear_value_head_dim'],
            conv_kernel=t['linear_conv_kernel_dim'],
            layer_types=layer_types,
            context_length=t.get('max_position_embeddings', 262144),
            rope_scaling=rope_scaling,
            tied_embeddings=bool(t.get('tie_word_embeddings', cfg.get('tie_word_embeddings', False))),
            num_mtp_layers=int(t.get('mtp_num_hidden_layers', cfg.get('mtp_num_hidden_layers', 0)) or 0),
            extra={'format': 'ollama-tensor'},
        )

    @classmethod
    def _build_qwen4exp_config(cls, cfg: dict, t: dict) -> Qwen4ExpConfig:
        """
        Qwen4 MoE family (`qwen4_exp` / Qwen3.8-Flash-Next, `qwen4_moe` / Qwen4-35B-A3B): the geometry shared with
        Qwen3.5, then its own parts (FLASHNEXT.md).
        """

        mt = str(t.get('model_type', cfg.get('model_type', '')))
        is_qwen4_moe = mt.startswith('qwen4_moe')
        base = cls._build_config({
            **t,
            'model_type': 'qwen3_5_text',
            'intermediate_size': 0,
            'tie_word_embeddings': t.get('tie_word_embeddings', cfg.get('tie_word_embeddings', False)),
        })
        raw_lt = t.get('layer_types')
        if raw_lt is not None:
            layer_types = ['linear' if x == 'linear_attention' else 'indexed' for x in raw_lt]
        else:
            layer_types = ['linear' if x == 'linear' else 'indexed' for x in base.layer_types]
        eos = t.get('eos_token_id', cfg.get('eos_token_id'))
        mtp_raw = t.get('mtp')
        mtp_dict: dict[str, ta.Any] = mtp_raw if isinstance(mtp_raw, dict) else {}
        num_mtp = int(
            t.get('num_mtp_layers')
            or t.get('mtp_num_hidden_layers')
            or mtp_dict.get('num_hidden_layers')
            or cfg.get('mtp_num_hidden_layers')
            or 0,
        )
        mtp_theta = mtp_dict.get('rope_theta')
        return Qwen4ExpConfig(
            **{
                f.name: getattr(base, f.name)
                for f in dc.fields(base)
                if f.name not in ('layer_types', 'output_gate', 'num_mtp_layers')
            },
            layer_types=layer_types,
            num_mtp_layers=num_mtp,
            num_experts=t['num_experts'],
            num_experts_per_tok=t['num_experts_per_tok'],
            moe_intermediate_size=t['moe_intermediate_size'],
            shared_expert_intermediate_size=t['shared_expert_intermediate_size'],
            norm_topk_prob=t.get('norm_topk_prob', True),
            hc_count=t.get('hc_count', 4),
            hc_lowrank=t.get('hc_lowrank', 320),
            output_gate=t.get('output_gate_type') or t.get('hidden_act', 'silu'),
            indexer_heads=t.get('indexer_n_heads') or (4 if is_qwen4_moe else 0),
            indexer_head_dim=t.get('indexer_head_dim') or (256 if is_qwen4_moe else 0),
            indexer_budget=t.get('indexer_budget') or (2048 if is_qwen4_moe else 0),
            indexer_compress_ratio=t.get('indexer_compress_ratio') or (4 if is_qwen4_moe else 0),
            ple_layers=sorted(i - 1 for i in (t.get('ple_layer_ids') or [])),
            ple_embed_dim=t.get('ple_embed_dim') or t['hidden_size'],
            ple_conv_kernel=t.get('ple_conv_kernel_size', 4),
            ngram_size=t.get('ngram_size', 3),
            heads_per_ngram=t.get('heads_per_ngram', 8),
            ngram_vocab_size_base=t.get('ngram_vocab_size_base', 20_000_000),
            ngram_vocab_divisor=t.get('make_ngram_vocab_size_divisible_by', 128),
            ngram_seed=t.get('seed', 1234),
            eos_id=(eos[0] if isinstance(eos, list) else eos) or 0,
            mtp_rope_theta=float(mtp_theta) if mtp_theta is not None else None,
        )

    # the n-gram table is stored in shards (`...ngram_embedding.shard_{i}.weight`); it is one tensor to the model
    _NGRAM_SHARD = '.ngram_embedding.shard_'

    def _ngram_shards(self, name: str) -> list[str]:
        prefix = name[: -len('weight')] + 'shard_'
        shards = [n for n in self._layers if n.startswith(prefix)]
        return sorted(shards, key=lambda n: int(n[len(prefix):].split('.')[0]))

    def names(self) -> list[str]:
        out = []
        for n in self._layers:
            if n.endswith('.A_log'):
                out.append(n[: -len('A_log')] + 'A')
            elif self._NGRAM_SHARD in n:
                whole = n[:n.index(self._NGRAM_SHARD)] + '.ngram_embedding.weight'
                if whole not in out:
                    out.append(whole)
            else:
                out.append(n)
        return out

    def _file(self, canon: str) -> SafetensorsFile:
        l = self._layers[canon]
        d = l['digest']
        if d not in self._files:
            self._files[d] = SafetensorsFile(self.om.blob(d))
        return self._files[d]

    def _raw(self, canon: str):
        f = self._file(canon)
        raw_name = self._layers[canon]['name']
        names = f.names()
        base = (
            raw_name
            if raw_name in names else
            next(n for n in names if not n.endswith(('.scale', '.bias')))
        )
        w = f.get(base)
        if w.dtype != np.uint32:
            return w, None
        md = f.metadata
        qt = md.get(base + '.quant_type') or md.get('quant_type') or 'int4'
        gs = int(md.get(base + '.group_size') or md.get('group_size') or 64)
        bits = {'int4': 4, 'int8': 8}.get(qt.lower())
        if bits is None:
            raise NotImplementedError(f'MLX quant mode {qt!r} not supported (only affine int4/int8)')
        scales = f.get(base + '.scale')
        biases = f.get(base + '.bias') if (base + '.bias') in names else None
        return w, (scales, biases, bits, gs)

    def _load_hf(self, canon: str) -> np.ndarray:
        w, q = self._raw(canon)
        if q is not None:
            scales, biases, bits, gs = q
            w = mlx_affine_dequant(w, scales, biases, bits, gs)
        return np.ascontiguousarray(w, dtype=np.float32)

    def get_quant(self, name: str) -> NativeQuant | None:
        if name not in self._layers or name.endswith('.linear_attn.A'):
            return None
        w, q = self._raw(name)
        if q is None or w.ndim != 2:
            return None
        scales, biases, bits, gs = q
        # MLX packs `32 // bits` values per little-endian uint32, first value in the low bits: viewing the words as
        # bytes gives the values in order (int8), or two per byte with the first in the low nibble (int4).
        per_word = 32 // bits
        vals = np.ascontiguousarray(w).view(np.uint8)
        if bits == 4:
            vals = np.stack([vals & 0xF, vals >> 4], axis=-1).reshape(w.shape[0], w.shape[1] * per_word)
        if biases is None:
            biases = np.zeros_like(scales)
        return NativeQuant(np.ascontiguousarray(vals), scales, biases, bits, gs)

    def get(self, name: str) -> np.ndarray:
        if name.endswith('.linear_attn.A'):
            return -np.exp(self._load_hf(name[:-1] + 'A_log'))
        if name.endswith('.ngram_embedding.weight') and name not in self._layers:
            return np.concatenate([self._load_hf(s) for s in self._ngram_shards(name)], 0)
        x = self._load_hf(name)
        # HF stores zero-centred norm weights (1 + w) for every RMSNorm except the gated one (the draft head's
        # pre_fc_norm_* are norms too, just not named *norm.weight; so are Flash-Next's n-gram layer's norm_*)
        if (
                (name.endswith('norm.weight') and not name.endswith('linear_attn.norm.weight')) or
                'pre_fc_norm' in name or
                '.ple.norm_' in name
        ):
            x = x + 1.0
        if name.endswith('conv1d.weight') and x.ndim == 3:  # the Gated DeltaNet's, and the n-gram layer's
            x = x[:, 0, :]
        return x


class HFSource(OllamaTensorSource):
    """
    A Hugging Face checkpoint directory (config.json, tokenizer.json, model*.safetensors, optionally
    model.safetensors.index.json) -- the original bf16 weights, for quantizing ourselves instead of requantizing
    someone else's k-quants. Same names, config and transforms as the Ollama tensor-blob format, which is these
    files split per tensor.
    """

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self.path: str = os.path.expanduser(os.fspath(path))
        cfg_path = os.path.join(self.path, 'config.json')
        if not os.path.exists(cfg_path):
            raise FileNotFoundError(f'{self.path}: no config.json')
        with open(cfg_path) as f:
            cfg = json.load(f)
        self.hf_config = cfg
        self.config = self._build_config(cfg)
        self.config.extra['format'] = 'hf'
        tcfg_json = None
        for tc in (
                os.path.join(self.path, 'tokenizer_config.json'),
                os.path.join(self.path, 'tokenizer-compat', 'tokenizer_config.json'),
        ):
            if os.path.exists(tc):
                with open(tc) as f:
                    tcfg_json = json.load(f)
                break
        chat_template = (tcfg_json or {}).get('chat_template')
        if not chat_template:
            for ct in (
                    os.path.join(self.path, 'chat_template.jinja'),
                    os.path.join(self.path, 'tokenizer-compat', 'chat_template.jinja'),
            ):
                if os.path.exists(ct):
                    with open(ct) as f:
                        chat_template = f.read()
                    break
        eos_id = cfg.get('eos_token_id')
        if eos_id is None and isinstance(cfg.get('text_config'), dict):
            eos_id = cfg['text_config'].get('eos_token_id')
        tiktoken_path = os.path.join(self.path, 'tiktoken.model')
        if os.path.exists(tiktoken_path):
            self.tokenizer_spec = {
                'kind': 'tiktoken',
                'tiktoken_path': tiktoken_path,
                'tokenizer_config': tcfg_json,
                'chat_template': chat_template,
                'eos_id': eos_id,
            }
        else:
            tok_json = None
            for tj in (
                    os.path.join(self.path, 'tokenizer.json'),
                    os.path.join(self.path, 'tokenizer-compat', 'tokenizer.json'),
            ):
                if os.path.exists(tj):
                    with open(tj) as f:
                        tok_json = json.load(f)
                    break
            self.tokenizer_spec = {
                'kind': 'hf',
                'tokenizer_json': tok_json,
                'tokenizer_config': tcfg_json,
                'chat_template': chat_template,
                'eos_id': eos_id,
            }
        # canonical name -> (file, raw name)
        self._where: dict[str, tuple[str, str]] = {}
        index = os.path.join(self.path, 'model.safetensors.index.json')
        if os.path.exists(index):
            with open(index) as f:
                wm = json.load(f)['weight_map']
            files = {os.path.join(self.path, fn) for fn in wm.values()}
        else:
            files = set(glob.glob(os.path.join(self.path, '*.safetensors')))
        self._st: dict[str, SafetensorsFile] = {}
        for fp in sorted(files):
            st = SafetensorsFile(fp)
            self._st[fp] = st
            for raw in st.names():
                self._where[self._canon_name(raw)] = (fp, raw)
        if not self._where:
            raise FileNotFoundError(f'{self.path}: no *.safetensors')
        self._layers = {n: {'name': raw} for n, (fp, raw) in self._where.items()}  # what names()/get_quant() read
        self._nvfp4_experts: set[str] = self._detect_nvfp4_experts()
        self._fp8_block_experts: set[str] = self._detect_fp8_block_experts()
        self._fused_dense_experts: dict[str, str] = self._detect_fused_dense_experts()
        self._names_cache: list[str] | None = None
        self._names_set: frozenset[str] | None = None

    def shape(self, name: str) -> tuple[int, ...] | None:
        if name in self._fused_dense_experts:
            loc = self._where.get(self._fused_dense_experts[name])
            if loc is not None:
                return self._st[loc[0]].shape(loc[1])
        if name in self._nvfp4_experts or name in self._fp8_block_experts:
            cfg = check.isinstance(self.config, Qwen4ExpConfig)
            prefix, kind = name.rsplit('.', 1)
            if kind == 'gate_up':
                g_loc = self._where.get(f'{prefix}.0.gate_proj.weight')
                u_loc = self._where.get(f'{prefix}.0.up_proj.weight')
                if g_loc is not None and u_loc is not None:
                    gs = self._st[g_loc[0]].shape(g_loc[1])
                    us = self._st[u_loc[0]].shape(u_loc[1])
                    mul = 2 if name in self._nvfp4_experts else 1
                    return (cfg.num_experts, int(gs[0]) + int(us[0]), int(gs[1]) * mul)
            elif kind == 'down':
                d_loc = self._where.get(f'{prefix}.0.down_proj.weight')
                if d_loc is not None:
                    ds = self._st[d_loc[0]].shape(d_loc[1])
                    mul = 2 if name in self._nvfp4_experts else 1
                    return (cfg.num_experts, int(ds[0]), int(ds[1]) * mul)
        loc = self._where.get(name)
        if loc is None:
            return None
        fp, raw = loc
        return self._st[fp].shape(raw)

    def _detect_fused_dense_experts(self) -> dict[str, str]:
        """Detect fused 3-D BF16/F16/F32 expert tensors (`mlp.experts.{gate_up_proj,down_proj}`)."""

        if not isinstance(self.config, Qwen4ExpConfig):
            return {}
        found: dict[str, str] = {}
        prefixes = [f'layers.{i}.mlp.experts.' for i in range(self.config.num_layers)]
        if self.config.num_mtp_layers:
            prefixes.extend(f'mtp.layers.{i}.mlp.experts.' for i in range(self.config.num_mtp_layers))
        for pfx in prefixes:
            for stack_suf, raw_suf in (('gate_up', 'gate_up_proj'), ('down', 'down_proj')):
                stack_name = pfx + stack_suf
                if stack_name in self._nvfp4_experts or stack_name in self._fp8_block_experts:
                    continue
                for cand in (pfx + raw_suf, pfx + raw_suf + '.weight'):
                    if cand in self._where:
                        fp, raw = self._where[cand]
                        if len(self._st[fp].shape(raw)) == 3 and self._st[fp].dtype(raw) in ('BF16', 'F16', 'F32'):
                            found[stack_name] = cand
                            break
        return found

    def _detect_nvfp4_experts(self) -> set[str]:
        """Detect per-expert ModelOpt NVFP4 weights (U8 weight + F8_E4M3 weight_scale + F32 weight_scale_2)."""

        if not isinstance(self.config, Qwen4ExpConfig):
            return set()
        found: set[str] = set()
        prefixes = [f'layers.{i}.mlp.experts.' for i in range(self.config.num_layers)]
        if self.config.num_mtp_layers:
            prefixes.extend(f'mtp.layers.{i}.mlp.experts.' for i in range(self.config.num_mtp_layers))
        for pfx in prefixes:
            g_key = f'{pfx}0.gate_proj.weight'
            gs2_key = f'{pfx}0.gate_proj.weight_scale_2'
            d_key = f'{pfx}0.down_proj.weight'
            ds2_key = f'{pfx}0.down_proj.weight_scale_2'
            if g_key in self._where and gs2_key in self._where:
                fp, raw = self._where[g_key]
                if self._st[fp].dtype(raw) == 'U8':
                    found.add(f'{pfx}gate_up')
            if d_key in self._where and ds2_key in self._where:
                fp, raw = self._where[d_key]
                if self._st[fp].dtype(raw) == 'U8':
                    found.add(f'{pfx}down')
        return found

    def _detect_fp8_block_experts(self) -> set[str]:
        """Detect per-expert 2-D block-scaled FP8 weights (F8_E4M3 weight + weight_scale_inv)."""

        if not isinstance(self.config, Qwen4ExpConfig):
            return set()
        found: set[str] = set()
        prefixes = [f'layers.{i}.mlp.experts.' for i in range(self.config.num_layers)]
        if self.config.num_mtp_layers:
            prefixes.extend(f'mtp.layers.{i}.mlp.experts.' for i in range(self.config.num_mtp_layers))
        for pfx in prefixes:
            g_key = f'{pfx}0.gate_proj.weight'
            gs_key = f'{pfx}0.gate_proj.weight_scale_inv'
            d_key = f'{pfx}0.down_proj.weight'
            ds_key = f'{pfx}0.down_proj.weight_scale_inv'
            if g_key in self._where and gs_key in self._where:
                fp, raw = self._where[g_key]
                if self._st[fp].dtype(raw) == 'F8_E4M3':
                    found.add(f'{pfx}gate_up')
            if d_key in self._where and ds_key in self._where:
                fp, raw = self._where[d_key]
                if self._st[fp].dtype(raw) == 'F8_E4M3':
                    found.add(f'{pfx}down')
        return found

    def names(self) -> list[str]:
        if self._names_cache is None:
            out = super().names()
            if self._nvfp4_experts:
                out.extend(sorted(self._nvfp4_experts))
            if self._fp8_block_experts:
                out.extend(sorted(self._fp8_block_experts))
            if self._fused_dense_experts:
                out.extend(sorted(self._fused_dense_experts))
            self._names_cache = out
            self._names_set = frozenset(out)
        return list(self._names_cache)

    def has(self, name: str) -> bool:
        if self._names_set is None:
            self.names()
        return name in check.not_none(self._names_set)

    def _raw_u8(self, canon: str) -> np.ndarray:
        fp, raw = self._where[canon]
        return self._st[fp].raw(raw)

    def _scalar_f32(self, canon: str) -> float:
        fp, raw = self._where[canon]
        return float(np.asarray(self._st[fp].get(raw), dtype=np.float32).reshape(-1)[0])

    def get_microscaled(self, name: str) -> MicroscaledWeight | None:
        if name not in self._nvfp4_experts:
            return None
        cfg = check.isinstance(self.config, Qwen4ExpConfig)
        E = cfg.num_experts
        prefix, kind = name.rsplit('.', 1)  # '<...>.mlp.experts', 'gate_up' or 'down'
        prefix += '.'

        if kind == 'gate_up':
            g0 = self._raw_u8(f'{prefix}0.gate_proj.weight')
            u0 = self._raw_u8(f'{prefix}0.up_proj.weight')
            gs0 = self._raw_u8(f'{prefix}0.gate_proj.weight_scale')
            n_g, half_k = int(g0.shape[0]), int(g0.shape[1])
            n_u = int(u0.shape[0])
            nb = int(gs0.shape[1])
            codes = np.empty((E, n_g + n_u, half_k), dtype=np.uint8)
            scales = np.empty((E, n_g + n_u, nb), dtype=np.uint8)
            outer = np.empty((E,), dtype=np.float32)

            def _load_gu(e: int) -> None:
                ep = f'{prefix}{e}.'
                s2_g = self._scalar_f32(ep + 'gate_proj.weight_scale_2')
                s2_u = self._scalar_f32(ep + 'up_proj.weight_scale_2')
                if abs(s2_g - s2_u) > 1e-6 * max(abs(s2_g), abs(s2_u), 1e-12):
                    raise ValueError(f'{ep}: gate/up weight_scale_2 differ ({s2_g} vs {s2_u})')
                codes[e, :n_g] = self._raw_u8(ep + 'gate_proj.weight')
                codes[e, n_g:] = self._raw_u8(ep + 'up_proj.weight')
                scales[e, :n_g] = self._raw_u8(ep + 'gate_proj.weight_scale')
                scales[e, n_g:] = self._raw_u8(ep + 'up_proj.weight_scale')
                outer[e] = s2_g

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, E))) as pool:
                list(pool.map(_load_gu, range(E)))

            return MicroscaledWeight('nvfp4', codes, scales, outer, (E, n_g + n_u, half_k * 2))

        d0 = self._raw_u8(f'{prefix}0.down_proj.weight')
        ds0 = self._raw_u8(f'{prefix}0.down_proj.weight_scale')
        n_d, half_k = int(d0.shape[0]), int(d0.shape[1])
        nb = int(ds0.shape[1])
        codes = np.empty((E, n_d, half_k), dtype=np.uint8)
        scales = np.empty((E, n_d, nb), dtype=np.uint8)
        outer = np.empty((E,), dtype=np.float32)

        def _load_down(e: int) -> None:
            ep = f'{prefix}{e}.down_proj.'
            codes[e] = self._raw_u8(ep + 'weight')
            scales[e] = self._raw_u8(ep + 'weight_scale')
            outer[e] = self._scalar_f32(ep + 'weight_scale_2')

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, E))) as pool:
            list(pool.map(_load_down, range(E)))

        return MicroscaledWeight('nvfp4', codes, scales, outer, (E, n_d, half_k * 2))

    def get_block_fp8(self, name: str) -> BlockFp8Weight | None:
        if name not in self._fp8_block_experts:
            return None
        cfg = check.isinstance(self.config, Qwen4ExpConfig)
        E = cfg.num_experts
        prefix, kind = name.rsplit('.', 1)
        prefix += '.'

        if kind == 'gate_up':
            g0 = self._raw_u8(f'{prefix}0.gate_proj.weight')
            u0 = self._raw_u8(f'{prefix}0.up_proj.weight')
            gs0 = self._load_hf(f'{prefix}0.gate_proj.weight_scale_inv')
            us0 = self._load_hf(f'{prefix}0.up_proj.weight_scale_inv')
            n_g, k = int(g0.shape[0]), int(g0.shape[1])
            n_u = int(u0.shape[0])
            sn_g, sk = int(gs0.shape[0]), int(gs0.shape[1])
            sn_u = int(us0.shape[0])
            block_n = n_g // sn_g
            block_k = k // sk
            codes = np.empty((E, n_g + n_u, k), dtype=np.uint8)
            scales = np.empty((E, sn_g + sn_u, sk), dtype=np.float32)

            def _load_gu(e: int) -> None:
                ep = f'{prefix}{e}.'
                codes[e, :n_g] = self._raw_u8(ep + 'gate_proj.weight')
                codes[e, n_g:] = self._raw_u8(ep + 'up_proj.weight')
                scales[e, :sn_g] = self._load_hf(ep + 'gate_proj.weight_scale_inv')
                scales[e, sn_g:] = self._load_hf(ep + 'up_proj.weight_scale_inv')

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, E))) as pool:
                list(pool.map(_load_gu, range(E)))

            return BlockFp8Weight(codes, scales, block_n, block_k, (E, n_g + n_u, k))

        d0 = self._raw_u8(f'{prefix}0.down_proj.weight')
        ds0 = self._load_hf(f'{prefix}0.down_proj.weight_scale_inv')
        n_d, k = int(d0.shape[0]), int(d0.shape[1])
        sn_d, sk = int(ds0.shape[0]), int(ds0.shape[1])
        block_n = n_d // sn_d
        block_k = k // sk
        codes = np.empty((E, n_d, k), dtype=np.uint8)
        scales = np.empty((E, sn_d, sk), dtype=np.float32)

        def _load_down(e: int) -> None:
            ep = f'{prefix}{e}.down_proj.'
            codes[e] = self._raw_u8(ep + 'weight')
            scales[e] = self._load_hf(ep + 'weight_scale_inv')

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, E))) as pool:
            list(pool.map(_load_down, range(E)))

        return BlockFp8Weight(codes, scales, block_n, block_k, (E, n_d, k))

    # Sharded dense (BF16/F16/F32) PLE tables at or above this byte size stay memory-mapped on the host via
    # `ShardedDenseTable` (0 VRAM), while tiny synthetic test tables keep running through the device-table path.
    HOST_DENSE_PLE_MIN_BYTES: ta.ClassVar[int] = 64 << 20

    def get_host_table(self, name: str) -> HostEmbeddingTable | None:
        if not name.endswith('.ngram_embedding.weight') or name in self._where:
            return None
        shards = self._ngram_shards(name)
        if not shards:
            return None
        fp0, raw0 = self._where[shards[0]]
        dt0 = self._st[fp0].dtype(raw0)
        if dt0 == 'F8_E4M3':
            scale_key = name[:-len('weight')] + 'weight_scale'
            scale = self._scalar_f32(scale_key) if scale_key in self._where else 1.0
            raw_shards = [self._raw_u8(s) for s in shards]
            return ShardedFp8Table(raw_shards, scale)
        if dt0 in ('BF16', 'F16', 'F32'):
            elem = 4 if dt0 == 'F32' else 2
            total_bytes = sum(
                int(np.prod(self._st[self._where[s][0]].shape(self._where[s][1]))) * elem
                for s in shards
            )
            if total_bytes >= self.HOST_DENSE_PLE_MIN_BYTES:
                views: list[np.ndarray] = []
                is_bf16 = False
                for s in shards:
                    fp, raw = self._where[s]
                    arr, is_bf16 = self._st[fp].raw_view(raw)
                    views.append(arr)
                return ShardedDenseTable(views, bf16=is_bf16)
        return None

    def get(self, name: str) -> np.ndarray:
        if name in self._fused_dense_experts:
            return self._load_hf(self._fused_dense_experts[name])
        if name in self._nvfp4_experts:
            return check.not_none(self.get_microscaled(name)).dequantize()
        if name in self._fp8_block_experts:
            return check.not_none(self.get_block_fp8(name)).dequantize()
        if name.endswith('.ngram_embedding.weight') and name not in self._where:
            shards = self._ngram_shards(name)
            if shards:
                fp0, raw0 = self._where[shards[0]]
                if self._st[fp0].dtype(raw0) == 'F8_E4M3':
                    scale_key = name[:-len('weight')] + 'weight_scale'
                    scale = self._scalar_f32(scale_key) if scale_key in self._where else 1.0
                    lut = e4m3_values() * np.float32(scale)
                    return np.concatenate([lut[self._raw_u8(s)] for s in shards], 0)
        return super().get(name)

    def _raw(self, canon: str):
        fp, raw = self._where[canon]
        return self._st[fp].get(raw), None  # never natively quantized
