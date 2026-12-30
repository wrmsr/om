# ruff: noqa: N803 N806
"""
Muse Glimmer Hugging Face checkpoints (`muse_glimmer` / `muse_glimmer_text`): reads both full-precision BF16/F32
checkpoints and ModelOpt 2-D NVFP4 checkpoints (`weight` U8 + `weight_scale` F8_E4M3 + `weight_scale_2` F32 scalar)
into canonical text-decoder parameters, skipping the vision tower (`model.vision*`) cleanly (including when a shard
holding only vision tensors is absent from disk).

Canonical parameter names drop the `model.language_model.` (or `model.`) prefix and store effective RMSNorm weights:
the four per-layer sandwich norms (`input_layernorm`, `post_attention_layernorm`, `pre_feedforward_layernorm`,
`post_feedforward_layernorm`) are zero-centered in HF checkpoints and receive `+ 1.0` here, while the final
`norm.weight` is non-centered and kept as stored.
"""
import json
import os.path
import typing as ta

from omcore import lang

from ....load.weights import SafetensorsFile
from ....load.weights import TensorSource
from ....ops.microscaled import MicroscaledMatrix
from ....spec.dflash.load import DFLASH_DRAFT_PREFIX
from ....spec.dflash.load import DFlashDraftFiles
from ....spec.dflash.load import discover_dflash_dir
from ....tokenizer import PRE_REGEX
from ..core.config import MuseConfig
from ..core.config import muse_config_from_hf


if ta.TYPE_CHECKING:
    import numpy as np
else:
    np = lang.proxy_import('numpy')


##


MUSE_PRETOKENIZER = 'inkling2'  # o200k-style split regex shared with tokenizer.json

MUSE_HF_MODEL_TYPES = ('muse_glimmer', 'muse_glimmer_text')

_CENTERED_NORM_SUFFIXES = (
    '.input_layernorm.weight',
    '.post_attention_layernorm.weight',
    '.pre_feedforward_layernorm.weight',
    '.post_feedforward_layernorm.weight',
)

_VISION_PREFIXES = (
    'model.vision_tower.',
    'model.vision_adapter.',
    'model.vision_projection.',
    'vision_tower.',
    'vision_adapter.',
    'vision_projection.',
)


def _is_vision_tensor(raw: str) -> bool:
    return raw.startswith(_VISION_PREFIXES)


def _strip_text_prefix(raw: str) -> str | None:
    if raw == 'lm_head.weight':
        return 'lm_head.weight'
    if raw.startswith('model.language_model.'):
        return raw[len('model.language_model.'):]
    if raw.startswith('language_model.'):
        return raw[len('language_model.'):]
    if raw.startswith('model.'):
        return raw[len('model.'):]
    return None


