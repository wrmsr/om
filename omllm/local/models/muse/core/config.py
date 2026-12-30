import typing as ta

from omcore import dataclasses as dc

from ....core.config import ModelConfig
from ....spec.dflash.config import DFlashConfig


##


@dc.dataclass()
class MuseConfig(ModelConfig):
    """
    Configuration of a Muse Glimmer text decoder (`muse_glimmer` / `muse_glimmer_text`): dense GQA with repeating
    local sliding-window RoPE and global NoPE layers, sandwich centered RMSNorms, weightless QK RMSNorm with query
    scaling, output-gated attention, SwiGLU MLP, and scaled softcapped logits.
    """

    intermediate_size: int = 19968
    num_hidden_layers: int = 52
    num_attention_heads: int = 32
    num_key_value_heads: int = 2
    head_dim: int = 128

    layer_types: tuple[str, ...] = ()
    layer_rope_theta: tuple[float, ...] = ()
    sliding_window: int = 2048
    rope_theta: float = 500000.0

    rms_norm_eps: float = 1e-5
    post_norm_eps: float = 1e-8
    qk_scale_factor: float = 3.87
    output_multiplier: float = 0.19611613513818404
    final_logit_softcapping: float = 20.0

    max_position_embeddings: int = 1048576
    bos_id: int = 200000
    eos_ids: tuple[int, ...] = (200001, 200008)
    pad_id: int = 200018
    tie_word_embeddings: bool = False
    draft: DFlashConfig | None = None

    extra: dict[str, ta.Any] = dc.field(default_factory=dict)

    @property
    def num_layers(self) -> int:
        return self.num_hidden_layers

    @property
    def eos_id(self) -> int | None:
        return self.eos_ids[0] if self.eos_ids else None

    def is_local(self, layer_idx: int) -> bool:
        return self.layer_types[layer_idx] == 'sliding_attention'

    def uses_rope(self, layer_idx: int) -> bool:
        return bool(self.layer_rope_theta[layer_idx])

    def summary(self) -> str:
        n_local = sum(1 for lt in self.layer_types if lt == 'sliding_attention')
        n_full = self.num_hidden_layers - n_local
        return (
            f'MuseConfig(L={self.num_hidden_layers} [{n_local} swa-{self.sliding_window} + {n_full} global], '
            f'H={self.hidden_size}, I={self.intermediate_size}, '
            f'attn={self.num_attention_heads}/{self.num_key_value_heads}x{self.head_dim}, '
            f'V={self.vocab_size})'
        )


def _as_eos_tuple(v: ta.Any) -> tuple[int, ...]:
    if v is None:
        return ()
    if isinstance(v, (list, tuple)):
        return tuple(int(x) for x in v)
    return (int(v),)


def muse_config_from_hf(
        raw: ta.Mapping[str, ta.Any],
        *,
        generation_config: ta.Mapping[str, ta.Any] | None = None,
) -> MuseConfig:
    """Parse a Muse Glimmer HF `config.json` (nested `text_config` or flat `muse_glimmer_text`)."""

    tc = raw.get('text_config', raw)
    if not isinstance(tc, ta.Mapping):
        raise TypeError(f'expected mapping for text_config, got {type(tc).__name__}')

    act = tc.get('hidden_activation') or tc.get('hidden_act') or 'silu'
    if act != 'silu':
        raise ValueError(f'unsupported Muse Glimmer activation: {act!r}')
    if tc.get('attention_bias', False):
        raise ValueError('Muse Glimmer attention_bias=True is not supported')

    num_layers = int(tc['num_hidden_layers'])
    rope_params = tc.get('rope_parameters') or {}
    rope_type = rope_params.get('rope_type', 'default')
    if rope_type != 'default':
        raise ValueError(f'unsupported Muse Glimmer rope_type: {rope_type!r}')
    raw_theta = rope_params.get('rope_theta')
    if raw_theta is None:
        raw_theta = tc.get('rope_theta', 500000.0)
    rope_theta = float(raw_theta)

    raw_types = tc.get('layer_types')
    if raw_types is None:
        layer_types = tuple(
            'full_attention' if (i % 4 == 3) else 'sliding_attention'
            for i in range(num_layers)
        )
    else:
        layer_types = tuple(str(x) for x in raw_types)
    if len(layer_types) != num_layers:
        raise ValueError(f'layer_types has {len(layer_types)} entries for {num_layers} layers')
    bad_types = set(layer_types) - {'sliding_attention', 'full_attention'}
    if bad_types:
        raise ValueError(f'unsupported Muse Glimmer layer_types: {sorted(bad_types)}')

    raw_thetas = tc.get('layer_rope_theta')
    if raw_thetas is None:
        layer_rope_theta = tuple(
            rope_theta if lt == 'sliding_attention' else 0.0
            for lt in layer_types
        )
    else:
        layer_rope_theta = tuple(float(x) for x in raw_thetas)
    if len(layer_rope_theta) != num_layers:
        raise ValueError(f'layer_rope_theta has {len(layer_rope_theta)} entries for {num_layers} layers')
    nonzero_thetas = {t for t in layer_rope_theta if t != 0.0}
    if len(nonzero_thetas) > 1:
        raise ValueError(f'multiple nonzero layer_rope_theta values are not supported: {sorted(nonzero_thetas)}')
    if nonzero_thetas:
        rope_theta = next(iter(nonzero_thetas))

    eos_ids = _as_eos_tuple((generation_config or {}).get('eos_token_id'))
    if not eos_ids:
        eos_ids = _as_eos_tuple(tc.get('eos_token_id'))

    return MuseConfig(
        vocab_size=int(tc['vocab_size']),
        hidden_size=int(tc['hidden_size']),
        intermediate_size=int(tc['intermediate_size']),
        num_hidden_layers=num_layers,
        num_attention_heads=int(tc['num_attention_heads']),
        num_key_value_heads=int(tc['num_key_value_heads']),
        head_dim=int(tc.get('head_dim', int(tc['hidden_size']) // int(tc['num_attention_heads']))),
        layer_types=layer_types,
        layer_rope_theta=layer_rope_theta,
        sliding_window=int(tc.get('sliding_window', 2048)),
        rope_theta=rope_theta,
        rms_norm_eps=float(tc.get('rms_norm_eps', 1e-5)),
        post_norm_eps=float(tc.get('post_norm_eps', 1e-8)),
        qk_scale_factor=float(tc.get('qk_scale_factor', 3.87)),
        output_multiplier=float(tc.get('output_multiplier', 0.19611613513818404)),
        final_logit_softcapping=float(tc.get('final_logit_softcapping', 20.0)),
        max_position_embeddings=int(tc.get('max_position_embeddings', 1048576)),
        bos_id=int(tc.get('bos_token_id', 200000)),
        eos_ids=eos_ids,
        pad_id=int(tc.get('pad_token_id', 200018)),
        tie_word_embeddings=bool(tc.get('tie_word_embeddings', False)),
    )
