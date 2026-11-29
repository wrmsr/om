"""
Injectable registry of draft-head sources: which `DraftSource` wraps a model's `DraftHead` (core/draftheads.py),
dispatched by the head's type. Families contribute their entries through `spec/inject.py`; the default hand-assembled
helper lives in `spec/registry.py`.
"""
import typing as ta

from omcore import dataclasses as dc

from ..core.draftheads import DraftHead
from ..core.model import Qwen35
from ..decode.drafts import DraftSource
from ..decode.processors import LogitProcessor
from ..decode.sampling import Sampler


##


@dc.dataclass(frozen=True)
class DraftRequest:
    """Parameters passed to a draft-head factory when building a generation's `DraftSource`."""

    model: Qwen35
    sampler: Sampler
    processor: LogitProcessor
    k: int | ta.Sequence[int]
    draft_vocab: int = 0
    confidence: float | None = None


@dc.dataclass(frozen=True)
class DraftSourceEntry:
    """One `DraftHead` subclass and the factory that builds its `DraftSource`."""

    head_cls: type[DraftHead]
    factory: ta.Callable[[DraftRequest], DraftSource]


class DraftSourceRegistry:
    """Resolves a model's loaded `DraftHead` to a `DraftSource` from registered entries."""

    def __init__(self, entries: ta.Iterable[DraftSourceEntry]) -> None:
        super().__init__()

        by_head: dict[type[DraftHead], ta.Callable[[DraftRequest], DraftSource]] = {}
        for entry in entries:
            prev = by_head.get(entry.head_cls)
            if prev is not None and prev is not entry.factory:
                raise ValueError(f'conflicting draft sources for {entry.head_cls.__name__}')
            by_head[entry.head_cls] = entry.factory
        self._by_head = by_head

    def make(self, req: DraftRequest) -> DraftSource:
        head = req.model.mtp
        if head is None:
            raise ValueError('no draft head loaded')

        for cls in type(head).__mro__:
            factory = self._by_head.get(cls)
            if factory is not None:
                return factory(req)

        raise TypeError(f'no draft source for a {type(head).__name__}')
