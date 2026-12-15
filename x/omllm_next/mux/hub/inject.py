from omcore import dataclasses as dc
from omcore import inject as inj

from .eventlog import MuxEventLog
from .hub import MuxHub
from .presets import PresetRegistry
from .store import FsMuxStore
from .store import InMemoryMuxStore
from .store import MuxStore
from .summarizer import HeuristicTurnSummarizer
from .summarizer import TurnSummarizer


##


@dc.dataclass(frozen=True, kw_only=True)
class HubConfig:
    store_dir: str | None = None
    max_event_log_entries: int = 50_000


def _provide_store(config: HubConfig) -> MuxStore:
    if config.store_dir is not None:
        return FsMuxStore(config.store_dir)
    return InMemoryMuxStore()


def _provide_event_log(config: HubConfig) -> MuxEventLog:
    return MuxEventLog(max_entries=config.max_event_log_entries)


def bind_hub(config: HubConfig = HubConfig()) -> inj.Elements:
    return inj.as_elements(
        inj.bind(config),
        inj.bind(MuxStore, to_fn=_provide_store, singleton=True),
        inj.bind(MuxEventLog, to_fn=_provide_event_log, singleton=True),
        inj.bind(PresetRegistry, singleton=True),
        inj.bind(HeuristicTurnSummarizer, singleton=True),
        inj.bind(TurnSummarizer, to_key=HeuristicTurnSummarizer),
        inj.bind(MuxHub, singleton=True),
    )
