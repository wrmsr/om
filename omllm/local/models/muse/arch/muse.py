"""
Muse Glimmer architecture (`muse_glimmer` / `muse_glimmer_text`): dense GQA decoder with 3:1 local sliding-window RoPE
and global NoPE layers, sandwich centered RMSNorms, weightless normed embeddings, weightless scaled QK-norm,
output-gated attention, SwiGLU MLP, and scaled softcapped output head.
"""
import typing as ta

from ....arch.base import Architecture
from ....core.block import Block
from ....core.block import block_params
from ....core.draftheads import DraftHead
from ....core.heads import SoftcappedOutputHead
from ....core.mixing import Layer
from ....core.model import Qwen35
from ....core.positions import RopeStepPositions
from ....core.readouts import Readout
from ....core.readouts import TapReadout
from ....load.pipeline import LoadReport
from ....load.pipeline import ParamLoader
from ....load.pipeline import open_param_cache
from ....load.plan import LayoutRules
from ....load.recipe import LoadRecipe
from ....load.weights import TensorSource
from ....ops.base import Ops
from ....ops.base import Weight
from ....spec.dflash.load import DFLASH_DRAFT_PREFIX
from ....spec.dflash.load import DFLASH_LAYOUT
from ....spec.dflash.load import build_dflash
from ....spec.dflash.load import dflash_param_names
from ..core.attention import MuseAttention
from ..core.config import MuseConfig
from ..core.mlp import MuseMLP
from ..core.residual import NormedPlainResidual
from ..core.residual import SandwichConnection


##


