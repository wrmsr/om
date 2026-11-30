"""
Model-loading options shared by the entrypoints, the hand-assembled load, and what the generate entrypoint drives
however it was assembled (by hand here, or by the injector: inject.py).
"""
import argparse
import time
import typing as ta

from omcore import dataclasses as dc

from ..arch.loading import load_qwen35
from ..backends.backends import BACKENDS
from ..backends.backends import default_dtype
from ..backends.backends import make_ops
from ..core.model import Qwen35
from ..decode.runners import GenerationRunner
from ..load.weights import open_source
from ..ops.base import DTYPE_NAMES as DTYPES
from ..ops.base import Ops
from ..prefix.cache import PrefixCache
from ..serve.protocols import ChatProtocol
from ..tokenizer import Tokenizer


##


@dc.dataclass(frozen=True)
class GenerationSetup:
    """What the generate entrypoint drives, assembled by hand (`ManualGenerationRunner`) or by the injector."""

    ops: Ops
    tok: Tokenizer
    runner: GenerationRunner
    prefix_cache: PrefixCache | None = None
    protocol: ChatProtocol | None = None


class SpecLengthsAction(argparse.Action):
    """`--spec K` or `--spec K1,K2,...`: `spec` is the largest (what sizes buffers and warm-ups); `spec_lengths` all."""

    def __call__(self, parser, namespace, values, option_string=None):  # noqa
        try:
            lengths = tuple(sorted({int(v) for v in str(values).split(',')}))
        except ValueError:
            parser.error(f'--spec takes a draft count or a comma-separated list of them: {values!r}')
        setattr(namespace, self.dest, lengths[-1])
        namespace.spec_lengths = lengths if len(lengths) > 1 else None


def reasoning_effort_arg(value: str) -> str | float:
    """
    `--reasoning-effort`: a level's name as given, or a number as one (Inkling 2's protocol takes either; which
    levels exist is the checkpoint's chat protocol's to say: serve/protocols.py).
    """

    try:
        return float(value)
    except ValueError:
        return value


def warmup_tokens(args: argparse.Namespace) -> int:
    """
    The new tokens a warm-up generation needs for its rounds to use every step shape the draft sources have: two rounds
    of the longest draft, and with several --spec lengths a round at each (the head drafts at a length it has not used
    before anything else, and a round may keep all its drafts).
    """

    longest = max(args.spec, args.lookup_k if args.lookup else 0)
    lengths = getattr(args, 'spec_lengths', None) or ()
    return max(8, 2 * longest + 2, sum(n + 1 for n in lengths) + 2)


