# ruff: noqa: N803 N806
"""
Parameter layout, naming, file reader, and builder for DFlash / DFlash-2 draft checkpoints (both full-precision
BF16/F32 and ModelOpt W4A16 NVFP4).

In a combined target + draft load, DFlash parameters live under the canonical `mtp.` prefix (matching Inkling's
`mtp.` convention) so one `ParamLoader` plans, fuses, caches, and materializes both models together.
"""
import json
import os.path
import typing as ta

from omcore import lang

from ...load.plan import LayoutRules
from ...load.weights import SafetensorsFile
from ...ops.base import Ops
from ...ops.base import Weight
from ...ops.microscaled import MicroscaledMatrix
from .config import DFlashConfig
from .config import dflash_config_from_hf
from .drafter import DFlashDrafter
from .layers import DFlashGroupedConv
from .layers import DFlashLayer
from .selector import DFlashCandidateSelector


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


##


DFLASH_DRAFT_PREFIX = 'mtp.'

DFLASH_LAYOUT = LayoutRules(
    fusions=(
        # Fuse k_proj + v_proj into kv_proj (used in both context caching and block self-attention; keeps q_proj
        # separate so context KV projection doesn't compute wasted Q rows).
        (
            'self_attn.kv_proj.weight',
            (
                'self_attn.k_proj.weight',
                'self_attn.v_proj.weight',
            ),
            None,
        ),
        (
            'mlp.gate_up_proj.weight',
            (
                'mlp.gate_proj.weight',
                'mlp.up_proj.weight',
            ),
            None,
        ),
    ),
    keep_f32=(
        'hidden_norm.weight',
        'base_kernel',
        'q_norm.weight',
        'k_norm.weight',
        'input_layernorm.weight',
        'post_attention_layernorm.weight',
        'mtp.norm.weight',
    ),
    no_quant=(
        'attention_conv.kernel_projection',
        'mlp_conv.kernel_projection',
        'candidate_selector.',
    ),
)


def dflash_param_names(cfg: DFlashConfig) -> list[str]:
    names = ['fc.weight', 'hidden_norm.weight', 'norm.weight']
    for i in range(cfg.num_layers):
        p = f'layers.{i}.'
        names += [
            p + 'input_layernorm.weight',
            p + 'post_attention_layernorm.weight',
            p + 'self_attn.q_norm.weight',
            p + 'self_attn.k_norm.weight',
            p + 'self_attn.q_proj.weight',
            p + 'self_attn.k_proj.weight',
            p + 'self_attn.v_proj.weight',
            p + 'self_attn.o_proj.weight',
            p + 'mlp.gate_proj.weight',
            p + 'mlp.up_proj.weight',
            p + 'mlp.down_proj.weight',
        ]
        if cfg.conv_kernel_size > 0:
            names += [
                p + 'attention_conv.base_kernel',
                p + 'attention_conv.kernel_projection.weight',
                p + 'mlp_conv.base_kernel',
                p + 'mlp_conv.kernel_projection.weight',
            ]
    if cfg.selector_rank > 0:
        names += [
            'candidate_selector.hidden_projection.weight',
            'candidate_selector.predecessor_codebook',
            'candidate_selector.successor_codebook',
        ]
    return names


def discover_dflash_dir(model_path: str, *, explicit: str | None = None) -> str | None:
    """
    Locate a sibling or nested DFlash assistant directory for `model_path`: explicit path if given, then
    `<model_path>/assistant`, then `<model_path>-assistant` (HF convention for `*-assistant` companion repos).
    """

    base = os.path.expanduser(str(model_path)).rstrip('/')
    candidates: list[str] = []
    if explicit is not None:
        candidates.append(os.path.expanduser(str(explicit)))
    else:
        candidates.extend([
            os.path.join(base, 'assistant'),
            base + '-assistant',
        ])
    for cand in candidates:
        cfg_path = os.path.join(cand, 'config.json')
        if not os.path.exists(cfg_path):
            continue
        with open(cfg_path) as f:
            raw = json.load(f)
        if isinstance(raw, ta.Mapping) and 'dflash_config' in raw:
            return cand
    return None


