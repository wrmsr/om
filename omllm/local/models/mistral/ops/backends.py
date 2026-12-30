"""Which implementation of the Mistral 5 operations a backend gets."""
from ....ops.base import Ops
from .base import MistralOps
from .torch import TorchMistralOps


##


MISTRAL_OPS_IMPLS: tuple[type[MistralOps], ...] = (TorchMistralOps,)


def mistral_ops(ops: Ops) -> MistralOps:
    """Mistral 5 operations for `ops`: Triton kernels on CUDA TorchOps, composed reference elsewhere."""

    return ops.extension(MistralOps, MISTRAL_OPS_IMPLS)