MUSE_LAYOUT = LayoutRules(
    fusions=(
        (
            'self_attn.qkvg_proj.weight',
            (
                'self_attn.q_proj.weight',
                'self_attn.k_proj.weight',
                'self_attn.v_proj.weight',
                'self_attn.gate_proj.weight',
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
        'layernorm.weight',
        'norm.weight',
    ),
    no_quant=(
        'layernorm',
    ),
)


def muse_param_names(cfg: MuseConfig) -> list[str]:
    names = ['embed_tokens.weight', 'norm.weight']
    if not cfg.tie_word_embeddings:
        names.append('lm_head.weight')
    for i in range(cfg.num_hidden_layers):
        q = f'layers.{i}.'
        names += [
            q + 'input_layernorm.weight',
            q + 'post_attention_layernorm.weight',
            q + 'pre_feedforward_layernorm.weight',
            q + 'post_feedforward_layernorm.weight',
            q + 'self_attn.q_proj.weight',
            q + 'self_attn.k_proj.weight',
            q + 'self_attn.v_proj.weight',
            q + 'self_attn.gate_proj.weight',
            q + 'self_attn.o_proj.weight',
            q + 'mlp.gate_proj.weight',
            q + 'mlp.up_proj.weight',
            q + 'mlp.down_proj.weight',
        ]
    return names


class MuseArchitecture(Architecture):
    @property
    def layout(self) -> LayoutRules:
        return MUSE_LAYOUT

    def param_names(self, cfg: MuseConfig) -> list[str]:
        return muse_param_names(cfg)

    def draft_param_names(self, cfg: MuseConfig) -> list[str]:
        if cfg.draft is None:
            return []
        return [DFLASH_DRAFT_PREFIX + n for n in dflash_param_names(cfg.draft)]

    def build(
            self,
            cfg: MuseConfig,
            params: ta.Mapping[str, Weight],
            ops: Ops,
            dtype: ta.Any,
            *,
            stage_ops: ta.Sequence[Ops] | None = None,
    ) -> Qwen35:
        blocks: list[Layer] = []
        for i in range(cfg.num_hidden_layers):
            q = f'layers.{i}.'
            l_ops = stage_ops[i] if stage_ops is not None else ops
            attn_p = block_params(params, q + 'self_attn.')
            mlp_p = block_params(params, q + 'mlp.')

            mixer = MuseAttention(
                cfg,
                attn_p,
                window=cfg.sliding_window if cfg.is_local(i) else None,
                use_rope=cfg.uses_rope(i),
                in_place=l_ops.kv_in_place,
            )
            ffn = MuseMLP(mlp_p, cfg.intermediate_size)
            blocks.append(Block(
                index=i,
                mixer=mixer,
                ffn=ffn,
                mixer_conn=SandwichConnection(
                    pre_norm=params[q + 'input_layernorm.weight'],
                    pre_eps=cfg.rms_norm_eps,
                    post_norm=params[q + 'post_attention_layernorm.weight'],
                    post_eps=cfg.post_norm_eps,
                ),
                ffn_conn=SandwichConnection(
                    pre_norm=params[q + 'pre_feedforward_layernorm.weight'],
                    pre_eps=cfg.rms_norm_eps,
                    post_norm=params[q + 'post_feedforward_layernorm.weight'],
                    post_eps=cfg.post_norm_eps,
                ),
            ))

        embed = params['embed_tokens.weight']
        lm_head = params.get('lm_head.weight', embed)
        tail_ops = stage_ops[-1] if stage_ops is not None else ops

        draft: DraftHead | None = None
        readout: Readout | None = None
        dp = DFLASH_DRAFT_PREFIX
        if cfg.draft is not None and dp + 'fc.weight' in params:
            dcfg = cfg.draft
            if dcfg.hidden_size != cfg.hidden_size:
                raise ValueError(f'DFlash drafter hidden_size {dcfg.hidden_size} != target {cfg.hidden_size}')
            tap_indices = [t + 1 for t in dcfg.target_layer_ids]
            if any(not (0 <= idx < cfg.num_hidden_layers) for idx in tap_indices):
                raise ValueError(f'DFlash target_layer_ids {dcfg.target_layer_ids} out of range for {cfg.num_hidden_layers} layers')  # noqa: E501
            readout = TapReadout(tap_indices)
            draft = build_dflash(
                dcfg,
                {n[len(dp):]: w for n, w in params.items() if n.startswith(dp)},
                ops,
                dtype,
                embed=embed,
                lm_head=lm_head,
            )

        return Qwen35(
            cfg=cfg,
            ops=ops,
            dtype=dtype,
            embed=embed,
            lm_head=lm_head,
            blocks=blocks,
            residual=NormedPlainResidual(
                norm=params['norm.weight'],
                eps=cfg.rms_norm_eps,
                embed_eps=cfg.rms_norm_eps,
            ),
            positions=RopeStepPositions(
                rope_dim=cfg.head_dim,
                rope_theta=cfg.rope_theta,
            ),
            head=SoftcappedOutputHead(
                lm_head,
                cfg.final_logit_softcapping,
                scale=cfg.output_multiplier,
            ),
            readout=readout,
            mtp=draft,
            nbytes=sum(ops.nbytes(p) for p in params.values()),
            stage_ops=stage_ops,
            tail_ops=tail_ops,
        )

    def load(
            self,
            src: TensorSource,
            ops: Ops,
            *,
            recipe: LoadRecipe,
            dtype: str = 'bf16',
            mtp: bool = False,
            cache_dir: str | None = None,
            on_progress: ta.Callable[[int, int], None] | None = None,
    ) -> tuple[Qwen35, LoadReport]:
        cfg = src.config
        if not isinstance(cfg, MuseConfig):
            raise TypeError(cfg)

        stage_ops = ops.stage_ops(cfg.num_hidden_layers)
        if mtp and stage_ops is not None:
            raise ValueError('Muse Glimmer DFlash-2 draft loading is only supported on a single device')
        ops_for: ta.Callable[[str], Ops] | None = None
        if stage_ops is not None:
            tail_ops = stage_ops[-1]

            def _ops_for(name: str) -> Ops:
                if name.startswith('layers.'):
                    return stage_ops[int(name.split('.', 2)[1])]
                if name.startswith('embed_tokens.'):
                    return ops
                return tail_ops

            ops_for = _ops_for

        cache = open_param_cache(cache_dir, src, recipe) if cache_dir is not None else None
        loader = ParamLoader(
            src,
            ops,
            recipe=recipe,
            layout=self.layout,
            dtype=dtype,
            cache=cache,
            ops_for=ops_for,
        )
        specs = loader.plan(
            self.param_names(cfg),
            optional=['lm_head.weight'] if cfg.tie_word_embeddings else (),
        )
        if mtp:
            draft_names = self.draft_param_names(cfg)
            if not draft_names or not all(src.has(n) for n in draft_names):
                raise ValueError(
                    'no DFlash assistant found for this Muse Glimmer checkpoint: place the companion '
                    '*-assistant directory beside the model directory (or under <model>/assistant)',
                )
            draft_loader = ParamLoader(
                src,
                ops,
                recipe=recipe,
                layout=DFLASH_LAYOUT,
                dtype=dtype,
                cache=cache,
                ops_for=ops_for,
            )
            specs += draft_loader.plan(draft_names)
        params = loader.materialize(specs, on_progress=on_progress)
        model = self.build(cfg, params, ops, ops.dtype(dtype), stage_ops=stage_ops)
        return model, loader.report()
