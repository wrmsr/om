# ruff: noqa: N803 N806
"""
Mistral 5 / NemoChonk native checkpoints (`params.json` + `tekken.json` + `consolidated*.safetensors`): reads the
text decoder (and optional MTP draft head) into canonical parameters, skipping the vision tower and per-block
`.qscale_weight` metadata, and packing each MoE layer's per-expert MXFP4 `w1`/`w2` tensors into stacked
`MicroscaledWeight('mxfp4', ...)` stacks (`layers.{i}.experts.w1`, `layers.{i}.experts.w2`).
"""
import concurrent.futures
import json
import os.path
import typing as ta

from omcore import lang

from ....load.weights import SafetensorsFile
from ....load.weights import TensorSource
from ....ops.microscaled import MicroscaledWeight
from ..core.config import Mistral5Config
from ..core.config import mistral5_config_from_params


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


##


MISTRAL5_HF_MODEL_TYPES = ('mistral5', 'nemochonk', 'mistral5_text')

_VISION_PREFIXES = (
    'vision_encoder.',
    'patch_merger.',
    'pre_mm_projector_norm.',
    'vision_language_adapter.',
)


def _is_vision_tensor(raw: str) -> bool:
    return raw.startswith(_VISION_PREFIXES)


def _canon_name(raw: str) -> str | None:
    if _is_vision_tensor(raw):
        return None
    if raw.endswith('.qscale_weight'):
        return None
    if raw == 'tok_embeddings.weight':
        return 'embed_tokens.weight'
    if raw == 'output.weight':
        return 'lm_head.weight'
    if raw in ('norm.weight', 'wide_residual_readout.read_logit'):
        return raw
    if raw.startswith(('mtp_layers.', 'mtp_linear.', 'mtp_norm')):
        if '.experts.' in raw:
            return None
        return raw
    if raw.startswith('layers.'):
        if '.experts.' in raw:
            return None
        # Collapse Mistral's `layers.{i}.ffn.ffn.{w1,w2}.weight` to `layers.{i}.ffn.{w1,w2}.weight`.
        if '.ffn.ffn.' in raw:
            return raw.replace('.ffn.ffn.', '.ffn.', 1)
        return raw
    return None


