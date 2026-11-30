"""
Per-tensor precision policies: which width a parameter is quantized at, by its name, where a model's width is not
wanted for all of them. (Which tensors stay float32, are never quantized or load fused is an architecture's layout:
`LayoutRules`, plan.py, which each family supplies for its own layers.)
"""
import typing as ta

from omcore import dataclasses as dc


PolicyFn: ta.TypeAlias = ta.Callable[[str, ta.Any], int | None]  # (canonical name, config) -> bits override | None


##


@dc.dataclass(frozen=True)
class PolicyEntry:
    """A named per-tensor precision policy."""

    name: str
    fn: PolicyFn


class PolicyRegistry:
    """Named precision policies resolved from registered entries."""

    def __init__(self, entries: ta.Iterable[PolicyEntry]) -> None:
        super().__init__()

        by_name: dict[str, PolicyEntry] = {}
        for entry in entries:
            prev = by_name.get(entry.name)
            if prev is not None and prev.fn is not entry.fn:
                raise ValueError(f'conflicting precision policies named {entry.name!r}')
            by_name[entry.name] = entry
        self._by_name = by_name

    def get(self, name: str) -> PolicyEntry:
        try:
            return self._by_name[name]
        except KeyError:
            raise ValueError(f'unknown precision policy {name!r} (want one of {", ".join(sorted(self._by_name))})') from None  # noqa: E501

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._by_name))


# name -> bits override (None = the model's width). 'km' is llama.cpp's Q4_K_M recipe with int8 where it uses Q6_K:
# attention value projections everywhere, the down projections of the first and last eighth of the layers, and the
# output head -- by the names the Hugging Face text layout gives them, which are Qwen's canonical ones; a parameter
# named otherwise keeps the model's width. (The Qwen layouts' a/b projections are int8 under every policy, by their
# fusion.)
def policy_uniform(name: str, cfg: ta.Any) -> int | None:
    return None


def policy_km(name: str, cfg: ta.Any) -> int | None:
    if name.endswith('self_attn.v_proj.weight') or name == 'lm_head.weight':
        return 8
    # Flash-Next (`qwen4_exp`) sensitive dense projections: residual read-gate up-projections, QSA indexer, PLE
    # key/value projections, shared-expert down projections in the first/last eighth, and multi-branch embeddings.
    if getattr(cfg, 'hc_count', 1) > 1 and name == 'embed_tokens.weight':
        return 8
    if name.endswith((
            'input_mix_weight_up.weight',
            'index_qk_proj.weight',
            'ple.key_proj.weight',
            'ple.value_proj.weight',
    )):
        return 8
    if name.endswith(('mlp.down_proj.weight', 'mlp.shared_expert.down_proj.weight')) and name.startswith('layers.'):
        i = int(name.split('.')[1])
        n = cfg.num_layers
        if i < (n + 7) // 8 or i >= n - (n + 7) // 8:
            return 8
    return None


POLICIES: dict[str, PolicyFn] = {
    'uniform': policy_uniform,
    'km': policy_km,
}
