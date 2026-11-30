# ruff: noqa: N803 N806 N812
"""
Tune the Triton int4/int8 GEMV launch configurations for a model's projection shapes on this GPU and save them for
`--triton-tuned` (`TorchOps.gemv_tuned`, `load_tuned`) / `generate --triton-tuned`.
"""
import argparse
import typing as ta

from omcore import check
from omcore import lang
from omcore.logs import all as logs

from ..arch.registry import architecture_for
from ..backends.torch_triton import load_tuned
from ..backends.torch_triton import save_tuned
from ..backends.torch_triton import tune
from ..load.plan import plan_params
from ..load.policies import POLICIES
from ..load.weights import open_source
from ..models.qwen.arch.qwen4exp import qwen4exp_mtp_param_names
from ..models.qwen.arch.qwen4exp import qwen4exp_param_names
from ..models.qwen.arch.qwen35 import Qwen35Architecture
from ..models.qwen.core.config import Qwen4ExpConfig
from ..models.qwen.core.config import Qwen35Config
from ..ops.quant import QUANT_BITS


if ta.TYPE_CHECKING:
    import torch
else:
    torch = lang.proxy_import('torch')


##


def model_shapes(
        model: str,
        bits: int,
        with_mtp: bool = True,
        draft_vocab: int = 0,
        policy: str | None = None,
) -> dict[int, set[tuple[int, int]]]:
    """
    Distinct `(N, K)` of the model's quantized 2-D weights as the model actually runs them -- fused projections
    (`gate_up`, `qkv`, `qkvz`, `ab`, `shared_expert.gate_up`; see the architecture's `LayoutRules`) count once with
    their stacked N -- grouped by bit width (`policy` + layout overrides, e.g. `in_proj_ab` is int8, `policy='km'`
    keeps sensitive projections at int8 under int4). `draft_vocab` adds the draft head's restricted output head, the
    first that many rows of the output head (`--draft-vocab`).
    """

    src = open_source(model)
    cfg = check.isinstance(src.config, Qwen35Config)
    arch = check.isinstance(architecture_for(cfg), Qwen35Architecture)
    avail = set(src.names())
    policy_fn = POLICIES[policy] if policy is not None else POLICIES['uniform']

    if isinstance(cfg, Qwen4ExpConfig):
        names = qwen4exp_param_names(cfg, stacked_experts=True)
        if with_mtp and cfg.num_mtp_layers:
            names = [*names, *qwen4exp_mtp_param_names(cfg, stacked_experts=True)]
    else:
        names = list(arch.param_names(cfg))
        if with_mtp and cfg.num_mtp_layers:
            names = [*names, *arch.draft_param_names(cfg)]

    if 'lm_head.weight' in avail and 'lm_head.weight' not in names:
        names.append('lm_head.weight')
    has_lm_head = 'lm_head.weight' in avail

    def width_of(name: str) -> int | None:
        o = policy_fn(name, cfg)
        return bits if o is None else o

    specs = plan_params(names, layout=arch.layout, width=width_of, available=avail)

    def shape_of(name: str) -> tuple[int, ...] | None:
        sh = src.shape(name)
        if sh is not None:
            return sh
        if name in avail and '.mlp.experts.' not in name:
            return tuple(int(d) for d in src.get(name).shape)
        return None

    out: dict[int, set[tuple[int, int]]] = {}
    for spec in specs:
        if spec.bits is None:
            continue
        if '.mlp.experts.' in spec.name:
            continue
        if spec.name == 'embed_tokens.weight' and has_lm_head:
            continue  # gathered by row only when output head is untied
        part_shapes = [shape_of(pn) for pn in spec.parts]
        if any(sh is None or len(sh) != 2 for sh in part_shapes):
            continue
        valid = [sh for sh in part_shapes if sh is not None]
        n = sum(int(sh[0]) for sh in valid)
        k = int(valid[0][1])
        if k % 64 == 0:
            out.setdefault(spec.bits, set()).add((n, k))

    if draft_vocab and with_mtp and cfg.num_mtp_layers:
        head_name = 'lm_head.weight' if has_lm_head else 'embed_tokens.weight'
        sh = shape_of(head_name)
        if sh is not None and len(sh) == 2:
            n, k = int(sh[0]), int(sh[1])
            head_bits = width_of(head_name) or bits
            if k % 64 == 0 and draft_vocab < n:
                out.setdefault(head_bits, set()).add((draft_vocab, k))

    return out


def main() -> None:
    logs.configure_standard_logging('INFO')

    ap = argparse.ArgumentParser()
    ap.add_argument(
        '--model',
        required=True,
    )
    ap.add_argument(
        '--quant',
        choices=list(QUANT_BITS),
        default='int4',
    )
    ap.add_argument(
        '--policy',
        choices=sorted(POLICIES),
        default=None,
        help='precision policy (e.g. km)',
    )
    ap.add_argument(
        '--device',
        default='cuda',
    )
    ap.add_argument(
        '--dtype',
        choices=[
            'bf16',
            'f16',
            'f32',
        ],
        default='bf16',
    )
    ap.add_argument(
        '-m',
        type=int,
        default=4,
        help='activation rows to tune for (1 = plain decode; 4 = spec-3 verify, the default)',
    )
    ap.add_argument(
        '--draft-vocab',
        type=int,
        default=0,
        metavar='N',
        help="also tune the draft head's restricted output head, as run with `--draft-vocab N` (0 = not used)",
    )
    ap.add_argument(
        '--out',
        required=True,
        help='JSON to write, e.g. ./.cache/qwen/gemv-int4.json',
    )
    ap.add_argument(
        '--update',
        action='store_true',
        help='keep the configurations already in --out and tune only the shapes it lacks',
    )
    args = ap.parse_args()
    dtype = {
        'bf16': torch.bfloat16,
        'f16': torch.float16,
        'f32': torch.float32,
    }[args.dtype]
    by_bits = model_shapes(
        args.model,
        QUANT_BITS[args.quant],
        draft_vocab=args.draft_vocab,
        policy=args.policy,
    )
    tuned = load_tuned(args.out) if args.update else {}
    if tuned:
        print(f'[tune] keeping {len(tuned)} configurations from {args.out}')
    for b, shape_set in sorted(by_bits.items()):
        shapes = sorted(sh for sh in shape_set if (*sh, b) not in tuned)
        print(f'[tune] int{b}: {len(shapes)} shapes: {shapes}')
        if shapes:
            tuned.update(tune(shapes, b, dtype=dtype, m=args.m, device=args.device))
    save_tuned(args.out, tuned)
    print(f'[tune] wrote {args.out} ({len(tuned)} configurations)')


if __name__ == '__main__':
    main()
