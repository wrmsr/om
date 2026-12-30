# ruff: noqa: N803 N806 N812
"""
Mistral 5 / NemoChonk architecture (`Mistral5Architecture`): 72-sublayer hybrid decoder combining Gated DeltaProduct
(`M`), DeepSeek-style Sparse NoPE MQA (`*`), dense clamped Squared-ReLU FFNs (`-`), and Shortcut Latent MXFP4 MoE
(`E`, paired with its preceding mixer), over a 3-stream discounted wide residual.

Projection fusions (`MISTRAL5_LAYOUT`) collapse each GDP layer's 6 input projections into 2 (`wqkv` and `w_abg`) and
its 3 causal conv1d weights into 1 (`qkv_conv1d`), and collapse each DSA layer's Q/K/V projections into 1 (`wqkv`).
"""
import typing as ta

from ....arch.base import Architecture
from ....core.mixing import Layer
from ....core.mixing import Mixer
from ....core.model import Qwen35
from ....core.positions import PlainStepPositions
from ....core.shortconv import FeedForwardMixer
from ....core.sublayers import SublayerBlock
from ....load.pipeline import LoadReport
from ....load.pipeline import ParamLoader
from ....load.pipeline import open_param_cache
from ....load.plan import LayoutRules
from ....load.recipe import LoadRecipe
from ....load.weights import TensorSource
from ....ops.base import Ops
from ....ops.base import Weight
from ..core.config import Mistral5Config
from ..core.dsa import DsaAttention
from ..core.gdp import GatedDeltaProduct
from ..core.mlp import SquaredReluMLP
from ..core.moe import ShortcutLatentMoE
from ..core.mtp import Mistral5MtpHead
from ..core.residual import ShortcutBlock
from ..core.residual import WideResidualConnection
from ..core.residual import WideResidualReader
from ..core.residual import WideResidualStream
from ..core.residual import WideShortcutBlock


##


MISTRAL5_LAYOUT = LayoutRules(
    fusions=(
        (
            'attention.wqkv.weight',
            ('attention.wq.weight', 'attention.wk.weight', 'attention.wv.weight'),
            None,
        ),
        (
            'attention.w_abg.weight',
            ('attention.w_decay.weight', 'attention.w_beta.weight', 'attention.wo_gate.weight'),
            None,
        ),
        (
            'attention.qkv_conv1d.weight',
            ('attention.q_conv1d.weight', 'attention.k_conv1d.weight', 'attention.v_conv1d.weight'),
            None,
        ),
    ),
    keep_f32=(
        'norm.weight',
        'norm.bias',
        'norm_e.weight',
        'norm_h.weight',
        'read_logit',
        'write_logit',
        'retention_logit',
        'conv1d.weight',
        'decay.A_log',
        'decay.dt_bias',
        'router_biases',
        'gate.weight',
    ),
    no_quant=(
        'conv1d',
        'indexer.',
        'w_decay',
        'w_beta',
        'w_abg',
        'gate.weight',
        'routed_expert_down_proj',
        'routed_expert_up_proj',
    ),
)


def mistral5_param_names(cfg: Mistral5Config) -> list[str]:
    names = [
        'embed_tokens.weight',
        'norm.weight',
        'wide_residual_readout.read_logit',
    ]
    if not cfg.tied_embeddings:
        names.append('lm_head.weight')

    pat = cfg.hybrid_layer_pattern
    for i in cfg.active_layer_indices():
        q = f'layers.{i}.'
        ch = pat[i]
        if ch in ('M', '*'):
            names += [
                q + 'attention_connection.reader.read_logit',
                q + 'attention_connection.writer.write_logit',
                q + 'attention_connection.writer.discount.retention_logit',
                q + 'attention_norm.weight',
                q + 'attention.wq.weight',
                q + 'attention.wk.weight',
                q + 'attention.wv.weight',
                q + 'attention.wo.weight',
            ]
            if ch == 'M':
                names += [
                    q + 'attention.q_conv1d.weight',
                    q + 'attention.k_conv1d.weight',
                    q + 'attention.v_conv1d.weight',
                    q + 'attention.w_beta.weight',
                    q + 'attention.w_decay.weight',
                    q + 'attention.decay.A_log',
                    q + 'attention.decay.dt_bias',
                    q + 'attention.wo_gate.weight',
                    q + 'attention.o_norm.weight',
                ]
            else:
                names += [
                    q + 'attention.indexer.q_input_norm.weight',
                    q + 'attention.indexer.q_input_norm.bias',
                    q + 'attention.indexer.wq_b.weight',
                    q + 'attention.indexer.wk.weight',
                    q + 'attention.indexer.k_norm.weight',
                    q + 'attention.indexer.k_norm.bias',
                    q + 'attention.indexer.weights_proj.weight',
                ]
            if cfg.has_shortcut_moe(i):
                names += [
                    q + 'shortcut_moe_reader.read_logit',
                    q + 'shortcut_moe_pre_norm.weight',
                    q + 'ffn_connection.reader.read_logit',
                    q + 'ffn_connection.writer.write_logit',
                    q + 'ffn_connection.writer.discount.retention_logit',
                    q + 'ffn_norm.weight',
                    q + 'gate.weight',
                    q + 'router_biases',
                    q + 'routed_expert_down_proj.weight',
                    q + 'routed_expert_up_proj.weight',
                    q + 'shared_experts.w1.weight',
                    q + 'shared_experts.w2.weight',
                    q + 'experts.w1',
                    q + 'experts.w2',
                ]
                if cfg.expert_latent_rms_norm:
                    names.append(q + 'routed_expert_norm.weight')
        elif ch == '-':
            names += [
                q + 'ffn_connection.reader.read_logit',
                q + 'ffn_connection.writer.write_logit',
                q + 'ffn_connection.writer.discount.retention_logit',
                q + 'ffn_norm.weight',
                q + 'ffn.w1.weight',
                q + 'ffn.w2.weight',
            ]
    return names


