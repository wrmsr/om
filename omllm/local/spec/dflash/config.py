import typing as ta

from omcore import dataclasses as dc


##


@dc.dataclass()
class DFlashConfig:
    """
    Configuration of a DFlash / DFlash-2 parallel block speculative drafter: Qwen3-style non-causal GQA layers over a
    fixed block `[anchor, mask, ..., mask]` with shared-KV target-feature context injection (`fc` + `hidden_norm`),
    optional grouped dynamic causal convolutions around attention and MLP sublayers (`conv_kernel_size > 0`), and
    optional low-rank bilinear candidate path selection (`selector_rank > 0`).
    """

    hidden_size: int = 6656
    intermediate_size: int = 19968
    num_hidden_layers: int = 5
    num_attention_heads: int = 32
    num_key_value_heads: int = 8
    head_dim: int = 128

    rms_norm_eps: float = 1e-5
    rope_theta: float = 500000.0
    sliding_window: int | None = 2048
    layer_types: tuple[str, ...] = ()

    block_size: int = 16
    mask_token_id: int = 201818
    target_layer_ids: tuple[int, ...] = (1, 13, 25, 37, 49)

    conv_kernel_size: int = 0
    conv_group_size: int = 16

    selector_rank: int = 0
    selector_top_k: int = 16

    @property
    def num_layers(self) -> int:
        return self.num_hidden_layers

    @property
    def drafts(self) -> int:
        """Maximum draft tokens proposed in a single block (`block_size - 1`)."""

        return self.block_size - 1

    def layer_window(self, layer_idx: int) -> int | None:
        if self.sliding_window is None:
            return None
        if self.layer_types and self.layer_types[layer_idx] != 'sliding_attention':
            return None
        return self.sliding_window


def dflash_config_from_hf(raw: ta.Mapping[str, ta.Any]) -> DFlashConfig:
    """Parse a DFlash / DFlash-2 Hugging Face `config.json`."""

    dc_raw = raw.get('dflash_config')
    if dc_raw is None:
        raise ValueError('missing dflash_config in DFlash assistant config.json')
    if not isinstance(dc_raw, ta.Mapping):
        raise TypeError('expected dflash_config mapping in DFlash assistant config.json')

    act = raw.get('hidden_act') or raw.get('hidden_activation') or 'silu'
    if act != 'silu':
        raise ValueError(f'unsupported DFlash activation: {act!r}')
    if raw.get('attention_bias', False):
        raise ValueError('DFlash attention_bias=True is not supported')

    num_layers = int(raw['num_hidden_layers'])
    hidden_size = int(raw['hidden_size'])
    num_heads = int(raw['num_attention_heads'])
    num_kv_heads = int(raw['num_key_value_heads'])
    head_dim = int(raw.get('head_dim', hidden_size // num_heads))

    rope_params = raw.get('rope_parameters') or {}
    rope_type = rope_params.get('rope_type', 'default')
    if rope_type != 'default':
        raise ValueError(f'unsupported DFlash rope_type: {rope_type!r}')
    raw_theta = rope_params.get('rope_theta')
    if raw_theta is None:
        raw_theta = raw.get('rope_theta', 500000.0)
    rope_theta = float(raw_theta)

    use_sw = raw.get('use_sliding_window', True)
    raw_sw = raw.get('sliding_window')
    sliding_window = int(raw_sw) if (use_sw and raw_sw is not None) else None

    raw_types = raw.get('layer_types')
    if raw_types is None:
        layer_types = tuple(('sliding_attention' if sliding_window is not None else 'full_attention') for _ in range(num_layers))  # noqa: E501
    else:
        layer_types = tuple(str(x) for x in raw_types)
    if len(layer_types) != num_layers:
        raise ValueError(f'DFlash layer_types has {len(layer_types)} entries for {num_layers} layers')

    block_size = int(dc_raw['block_size'])
    if block_size < 2:
        raise ValueError(f'DFlash block_size must be >= 2, got {block_size}')

    target_layer_ids = tuple(int(i) for i in dc_raw['target_layer_ids'])
    if not target_layer_ids:
        raise ValueError('DFlash target_layer_ids must be non-empty')
    if list(target_layer_ids) != sorted(target_layer_ids) or len(set(target_layer_ids)) != len(target_layer_ids):
        raise ValueError(f'DFlash target_layer_ids must be strictly ascending: {target_layer_ids}')

    conv_k = int(dc_raw.get('conv_kernel_size', 0))
    conv_g = int(dc_raw.get('conv_group_size', 16))
    if conv_k not in (0, 2):
        raise ValueError(f'unsupported DFlash conv_kernel_size={conv_k}: expected 0 or 2')
    if conv_k > 0 and hidden_size % conv_g != 0:
        raise ValueError(f'DFlash hidden_size {hidden_size} must be divisible by conv_group_size {conv_g}')

    sel_rank = int(dc_raw.get('selector_rank', 0))
    sel_topk = int(dc_raw.get('selector_top_k', 16))
    if sel_rank < 0 or (sel_rank > 0 and sel_topk < 1):
        raise ValueError(f'invalid DFlash selector config: rank={sel_rank}, top_k={sel_topk}')

    return DFlashConfig(
        hidden_size=hidden_size,
        intermediate_size=int(raw['intermediate_size']),
        num_hidden_layers=num_layers,
        num_attention_heads=num_heads,
        num_key_value_heads=num_kv_heads,
        head_dim=head_dim,
        rms_norm_eps=float(raw.get('rms_norm_eps', 1e-5)),
        rope_theta=rope_theta,
        sliding_window=sliding_window,
        layer_types=layer_types,
        block_size=block_size,
        mask_token_id=int(dc_raw['mask_token_id']),
        target_layer_ids=target_layer_ids,
        conv_kernel_size=conv_k,
        conv_group_size=conv_g,
        selector_rank=sel_rank,
        selector_top_k=sel_topk,
    )