class DFlashDraftFiles:
    """
    Reads a standalone DFlash / DFlash-2 assistant checkpoint directory (dense or ModelOpt W4A16 NVFP4) and serves
    its tensors under `prefix` (default `'mtp.'`) for a target model's `TensorSource`.
    """

    def __init__(self, path: str, *, prefix: str = DFLASH_DRAFT_PREFIX) -> None:
        super().__init__()

        self.path = os.path.expanduser(str(path))
        self.prefix = prefix

        with open(os.path.join(self.path, 'config.json')) as f:
            self.hf_config = json.load(f)
        self.config = dflash_config_from_hf(self.hf_config)

        self._files: dict[str, SafetensorsFile] = {}
        index = os.path.join(self.path, 'model.safetensors.index.json')
        if os.path.exists(index):
            with open(index) as f:
                wm: dict[str, str] = json.load(f)['weight_map']
            shard_names = sorted(set(wm.values()))
        else:
            shard_names = sorted(fn for fn in os.listdir(self.path) if fn.endswith('.safetensors'))

        for fn in shard_names:
            st = SafetensorsFile(os.path.join(self.path, fn))
            for raw in st.names():
                self._files[raw] = st
        if not self._files:
            raise FileNotFoundError(f'{self.path}: no *.safetensors in DFlash assistant dir')

        self._canon_to_raw: dict[str, str] = {}
        for raw in self._files:
            if raw.endswith(('_scale', '_scale_2', '.input_scale', '.k_scale', '.v_scale')):
                continue
            canon = raw.removeprefix('model.')
            self._canon_to_raw[self.prefix + canon] = raw

    def names(self) -> list[str]:
        return list(self._canon_to_raw)

    def has(self, name: str) -> bool:
        return name in self._canon_to_raw

    def _is_nvfp4(self, raw: str) -> bool:
        st = self._files[raw]
        sk = raw + '_scale'
        s2k = raw + '_scale_2'
        if sk not in self._files:
            if st.dtype(raw) == 'U8':
                raise ValueError(f'{raw}: stored as U8 without {sk}')
            return False
        if s2k not in self._files:
            raise ValueError(f'{raw}: stored with {sk} but missing {s2k}')
        dts = (st.dtype(raw), self._files[sk].dtype(sk))
        if dts != ('U8', 'F8_E4M3'):
            raise ValueError(f'{raw}: unsupported microscaled storage {dts}')
        return True

    def shape(self, name: str) -> tuple[int, ...] | None:
        raw = self._canon_to_raw.get(name)
        if raw is None:
            return None
        sh = self._files[raw].shape(raw)
        if self._is_nvfp4(raw) and len(sh) == 2:
            return (sh[0], sh[1] * 2)
        return sh

    def get_microscaled_matrix(self, name: str) -> MicroscaledMatrix | None:
        raw = self._canon_to_raw[name]
        if not self._is_nvfp4(raw):
            return None
        codes = self._files[raw].raw(raw)
        scales = self._files[raw + '_scale'].raw(raw + '_scale')
        outer = np.asarray(self._files[raw + '_scale_2'].get(raw + '_scale_2'), dtype=np.float32).reshape(1)
        N, half_K = int(codes.shape[0]), int(codes.shape[1])
        return MicroscaledMatrix('nvfp4', codes, scales, outer, (N, half_K * 2))

    def get(self, name: str) -> np.ndarray:
        mm = self.get_microscaled_matrix(name)
        if mm is not None:
            return mm.dequantize()
        raw = self._canon_to_raw[name]
        return np.ascontiguousarray(self._files[raw].get(raw), dtype=np.float32)


def build_dflash(
        cfg: DFlashConfig,
        params: ta.Mapping[str, Weight],
        ops: Ops,
        dtype: ta.Any,
        *,
        embed: Weight,
        lm_head: Weight,
) -> DFlashDrafter:
    """Assemble a `DFlashDrafter` from unprefixed materialized parameters plus the target's `embed` and `lm_head`."""

    layers: list[DFlashLayer] = []
    for i in range(cfg.num_layers):
        p = f'layers.{i}.'
        attn_conv = (
            DFlashGroupedConv(
                base_kernel=params[p + 'attention_conv.base_kernel'],
                kernel_proj=params[p + 'attention_conv.kernel_projection.weight'],
                group_size=cfg.conv_group_size,
            )
            if cfg.conv_kernel_size > 0
            else None
        )
        mlp_conv = (
            DFlashGroupedConv(
                base_kernel=params[p + 'mlp_conv.base_kernel'],
                kernel_proj=params[p + 'mlp_conv.kernel_projection.weight'],
                group_size=cfg.conv_group_size,
            )
            if cfg.conv_kernel_size > 0
            else None
        )
        layers.append(DFlashLayer(
            cfg=cfg,
            window=cfg.layer_window(i),
            attn_norm=params[p + 'input_layernorm.weight'],
            mlp_norm=params[p + 'post_attention_layernorm.weight'],
            q_norm=params[p + 'self_attn.q_norm.weight'],
            k_norm=params[p + 'self_attn.k_norm.weight'],
            wq=params[p + 'self_attn.q_proj.weight'],
            wkv=params.get(p + 'self_attn.kv_proj.weight'),
            wk=params.get(p + 'self_attn.k_proj.weight'),
            wv=params.get(p + 'self_attn.v_proj.weight'),
            wo=params[p + 'self_attn.o_proj.weight'],
            w_gate_up=params.get(p + 'mlp.gate_up_proj.weight'),
            w_gate=params.get(p + 'mlp.gate_proj.weight'),
            w_up=params.get(p + 'mlp.up_proj.weight'),
            w_down=params[p + 'mlp.down_proj.weight'],
            attn_conv=attn_conv,
            mlp_conv=mlp_conv,
            dtype=dtype,
        ))

    selector = (
        DFlashCandidateSelector(
            hidden_proj=params['candidate_selector.hidden_projection.weight'],
            pred_codebook=params['candidate_selector.predecessor_codebook'],
            succ_codebook=params['candidate_selector.successor_codebook'],
            top_k=cfg.selector_top_k,
            dtype=dtype,
        )
        if cfg.selector_rank > 0
        else None
    )

    return DFlashDrafter(
        cfg=cfg,
        ops=ops,
        dtype=dtype,
        embed=embed,
        lm_head=lm_head,
        fc=params['fc.weight'],
        hidden_norm=params['hidden_norm.weight'],
        layers=layers,
        norm=params['norm.weight'],
        selector=selector,
    )
