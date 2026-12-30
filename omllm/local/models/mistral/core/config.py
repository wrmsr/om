import typing as ta

from omcore import dataclasses as dc

from ....core.config import ModelConfig


##


@dc.dataclass()
class Mistral5MtpConfig:
    """Configuration for Mistral 5's built-in multi-token prediction (MTP) draft head."""

    num_layers: int = 1
    depth: int = 3
    is_moe: bool = True
    shortcut_moe: bool = True
    dsa_topk: int = 2048
    dsa_heads: int = 4
    dsa_head_dim: int = 128
    dsa_norm_eps: float = 1e-6


@dc.dataclass()
class Mistral5Config(ModelConfig):
    """
    Configuration of a Mistral 5 / NemoChonk hybrid text decoder:

    - 72-slot `hybrid_layer_pattern` of Gated DeltaProduct (`M`), DeepSeek-style Sparse NoPE MQA (`*`), dense
      clamped Squared-ReLU FFNs (`-`), and Shortcut Latent MoE layers (`E`, stored under their preceding mixer's
      checkpoint layer index when `shortcut_moe_pos1=True`).
    - Multi-stream `wide_residual` (`num_residuals=3`) with learned read/write gates and retention discount.
    - 512 MXFP4 routed experts per MoE layer in a compressed latent space (`expert_latent_dim=768`,
      `expert_hidden_dim=4096`) plus a full-width BF16 shared expert.
    """

    num_layers: int = 72
    hybrid_layer_pattern: str = ''
    head_dim: int = 256
    intermediate_size: int = 12288
    num_heads: int = 16
    num_kv_heads: int = 1
    rms_eps: float = 1e-5
    tied_embeddings: bool = False
    max_position_embeddings: int = 1048576

    # FFN
    ffn_type: str = 'squared_relu'
    squared_relu_tanh_clamp_scale: float = 16.0

    # Wide residual
    num_residuals: int = 3
    wide_embedding: bool = False
    write_init_scale: float = 0.01
    retention_max_forget: float = 0.1

    # Gated DeltaProduct (GDP)
    gdp_qk_heads: int = 24
    gdp_v_heads: int = 24
    gdp_qk_head_dim: int = 128
    gdp_v_head_dim: int = 64
    gdp_conv_kernel: int = 4
    gdp_num_householder: int = 3
    gdp_output_gate: str = 'mamba2'

    # DeepSeek-style Sparse Attention (DSA)
    dsa_topk: int = 2048
    dsa_heads: int = 4
    dsa_head_dim: int = 128
    dsa_norm_eps: float = 1e-6

    # Shortcut Latent MoE
    num_experts: int = 512
    num_experts_per_tok: int = 10
    routed_scale: float = 3.16
    expert_hidden_dim: int = 4096
    expert_latent_dim: int = 768
    expert_latent_rms_norm: bool = True
    num_shared_experts: int = 1
    shortcut_moe_pos1: bool = True
    renorm_strategy: str = 'NORMALIZED_SIGMOID'
    use_load_balancing_bias: bool = True
    router_bias_space: str = 'score'

    bos_id: int = 1
    eos_id: int = 2
    mtp: Mistral5MtpConfig | None = None
    extra: dict[str, ta.Any] = dc.field(default_factory=dict)

    def __post_init__(self) -> None:
        if len(self.hybrid_layer_pattern) != self.num_layers:
            raise ValueError(
                f'hybrid_layer_pattern length ({len(self.hybrid_layer_pattern)}) != num_layers ({self.num_layers})',
            )
        bad = set(self.hybrid_layer_pattern) - {'M', '*', '-', 'E'}
        if bad:
            raise ValueError(f'unsupported hybrid_layer_pattern symbols: {sorted(bad)}')

    def active_layer_indices(self) -> list[int]:
        """Checkpoint layer indices that own execution blocks (excludes trailing shortcut `E` slots)."""

        return [i for i, ch in enumerate(self.hybrid_layer_pattern) if ch != 'E']

    def has_shortcut_moe(self, layer_idx: int) -> bool:
        """Whether mixer at `layer_idx` is paired with a shortcut MoE stored under the same index."""

        pat = self.hybrid_layer_pattern
        return (
            self.shortcut_moe_pos1 and
            pat[layer_idx] in ('M', '*') and
            layer_idx + 1 < len(pat) and
            pat[layer_idx + 1] == 'E'
        )

    def summary(self) -> str:
        pat = self.hybrid_layer_pattern
        n_gdp = pat.count('M')
        n_dsa = pat.count('*')
        n_dense = pat.count('-')
        n_moe = pat.count('E')
        return (
            f'Mistral5Config(L={self.num_layers} [{n_gdp} GDP + {n_dsa} DSA + {n_dense} dense + {n_moe} MoE], '
            f'H={self.hidden_size}, res={self.num_residuals}, '
            f'attn={self.num_heads}/{self.num_kv_heads}x{self.head_dim} (topk={self.dsa_topk}), '
            f'gdp={self.gdp_qk_heads}x({self.gdp_qk_head_dim}/{self.gdp_v_head_dim}) nh={self.gdp_num_householder}, '
            f'moe={self.num_experts} top-{self.num_experts_per_tok} latent={self.expert_latent_dim}, '
            f'V={self.vocab_size})'
        )