def mistral5_mtp_param_names(cfg: Mistral5Config) -> list[str]:
    if cfg.mtp is None or cfg.mtp.num_layers < 1:
        raise ValueError('this Mistral 5 source has no MTP head')
    if cfg.mtp.num_layers != 1:
        raise ValueError(f'unsupported Mistral 5 MTP layer count: {cfg.mtp.num_layers}')
    if not cfg.mtp.is_moe:
        raise ValueError('non-MoE Mistral 5 MTP head is not supported')

    q = 'mtp_layers.0.'
    names = [
        'mtp_linear.weight',
        'mtp_norm.weight',
        'mtp_norm_e.weight',
        'mtp_norm_h.weight',
        q + 'attention_norm.weight',
        q + 'attention.wq.weight',
        q + 'attention.wk.weight',
        q + 'attention.wv.weight',
        q + 'attention.wo.weight',
        q + 'attention.indexer.q_input_norm.weight',
        q + 'attention.indexer.q_input_norm.bias',
        q + 'attention.indexer.wq_b.weight',
        q + 'attention.indexer.wk.weight',
        q + 'attention.indexer.k_norm.weight',
        q + 'attention.indexer.k_norm.bias',
        q + 'attention.indexer.weights_proj.weight',
        q + 'ffn_norm.weight',
        q + 'gate.weight',
        q + 'router_biases',
        q + 'routed_expert_down_proj.weight',
        q + 'routed_expert_up_proj.weight',
        q + 'shared_experts.w1.weight',
        q + 'shared_experts.w2.weight',
        q + 'experts.w1',
        q + 'experts.w2',
    ]
    if cfg.mtp.shortcut_moe:
        names.append(q + 'shortcut_moe_pre_norm.weight')
    if cfg.expert_latent_rms_norm:
        names.append(q + 'routed_expert_norm.weight')
    return names