class MuseHFSource(TensorSource):
    config: MuseConfig

    def __init__(self, path: str, *, draft_path: str | None = None) -> None:
        super().__init__()

        self.path = path = os.path.expanduser(str(path))

        with open(os.path.join(path, 'config.json')) as f:
            self.hf_config = json.load(f)

        gen_cfg: dict[str, ta.Any] | None = None
        gp = os.path.join(path, 'generation_config.json')
        if os.path.exists(gp):
            with open(gp) as f:
                gen_cfg = json.load(f)

        self.config = muse_config_from_hf(self.hf_config, generation_config=gen_cfg)
        self.config.extra['format'] = 'hf'

        self._draft: DFlashDraftFiles | None = None
        d_dir = discover_dflash_dir(path, explicit=draft_path)
        if d_dir is not None:
            self._draft = DFlashDraftFiles(d_dir, prefix=DFLASH_DRAFT_PREFIX)
            self.config.draft = self._draft.config

        self.tokenizer_spec = self._build_tokenizer_spec()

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
            if _is_vision_tensor(raw):
                continue
            if raw.endswith(('_scale', '_scale_2', '.input_scale', '.k_scale', '.v_scale')):
                continue
            if 'rotary_emb.' in raw:
                continue
            canon = _strip_text_prefix(raw)
            if canon is not None:
                self._canon_to_raw[canon] = raw

    def _text_shards(self) -> list[str]:
        index = os.path.join(self.path, 'model.safetensors.index.json')
        if os.path.exists(index):
            with open(index) as f:
                wm: dict[str, str] = json.load(f)['weight_map']
            return sorted({fn for k, fn in wm.items() if not _is_vision_tensor(k)})
        return sorted(
            fn for fn in os.listdir(self.path)
            if fn.endswith('.safetensors') and not fn.startswith(('mtp', 'dflash'))
        )

    def _build_tokenizer_spec(self) -> dict[str, ta.Any]:
        def load_json(fn: str) -> ta.Any:
            fp = os.path.join(self.path, fn)
            if not os.path.exists(fp):
                return None
            with open(fp) as f:
                return json.load(f)

        tj = load_json('tokenizer.json')
        if tj is not None:
            pats = [
                p.get('pattern', {}).get('Regex')
                for p in ((tj.get('pre_tokenizer') or {}).get('pretokenizers') or [])
            ]
            pats = [p for p in pats if p]
            if pats and pats != [PRE_REGEX[MUSE_PRETOKENIZER]]:
                raise ValueError('tokenizer.json has a pre-tokenizer pattern other than the Muse Glimmer one')

        template: str | None = None
        tp = os.path.join(self.path, 'chat_template.jinja')
        if os.path.exists(tp):
            with open(tp) as f:
                template = f.read()

        return {
            'kind': 'hf',
            'tokenizer_json': tj,
            'tokenizer_config': load_json('tokenizer_config.json'),
            'eos_id': self.config.eos_id,
            'pre': MUSE_PRETOKENIZER,
            'chat_template': template,
        }

    def names(self) -> list[str]:
        if self._draft is None:
            return list(self._canon_to_raw)
        return [*self._canon_to_raw, *self._draft.names()]

    def has(self, name: str) -> bool:
        if self._draft is not None and self._draft.has(name):
            return True
        return name in self._canon_to_raw

    def _is_nvfp4(self, raw: str) -> bool:
        st = self._files[raw]
        scale_key = raw + '_scale'
        scale2_key = raw + '_scale_2'
        if scale_key not in self._files:
            if st.dtype(raw) == 'U8':
                raise ValueError(f'{raw}: stored as U8 without {scale_key}')
            return False
        if scale2_key not in self._files:
            raise ValueError(f'{raw}: stored with {scale_key} but missing {scale2_key}')
        dts = (st.dtype(raw), self._files[scale_key].dtype(scale_key))
        if dts != ('U8', 'F8_E4M3'):
            raise ValueError(f'{raw}: unsupported microscaled storage {dts}')
        return True

    def shape(self, name: str) -> tuple[int, ...] | None:
        if self._draft is not None and self._draft.has(name):
            return self._draft.shape(name)
        raw = self._canon_to_raw.get(name)
        if raw is None:
            return None
        sh = self._files[raw].shape(raw)
        if self._is_nvfp4(raw) and len(sh) == 2:
            return (sh[0], sh[1] * 2)
        return sh

    def get_microscaled_matrix(self, name: str) -> MicroscaledMatrix | None:
        if self._draft is not None and self._draft.has(name):
            return self._draft.get_microscaled_matrix(name)
        raw = self._canon_to_raw[name]
        if not self._is_nvfp4(raw):
            return None
        codes = self._files[raw].raw(raw)
        scales = self._files[raw + '_scale'].raw(raw + '_scale')
        outer = np.asarray(self._files[raw + '_scale_2'].get(raw + '_scale_2'), dtype=np.float32).reshape(1)
        N, half_K = int(codes.shape[0]), int(codes.shape[1])
        return MicroscaledMatrix('nvfp4', codes, scales, outer, (N, half_K * 2))

    def get(self, name: str) -> np.ndarray:
        if self._draft is not None and self._draft.has(name):
            return self._draft.get(name)
        mm = self.get_microscaled_matrix(name)
        if mm is not None:
            return mm.dequantize()
        raw = self._canon_to_raw[name]
        arr = np.ascontiguousarray(self._files[raw].get(raw), dtype=np.float32)
        if name.endswith(_CENTERED_NORM_SUFFIXES):
            arr = arr + 1.0
        return arr