def mistral5_config_from_params(raw: ta.Mapping[str, ta.Any]) -> Mistral5Config:
    """Parse Mistral's native `params.json` into a `Mistral5Config`."""

    pat = str(raw['hybrid_layer_pattern'])
    n_layers = int(raw.get('n_layers', len(pat)))

    if raw.get('nope', 'nope') != 'nope':
        raise ValueError(f'unsupported Mistral 5 nope mode: {raw.get("nope")!r}')
    if raw.get('ffn_type', 'squared_relu') != 'squared_relu':
        raise ValueError(f'unsupported Mistral 5 ffn_type: {raw.get("ffn_type")!r}')

    wr = (raw.get('residual') or {}).get('wide_residual') or {}
    ret = wr.get('retention') or {}
    gdp = raw.get('gdp') or {}
    dsa = raw.get('dsa') or {}
    moe = raw.get('moe') or {}

    if dsa.get('rope_head_dim', 0) != 0:
        raise ValueError(f'unsupported Mistral 5 DSA rope_head_dim: {dsa.get("rope_head_dim")!r}')

    mtp_raw = raw.get('mtp')
    mtp_cfg: Mistral5MtpConfig | None = None
    if isinstance(mtp_raw, ta.Mapping) and int(mtp_raw.get('n_layers', 0)) > 0:
        mdsa = mtp_raw.get('dsa') or dsa
        mtp_cfg = Mistral5MtpConfig(
            num_layers=int(mtp_raw.get('n_layers', 1)),
            depth=int(mtp_raw.get('depth', 3)),
            is_moe=bool(mtp_raw.get('is_moe', True)),
            shortcut_moe=bool(mtp_raw.get('shortcut_moe', True)),
            dsa_topk=int(mdsa.get('topk', 2048)),
            dsa_heads=int(mdsa.get('n_heads', 4)),
            dsa_head_dim=int(mdsa.get('head_dim', 128)),
            dsa_norm_eps=float(mdsa.get('norm_eps', 1e-6)),
        )

    return Mistral5Config(
        vocab_size=int(raw['vocab_size']),
        hidden_size=int(raw['dim']),
        num_layers=n_layers,
        hybrid_layer_pattern=pat,
        head_dim=int(raw['head_dim']),
        intermediate_size=int(raw['hidden_dim']),
        num_heads=int(raw['n_heads']),
        num_kv_heads=int(raw['n_kv_heads']),
        rms_eps=float(raw.get('norm_eps', 1e-5)),
        tied_embeddings=bool(raw.get('tied_embeddings', False)),
        max_position_embeddings=int(raw.get('max_position_embeddings', 1048576)),
        ffn_type=str(raw.get('ffn_type', 'squared_relu')),
        squared_relu_tanh_clamp_scale=float(raw.get('squared_relu_tanh_clamp_scale', 16.0)),
        num_residuals=int(wr.get('num_residuals', 3)),
        wide_embedding=bool(wr.get('wide_embedding', False)),
        write_init_scale=float(wr.get('write_init_scale', 0.01)),
        retention_max_forget=float(ret.get('max_forget', 0.1)),
        gdp_qk_heads=int(gdp.get('n_qk_heads', 24)),
        gdp_v_heads=int(gdp.get('n_v_heads', 24)),
        gdp_qk_head_dim=int(gdp.get('qk_head_dim', 128)),
        gdp_v_head_dim=int(gdp.get('v_head_dim', 64)),
        gdp_conv_kernel=int(gdp.get('conv_kernel_size', 4)),
        gdp_num_householder=int(gdp.get('num_householder', 3)),
        gdp_output_gate=str(gdp.get('output_gate', 'mamba2')),
        dsa_topk=int(dsa.get('topk', 2048)),
        dsa_heads=int(dsa.get('n_heads', 4)),
        dsa_head_dim=int(dsa.get('head_dim', 128)),
        dsa_norm_eps=float(dsa.get('norm_eps', 1e-6)),
        num_experts=int(moe.get('num_experts', 512)),
        num_experts_per_tok=int(moe.get('num_experts_per_tok', 10)),
        routed_scale=float(moe.get('routed_scale', 3.16)),
        expert_hidden_dim=int(moe.get('expert_hidden_dim', 4096)),
        expert_latent_dim=int(moe.get('expert_latent_dim', 768)),
        expert_latent_rms_norm=bool(moe.get('expert_latent_rms_norm', True)),
        num_shared_experts=int(moe.get('num_shared_experts', 1)),
        shortcut_moe_pos1=bool(moe.get('shortcut_moe_pos1', True)),
        renorm_strategy=str(moe.get('renorm_strategy', 'NORMALIZED_SIGMOID')),
        use_load_balancing_bias=bool(moe.get('use_load_balancing_bias', True)),
        router_bias_space=str(moe.get('router_bias_space', 'score')),
        mtp=mtp_cfg,
    )