class Mistral5Source(TensorSource):
    """Reads a Mistral 5 / NemoChonk checkpoint directory (`params.json`, `tekken.json`, consolidated safetensors)."""

    config: Mistral5Config

    def __init__(self, path: str) -> None:
        super().__init__()

        self.path = path = os.path.expanduser(str(path))
        with open(os.path.join(path, 'params.json')) as f:
            self.raw_params = json.load(f)

        self.config = mistral5_config_from_params(self.raw_params)
        self.config.extra['format'] = 'mistral'

        tekken_path = os.path.join(path, 'tekken.json')
        if not os.path.exists(tekken_path):
            raise FileNotFoundError(f'{tekken_path}: missing Tekken tokenizer file')
        self.tokenizer_spec = {
            'kind': 'tekken',
            'tekken_path': tekken_path,
            'bos_id': self.config.bos_id,
            'eos_id': self.config.eos_id,
        }

        self._files: dict[str, SafetensorsFile] = {}
        for fn in self._text_shards():
            fp = os.path.join(path, fn)
            if not os.path.exists(fp):
                raise FileNotFoundError(f'{fp}: missing text weight shard')
            st = SafetensorsFile(fp)
            for raw in st.names():
                self._files[raw] = st
        if not self._files:
            raise FileNotFoundError(f'{path}: no *.safetensors')

        self._canon_to_raw: dict[str, str] = {}
        for raw in self._files:
            canon = _canon_name(raw)
            if canon is not None:
                self._canon_to_raw[canon] = raw

        # Discover stacked routed expert groups (`layers.{i}.experts.{w1,w2}` and `mtp_layers.0.experts.{w1,w2}`).
        self._mxfp4_experts: dict[str, tuple[str, str]] = {}  # canon -> (prefix 'layers.5.experts.', 'w1' | 'w2')
        self._dense_experts: dict[str, tuple[str, str]] = {}
        prefixes = [
            f'layers.{i}.experts.'
            for i in self.config.active_layer_indices()
            if self.config.has_shortcut_moe(i)
        ]
        if self.config.mtp is not None and self.config.mtp.is_moe:
            prefixes.extend(f'mtp_layers.{m}.experts.' for m in range(self.config.mtp.num_layers))

        for pref in prefixes:
            for which in ('w1', 'w2'):
                w0 = f'{pref}0.{which}.weight'
                if w0 not in self._files:
                    continue
                s0 = f'{pref}0.{which}.weight_scale'
                canon = f'{pref}{which}'
                if s0 in self._files and self._files[w0].dtype(w0) == 'U8' and self._files[s0].dtype(s0) == 'U8':
                    self._mxfp4_experts[canon] = (pref, which)
                else:
                    self._dense_experts[canon] = (pref, which)

    def _text_shards(self) -> list[str]:
        for idx_name in ('consolidated.safetensors.index.json', 'model.safetensors.index.json'):
            index = os.path.join(self.path, idx_name)
            if os.path.exists(index):
                with open(index) as f:
                    wm: dict[str, str] = json.load(f)['weight_map']
                return sorted({fn for k, fn in wm.items() if not _is_vision_tensor(k)})
        return sorted(fn for fn in os.listdir(self.path) if fn.endswith('.safetensors'))

    def names(self) -> list[str]:
        return [
            *self._canon_to_raw,
            *self._mxfp4_experts,
            *self._dense_experts,
        ]

    def has(self, name: str) -> bool:
        return (
            name in self._canon_to_raw or
            name in self._mxfp4_experts or
            name in self._dense_experts
        )

    def shape(self, name: str) -> tuple[int, ...] | None:
        if name in self._mxfp4_experts:
            pref, which = self._mxfp4_experts[name]
            w0 = f'{pref}0.{which}.weight'
            n, half_k = self._files[w0].shape(w0)
            return (self.config.num_experts, int(n), int(half_k) * 2)
        if name in self._dense_experts:
            pref, which = self._dense_experts[name]
            w0 = f'{pref}0.{which}.weight'
            n, k = self._files[w0].shape(w0)
            return (self.config.num_experts, int(n), int(k))
        raw = self._canon_to_raw.get(name)
        if raw is None:
            return None
        return self._files[raw].shape(raw)

    def get_microscaled(self, name: str) -> MicroscaledWeight | None:
        spec = self._mxfp4_experts.get(name)
        if spec is None:
            return None
        pref, which = spec
        E = self.config.num_experts
        w0 = f'{pref}0.{which}.weight'
        s0 = f'{pref}0.{which}.weight_scale'
        c0 = self._files[w0].raw(w0)
        sc0 = self._files[s0].raw(s0)
        n, half_k = int(c0.shape[0]), int(c0.shape[1])
        nb = int(sc0.shape[1])

        codes = np.empty((E, n, half_k), dtype=np.uint8)
        scales = np.empty((E, n, nb), dtype=np.uint8)

        def _load_one(e: int) -> None:
            wk = f'{pref}{e}.{which}.weight'
            sk = f'{pref}{e}.{which}.weight_scale'
            codes[e] = self._files[wk].raw(wk)
            scales[e] = self._files[sk].raw(sk)

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, E))) as pool:
            list(pool.map(_load_one, range(E)))

        return MicroscaledWeight('mxfp4', codes, scales, None, (E, n, half_k * 2))

    def get(self, name: str) -> np.ndarray:
        if name in self._mxfp4_experts:
            mw = self.get_microscaled(name)
            if mw is None:
                raise KeyError(name)
            return mw.dequantize()
        if name in self._dense_experts:
            pref, which = self._dense_experts[name]
            E = self.config.num_experts
            w0 = f'{pref}0.{which}.weight'
            a0 = self._files[w0].get(w0)
            out = np.empty((E, *a0.shape), dtype=np.float32)
            out[0] = a0
            for e in range(1, E):
                wk = f'{pref}{e}.{which}.weight'
                out[e] = self._files[wk].get(wk)
            return out
        raw = self._canon_to_raw[name]
        return np.ascontiguousarray(self._files[raw].get(raw), dtype=np.float32)
