"""
Qwen3.8-Flash-Next (`qwen4_exp`; FLASHNEXT.md): every layer a mixer (Gated DeltaNet, or gated attention with QSA)
and a mixture of experts, both meeting a four-branch gated residual stream, and the n-gram layer on its layers. Built
from the same parts as Qwen3.5 where they are the same (models/qwen/core/deltanet.py, models/qwen/core/attention.py,
models/qwen/core/mlp.py) and its own where not (models/qwen/core/gatedresidual.py, models/qwen/core/moe.py,
models/qwen/core/qsa.py, models/qwen/core/ple.py). The MTP head is not in the reference implementation and is not built.
"""
import typing as ta

from ....core.block import Block
from ....core.block import block_params
from ....core.mixing import Mixer
from ....core.model import Qwen35
from ....core.positions import RopeStepPositions
from ....load.plan import LayoutRules
from ....ops.base import Ops
from ....ops.base import Weight
from ..core.config import Qwen4ExpConfig
from ..core.config import Qwen35Config
from ..core.deltanet import GatedDeltaNet
from ..core.gatedresidual import GatedResidualConnection
from ..core.gatedresidual import GatedResidualStream
from ..core.mlp import MLP
from ..core.moe import MoE
from ..core.ple import NGramLayerEmbedding
from ..core.qsa import IndexedAttention
from ..load.layouts import FUSIONS
from ..load.layouts import KEEP_F32
from ..load.layouts import NO_QUANT
from .qwen35 import Qwen35Architecture


##


QWEN4EXP_LAYOUT = LayoutRules(
    fusions=(
        *FUSIONS,  # the attention and DeltaNet fusions apply as they are; no expert name matches the dense MLP's
        (
            'mlp.shared_expert.gate_up_proj.weight',
            ('mlp.shared_expert.gate_proj.weight', 'mlp.shared_expert.up_proj.weight'),
            None,
        ),
    ),
    keep_f32=KEEP_F32,
    # the n-gram table is gathered by row (FLASHNEXT.md phase 5); the router stays at compute precision. (Experts are
    # quantized one by one and stacked by Ops.expert_weights: the loader stacking them per layer is still to come.)
    no_quant=(*NO_QUANT, 'ngram_embedding', 'mlp.gate.weight', 'shared_expert_gate'),
)


def qwen4exp_param_names(cfg: Qwen4ExpConfig, *, stacked_experts: bool = False) -> list[str]:
    def connection(prefix: str, inject: bool = True) -> list[str]:
        names = [prefix + n + '.weight' for n in ('hc_norm', 'input_mix_weight_down', 'input_mix_weight_up')]
        return [*names, prefix + 'block_inject_weight.weight'] if inject else names

    names = ['embed_tokens.weight', *connection('hyper_connection_mixer.', inject=False)]
    for i, kind in enumerate(cfg.layer_types):
        q = f'layers.{i}.'
        names += connection(q + 'attn_hyper_connection.') + connection(q + 'mlp_hyper_connection.')
        if kind == 'linear':
            names += [
                q + f'linear_attn.{n}.weight'
                for n in ('in_proj_qkv', 'in_proj_z', 'in_proj_a', 'in_proj_b', 'conv1d', 'norm', 'out_proj')
            ]
            names += [q + 'linear_attn.A', q + 'linear_attn.dt_bias']
        else:
            names += [
                q + f'self_attn.{n}.weight'
                for n in ('q_proj', 'k_proj', 'v_proj', 'o_proj', 'q_norm', 'k_norm')
            ]
            names += [
                q + f'self_attn.indexer.{n}.weight'
                for n in ('index_qk_proj', 'q_layernorm', 'k_layernorm')
            ]
        names += [
            q + 'mlp.gate.weight',
            q + 'mlp.shared_expert_gate.weight',
            *(q + f'mlp.shared_expert.{n}.weight' for n in ('gate_proj', 'up_proj', 'down_proj')),
        ]
        if stacked_experts:
            names += [q + 'mlp.experts.gate_up', q + 'mlp.experts.down']
        else:
            names += [
                q + f'mlp.experts.{e}.{n}.weight'
                for e in range(cfg.num_experts)
                for n in ('gate_proj', 'up_proj', 'down_proj')
            ]
        if i in cfg.ple_layers:
            names += [
                q + f'ple.{n}.weight'
                for n in ('conv1d', 'key_proj', 'value_proj', 'norm_conv', 'norm_key', 'norm_query')
            ]
            names += [q + 'ple.ple_embedding.ngram_embedding.weight']
    return names


