import os
import types

from omcore import dataclasses as dc
from omcore import inject as inj
from omllm import llm
from omllm.core.apikeys import ApiKeyResolverImpl
from omllm.core.registry import globals as reg

from .docker.inject import bind_docker
from .drivers.inject import bind_drivers
from .hub.inject import HubConfig
from .hub.inject import bind_hub
from .hub.summarizer import HeuristicTurnSummarizer
from .hub.summarizer import LlmTurnSummarizer
from .hub.summarizer import TurnSummarizer
from .server.inject import ServerConfig
from .server.inject import bind_server
from .telegram.inject import TelegramConfig
from .telegram.inject import bind_telegram
from .tui.inject import TuiConfig
from .tui.inject import bind_tui
from .web.inject import bind_web


##


@dc.dataclass(frozen=True, kw_only=True)
class MuxAppConfig:
    hub: HubConfig = HubConfig()
    server: ServerConfig | None = None
    enable_web: bool = False
    tui: TuiConfig | None = None
    telegram: TelegramConfig | None = None
    summarize_model: str | None = None


def _build_llm_summarizer(model_id: str) -> TurnSummarizer:
    model = llm.manifest_model_catalog()[model_id].model()
    backend_cls = reg.get_registry_cls(llm.ImmediateBackend, model.backend_)
    resolver = ApiKeyResolverImpl(environ=types.MappingProxyType(os.environ))
    api_key = resolver.resolve_first_api_key(model.api_keys or ())
    backend = backend_cls(model, api_key=api_key)
    return LlmTurnSummarizer(backend, fallback=HeuristicTurnSummarizer())


def bind_mux(config: MuxAppConfig = MuxAppConfig()) -> inj.Elements:
    """Top-level dependency injection composition root for `omllm.mux`."""

    els: list[inj.Elemental] = [
        bind_docker(),
        bind_drivers(),
        bind_hub(config.hub),
    ]

    if config.summarize_model is not None:
        model_id = config.summarize_model
        els.append(inj.override(
            inj.bind(TurnSummarizer, to_fn=lambda: _build_llm_summarizer(model_id), singleton=True),
        ))

    if config.server is not None:
        els.append(bind_server(config.server))

    if config.enable_web:
        els.append(bind_web())

    if config.tui is not None:
        els.append(bind_tui(config.tui))

    if config.telegram is not None:
        els.append(bind_telegram(config.telegram))

    return inj.as_elements(*els)