class Mistral5Architecture(Architecture):
    @property
    def layout(self) -> LayoutRules:
        return MISTRAL5_LAYOUT

    def param_names(self, cfg: Mistral5Config) -> list[str]:
        return mistral5_param_names(cfg)

    def draft_param_names(self, cfg: Mistral5Config) -> list[str]:
        return mistral5_mtp_param_names(cfg)

    def _wide_conn(
            self,
            cfg: Mistral5Config,
            params: ta.Mapping[str, Weight],
            ops: Ops,
            conn_prefix: str,
            norm_key: str,
    ) -> WideResidualConnection:
        return WideResidualConnection(
            ops=ops,
            num_residuals=cfg.num_residuals,
            hidden=cfg.hidden_size,
            read_logit=params[conn_prefix + 'reader.read_logit'],
            write_logit=params[conn_prefix + 'writer.write_logit'],
            retention_logit=params[conn_prefix + 'writer.discount.retention_logit'],
            pre_norm=params[norm_key],
            eps=cfg.rms_eps,
            max_forget=cfg.retention_max_forget,
        )

    def _gdp(self, cfg: Mistral5Config, params: ta.Mapping[str, Weight], ops: Ops, q: str) -> GatedDeltaProduct:
        ap = q + 'attention.'
        conv_w = params.get(ap + 'qkv_conv1d.weight')
        if conv_w is None:
            conv_w = ops.concat([
                ops.f32(params[ap + 'q_conv1d.weight']),
                ops.f32(params[ap + 'k_conv1d.weight']),
                ops.f32(params[ap + 'v_conv1d.weight']),
            ], 0)
        else:
            conv_w = ops.f32(conv_w)
        A = -ops.exp(ops.f32(params[ap + 'decay.A_log']))
        dt_bias = ops.f32(params[ap + 'decay.dt_bias'])
        o_norm_w = ops.reshape(ops.f32(params[ap + 'o_norm.weight']), (cfg.gdp_qk_heads, cfg.gdp_v_head_dim))
        return GatedDeltaProduct(
            cfg,
            wqkv=params.get(ap + 'wqkv.weight'),
            wq=params.get(ap + 'wq.weight'),
            wk=params.get(ap + 'wk.weight'),
            wv=params.get(ap + 'wv.weight'),
            w_abg=params.get(ap + 'w_abg.weight'),
            w_decay=params.get(ap + 'w_decay.weight'),
            w_beta=params.get(ap + 'w_beta.weight'),
            wo_gate=params.get(ap + 'wo_gate.weight'),
            conv_w=conv_w,
            A=A,
            dt_bias=dt_bias,
            o_norm_w=o_norm_w,
            wo=params[ap + 'wo.weight'],
        )

    def _dsa(
            self,
            cfg: Mistral5Config,
            params: ta.Mapping[str, Weight],
            q: str,
            *,
            topk: int | None = None,
            idx_heads: int | None = None,
            idx_head_dim: int | None = None,
            idx_norm_eps: float | None = None,
    ) -> DsaAttention:
        ap = q + 'attention.'
        ip = ap + 'indexer.'
        return DsaAttention(
            cfg,
            wqkv=params.get(ap + 'wqkv.weight'),
            wq=params.get(ap + 'wq.weight'),
            wk=params.get(ap + 'wk.weight'),
            wv=params.get(ap + 'wv.weight'),
            wo=params[ap + 'wo.weight'],
            q_input_norm_w=params[ip + 'q_input_norm.weight'],
            q_input_norm_b=params[ip + 'q_input_norm.bias'],
            idx_wq_b=params[ip + 'wq_b.weight'],
            idx_wk=params[ip + 'wk.weight'],
            k_norm_w=params[ip + 'k_norm.weight'],
            k_norm_b=params[ip + 'k_norm.bias'],
            idx_weights_proj=params[ip + 'weights_proj.weight'],
            topk=topk,
            idx_heads=idx_heads,
            idx_head_dim=idx_head_dim,
            idx_norm_eps=idx_norm_eps,
        )

    def _moe(self, cfg: Mistral5Config, params: ta.Mapping[str, Weight], q: str) -> ShortcutLatentMoE:
        return ShortcutLatentMoE(
            gate=params[q + 'gate.weight'],
            router_biases=params[q + 'router_biases'],
            down_proj=params[q + 'routed_expert_down_proj.weight'],
            latent_norm=params.get(q + 'routed_expert_norm.weight') if cfg.expert_latent_rms_norm else None,
            up_proj=params[q + 'routed_expert_up_proj.weight'],
            experts_w1=params[q + 'experts.w1'],
            experts_w2=params[q + 'experts.w2'],
            shared=SquaredReluMLP(
                params[q + 'shared_experts.w1.weight'],
                params[q + 'shared_experts.w2.weight'],
                clamp_scale=cfg.squared_relu_tanh_clamp_scale,
            ),
            latent_dim=cfg.expert_latent_dim,
            top_k=cfg.num_experts_per_tok,
            routed_scale=cfg.routed_scale,
            clamp_scale=cfg.squared_relu_tanh_clamp_scale,
            rms_eps=cfg.rms_eps,
        )

    def build(
            self,
            cfg: Mistral5Config,
            params: ta.Mapping[str, Weight],
            ops: Ops,
            dtype: ta.Any,
            *,
            stage_ops: ta.Sequence[Ops] | None = None,
    ) -> Qwen35:
        active = cfg.active_layer_indices()
        pat = cfg.hybrid_layer_pattern
        tail_ops = stage_ops[-1] if stage_ops is not None else ops

        layers: list[Layer] = []
        for pos_idx, i in enumerate(active):
            l_ops = stage_ops[pos_idx] if stage_ops is not None else ops
            q = f'layers.{i}.'
            ch = pat[i]
            with l_ops.device_scope():
                if ch in ('M', '*'):
                    mixer: Mixer = self._gdp(cfg, params, l_ops, q) if ch == 'M' else self._dsa(cfg, params, q)
                    attn_conn = self._wide_conn(cfg, params, l_ops, q + 'attention_connection.', q + 'attention_norm.weight')  # noqa: E501
                    if cfg.has_shortcut_moe(i):
                        sc_reader = WideResidualReader(
                            ops=l_ops,
                            num_residuals=cfg.num_residuals,
                            hidden=cfg.hidden_size,
                            read_logit=params[q + 'shortcut_moe_reader.read_logit'],
                            pre_norm=params[q + 'shortcut_moe_pre_norm.weight'],
                            eps=cfg.rms_eps,
                        )
                        ffn_conn = self._wide_conn(cfg, params, l_ops, q + 'ffn_connection.', q + 'ffn_norm.weight')
                        layers.append(WideShortcutBlock(
                            index=i,
                            mixer=mixer,
                            mixer_conn=attn_conn,
                            shortcut_reader=sc_reader,
                            ffn_conn=ffn_conn,
                            moe=self._moe(cfg, params, q),
                        ))
                    else:
                        layers.append(SublayerBlock(index=i, sublayers=[(mixer, attn_conn)]))
                elif ch == '-':
                    ffn_conn = self._wide_conn(cfg, params, l_ops, q + 'ffn_connection.', q + 'ffn_norm.weight')
                    dense_mlp = SquaredReluMLP(
                        params[q + 'ffn.w1.weight'],
                        params[q + 'ffn.w2.weight'],
                        clamp_scale=cfg.squared_relu_tanh_clamp_scale,
                    )
                    layers.append(SublayerBlock(index=i, sublayers=[(FeedForwardMixer(dense_mlp), ffn_conn)]))
                else:
                    raise ValueError(f'unexpected active layer symbol {ch!r} at layer {i}')

        embed = params['embed_tokens.weight']
        lm_head = params.get('lm_head.weight')
        if lm_head is None:
            lm_head = tail_ops.transfer(embed) if tail_ops is not ops else embed

        with tail_ops.device_scope():
            residual = WideResidualStream(
                ops=tail_ops,
                num_residuals=cfg.num_residuals,
                hidden=cfg.hidden_size,
                readout_logit=params['wide_residual_readout.read_logit'],
                norm=params['norm.weight'],
                eps=cfg.rms_eps,
            )

        mtp: Mistral5MtpHead | None = None
        if 'mtp_linear.weight' in params and cfg.mtp is not None:
            mq = 'mtp_layers.0.'
            with tail_ops.device_scope():
                mtp_dsa = self._dsa(
                    cfg,
                    params,
                    mq,
                    topk=cfg.mtp.dsa_topk,
                    idx_heads=cfg.mtp.dsa_heads,
                    idx_head_dim=cfg.mtp.dsa_head_dim,
                    idx_norm_eps=cfg.mtp.dsa_norm_eps,
                )
                mtp_blk = ShortcutBlock(
                    index=cfg.num_layers,
                    mixer=mtp_dsa,
                    mixer_norm=params[mq + 'attention_norm.weight'],
                    ffn_norm=params[mq + 'ffn_norm.weight'],
                    shortcut_norm=params.get(mq + 'shortcut_moe_pre_norm.weight') if cfg.mtp.shortcut_moe else None,
                    moe=self._moe(cfg, params, mq),
                    eps=cfg.rms_eps,
                )
                mtp = Mistral5MtpHead(
                    cfg=cfg,
                    ops=ops,
                    head_ops=tail_ops,
                    dtype=dtype,
                    embed=embed,
                    lm_head=lm_head,
                    fc=params['mtp_linear.weight'],
                    enorm=params['mtp_norm_e.weight'],
                    hnorm=params['mtp_norm_h.weight'],
                    out_norm=params['mtp_norm.weight'],
                    block=mtp_blk,
                )

        return Qwen35(
            cfg=cfg,
            ops=ops,
            dtype=dtype,
            embed=embed,
            lm_head=lm_head,
            blocks=layers,
            residual=residual,
            positions=PlainStepPositions(),
            mtp=mtp,
            nbytes=sum(ops.nbytes(p) for p in params.values()),
            stage_ops=stage_ops,
            tail_ops=tail_ops if stage_ops is not None else None,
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
        if not isinstance(cfg, Mistral5Config):
            raise TypeError(cfg)

        names = self.param_names(cfg)
        if mtp:
            names = [*names, *self.draft_param_names(cfg)]

        active = cfg.active_layer_indices()
        ckpt_to_pos = {ckpt_i: pos_i for pos_i, ckpt_i in enumerate(active)}
        stage_ops = ops.stage_ops(len(active))
        ops_for: ta.Callable[[str], Ops] | None = None
        if stage_ops is not None:
            tail_ops = stage_ops[-1]

            def _ops_for(name: str) -> Ops:
                if name.startswith('layers.'):
                    ckpt_i = int(name.split('.', 2)[1])
                    return stage_ops[ckpt_to_pos[ckpt_i]]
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
            names,
            optional=['lm_head.weight'] if cfg.tied_embeddings else (),
        )
        params = loader.materialize(specs, on_progress=on_progress)
        model = self.build(cfg, params, ops, ops.dtype(dtype), stage_ops=stage_ops)
        return model, loader.report()