def add_model_args(ap: argparse.ArgumentParser, *, model_optional: bool = False) -> None:
    ap.add_argument(
        '--model',
        required=not model_optional,
        help='Ollama model name (qwen3.8:27b), a path to a .gguf / blob, or a Hugging Face checkpoint directory',
    )
    ap.add_argument(
        '--backend',
        choices=BACKENDS,
        default=None,
        help='default: mlx on macOS if installed, else torch',
    )
    ap.add_argument(
        '--device',
        default=None,
        help='torch device (cuda / cuda:0,cuda:1 / mps / cpu); default: best available',
    )
    ap.add_argument(
        '--dtype',
        choices=DTYPES,
        default=None,
        help='default: bf16 on accelerators, f32 on cpu',
    )
    ap.add_argument(
        '--quant',
        choices=['int8', 'int4'],
        default=None,
        help='keep linear weights quantized on device (weight-only affine, group 64); default: none',
    )
    ap.add_argument(
        '--spec',
        action=SpecLengthsAction,
        default=0,
        metavar='K[,K...]',
        help='speculative decoding with the checkpoint\'s draft head, K draft tokens per round (loads the head); 0 = '
             'off. Qwen\'s MTP head: with several lengths, e.g. 5,9,15, a round drafts the shortest and goes on to '
             'each next one while the head is still confident in its drafts (--spec-confidence): prose keeps few '
             'drafts however many it is given, code and rewrites many. Inkling 2\'s block drafter: a round hands the '
             'target as many of its drafts as the head\'s confidence in them is worth, up to K (at most 7), or one '
             'of the counts listed. One more step shape to compile per length',
    )
    ap.set_defaults(spec_lengths=None)
    ap.add_argument(
        '--spec-confidence',
        type=float,
        default=None,
        metavar='P',
        help='with several --spec lengths: draft on to the next length while the head\'s probability of its drafts so '
             'far is at least P (default 0.9; 0 always drafts the longest, 1 the shortest)',
    )
    ap.add_argument(
        '--draft-vocab',
        type=int,
        default=0,
        metavar='N',
        help='draft with an output head restricted to the first N token ids (0 = full vocabulary)',
    )
    ap.add_argument(
        '--lookup',
        type=int,
        default=0,
        metavar='N',
        help='prompt-lookup drafting first: when the last N tokens occurred earlier in the context, draft what '
             'followed them there (else the MTP head, with --spec); 0 = off',
    )
    ap.add_argument(
        '--lookup-k',
        type=int,
        default=3,
        metavar='K',
        help='prompt-lookup draft length (at least --spec\'s); more than the head\'s pays on copies (15 is 2.8x the '
             'head alone on a file rewrite with the 27B), and compiles a verify step of its own; keep K + 1 <= 16',
    )
    ap.add_argument(
        '--cache-dir',
        default=None,
        help='directory for the finished-parameter cache (paramcache.py) and compile artifacts, e.g. ./.cache/qwen',
    )
    ap.add_argument(
        '--triton-tuned',
        default=None,
        help='JSON from entrypoints/tune with per-shape GEMV launch configs, e.g. ./.cache/qwen/gemv-int4.json',
    )
    ap.add_argument(
        '--compile',
        action='store_true',
        help='torch.compile the captured steps (fuses the small ops between the big kernels); slow first run',
    )
    ap.add_argument(
        '--kv-dtype',
        choices=['bf16', 'fp8'],
        default='bf16',
        help='KV cache format (torch): bf16 (64 KB per position on the 27B) or fp8 e4m3 codes with per-position '
             'scales (32 KB) -- half the memory for the live buffers and for prefix snapshots, measured by kl',
    )
    ap.add_argument(
        '--capacity',
        type=int,
        default=32768,
        help='decode buffer length (KV positions), rounded up to a power of two; the captured / compiled steps are '
             'specific to it, so pin it to the longest context you will run (the model supports 262144: 17 GB of KV '
             'for the 27B at bf16, 8.6 GB at --kv-dtype fp8, plus the same again per prefix-cache snapshot of a '
             'full context). Attention only reads the positions in use, so a large capacity costs memory, not time',
    )
    ap.add_argument(
        '--expert-cache-gib',
        type=float,
        default=None,
        metavar='GIB',
        help='keep microscaled MoE experts in host RAM with a GPU LRU cache of GIB GiB (torch; < 0 auto-sizes from '
             'free VRAM; default: keep all experts resident on device)',
    )
    ap.add_argument(
        '--quant-native',
        action='store_true',
        help='run the quantizer scale search on the accelerator (torch: much faster uncached loads, not byte-identical '
             'across machines)',
    )


def load_model(
        args: argparse.Namespace,
        policy: str = 'uniform',
        quant_search: bool = True,
) -> tuple[ta.Any, ta.Any, Tokenizer, Qwen35]:
    """(ops, source, tokenizer, model) from the options above (and the quantization recipe, see load_qwen35)."""

    try:
        ops = make_ops(
            args.backend,
            args.device,
            kv_dtype=getattr(args, 'kv_dtype', 'bf16'),
            compile=args.compile,
            compile_cache_dir=args.cache_dir,
            triton_tuned=args.triton_tuned,
            expert_cache_gib=getattr(args, 'expert_cache_gib', None),
            quant_native=getattr(args, 'quant_native', False),
        )
    except ValueError as e:
        raise SystemExit(str(e)) from None
    dtype = args.dtype or default_dtype(ops)
    src = open_source(args.model)
    print(f'[model] {src.config.summary()}')
    tok = Tokenizer.from_spec(src.tokenizer_spec)
    t0 = time.time()
    model = load_qwen35(
        src,
        ops,
        dtype=dtype,
        quant=args.quant,
        mtp=args.spec > 0,
        cache_dir=args.cache_dir,
        policy=policy,
        quant_search=quant_search,
    )
    print(f'[model] loaded on {ops.name} as {dtype} in {time.time() - t0:.1f}s')
    return ops, src, tok, model