class Qwen4ExpArchitecture(Qwen35Architecture):
    @property
    def layout(self) -> LayoutRules:
        return QWEN4EXP_LAYOUT

    def param_names(self, cfg: Qwen35Config) -> list[str]:
        return qwen4exp_param_names(ta.cast(Qwen4ExpConfig, cfg))

    def load(
            self,
            src,
            ops: Ops,
            *,
            recipe,
            dtype: str = 'bf16',
            mtp: bool = False,
            cache_dir: str | None = None,
            on_progress: ta.Callable[[int, int], None] | None = None,
    ):
        from ....load.pipeline import ParamLoader
        from ....load.pipeline import open_param_cache

        if mtp:
            raise ValueError(
                'the qwen4_exp draft head is not in the reference implementation; no MTP for this model yet',
            )

        cfg = ta.cast(Qwen4ExpConfig, src.config)
        stacked = src.has('layers.0.mlp.experts.gate_up') and src.has('layers.0.mlp.experts.down')
        stage_ops = ops.stage_ops(cfg.num_layers)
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

        cache = open_param_cache(cache_dir, src, recipe) if cache_dir else None
        loader = ParamLoader(src, ops, recipe=recipe, layout=self.layout, dtype=dtype, cache=cache, ops_for=ops_for)
        specs = loader.plan(
            qwen4exp_param_names(cfg, stacked_experts=stacked),
            optional=['lm_head.weight'],
        )
        params = loader.materialize(specs, on_progress=on_progress)
        model = self.build(cfg, params, ops, ops.dtype(dtype), stage_ops=stage_ops)
        return model, loader.report()

    def draft_param_names(self, cfg: Qwen35Config) -> list[str]:
        raise ValueError('the qwen4_exp draft head is not in the reference implementation; no MTP for this model yet')

    # construction

    def _gated_connection(
            self,
            cfg: Qwen4ExpConfig,
            params: ta.Mapping[str, Weight],
            ops: Ops,
            prefix: str,
            inject: bool = True,
    ) -> GatedResidualConnection:
        return GatedResidualConnection(
            hc=cfg.hc_count,
            hidden=cfg.hidden_size,
            norm=ops.reshape(params[prefix + 'hc_norm.weight'], (cfg.hc_count, cfg.hidden_size)),
            down=params[prefix + 'input_mix_weight_down.weight'],
            up=params[prefix + 'input_mix_weight_up.weight'],
            inject=params[prefix + 'block_inject_weight.weight'] if inject else None,
            eps=cfg.rms_eps,
        )

    def _moe(self, cfg: Qwen4ExpConfig, params: ta.Mapping[str, Weight], ops: Ops, prefix: str) -> MoE:
        if prefix + 'experts.gate_up' in params and prefix + 'experts.down' in params:
            gate_up = params[prefix + 'experts.gate_up']
            down = params[prefix + 'experts.down']
        else:
            def expert(e: int, n: str) -> ta.Any:
                return params[f'{prefix}experts.{e}.{n}.weight']

            experts = range(cfg.num_experts)
            gate_up = ops.expert_weights([[expert(e, 'gate_proj'), expert(e, 'up_proj')] for e in experts])
            down = ops.expert_weights([[expert(e, 'down_proj')] for e in experts])

        return MoE(
            router=params[prefix + 'gate.weight'],
            gate_up=gate_up,
            down=down,
            intermediate=cfg.moe_intermediate_size,
            shared=MLP(block_params(params, prefix + 'shared_expert.')),
            shared_gate=params[prefix + 'shared_expert_gate.weight'],
            top_k=cfg.num_experts_per_tok,
            norm_topk=cfg.norm_topk_prob,
        )

    def _mixer_of(self, cfg: Qwen4ExpConfig, kind: str, params: ta.Mapping[str, Weight], q: str) -> Mixer:
        if kind == 'linear':
            return GatedDeltaNet(cfg, block_params(params, q + 'linear_attn.'))
        if kind == 'indexed':
            return IndexedAttention(
                cfg,
                block_params(params, q + 'self_attn.'),
                block_params(params, q + 'self_attn.indexer.'),
            )
        raise ValueError(f'unknown layer type {kind!r}')

    def build(
            self,
            cfg: Qwen35Config,
            params: ta.Mapping[str, Weight],
            ops: Ops,
            dtype: ta.Any,
            *,
            stage_ops: ta.Sequence[Ops] | None = None,
    ) -> Qwen35:
        c = ta.cast(Qwen4ExpConfig, cfg)
        tail_ops = stage_ops[-1] if stage_ops is not None else ops

        blocks = []
        for i, kind in enumerate(c.layer_types):
            l_ops = stage_ops[i] if stage_ops is not None else ops
            q = f'layers.{i}.'
            ple = None
            if i in c.ple_layers:
                p = dict(block_params(params, q + 'ple.'))
                for n in ('norm_key', 'norm_query', 'norm_conv'):
                    p[n] = l_ops.reshape(p[n], (c.hc_count, c.hidden_size))
                ple = NGramLayerEmbedding(c, c.ple_layers.index(i), p)
            blocks.append(Block(
                index=i,
                mixer=self._mixer_of(c, kind, params, q),
                ffn=self._moe(c, params, l_ops, q + 'mlp.'),
                mixer_conn=self._gated_connection(c, params, l_ops, q + 'attn_hyper_connection.'),
                ffn_conn=self._gated_connection(c, params, l_ops, q + 'mlp_hyper_connection.'),
                embedding=ple,
            ))

        embed = params['embed_tokens.weight']
        lm_head = params.get('lm_head.weight')
        if lm_head is None:
            lm_head = tail_ops.transfer(embed) if tail_ops is not ops else embed
        return Qwen35(
            cfg=c,
            ops=ops,
            dtype=dtype,
            embed=embed,
            lm_head=lm_head,
            blocks=blocks,
            residual=GatedResidualStream(
                self._gated_connection(c, params, tail_ops, 'hyper_connection_mixer.', inject=False),
            ),
            positions=RopeStepPositions(rope_dim=c.rope_dim, rope_theta=c.rope_theta),
            nbytes=sum(ops.nbytes(p) for p in params.values()),
            stage_ops=stage_ops,
            tail_ops=tail_ops if stage_ops is not None else None,
        )
