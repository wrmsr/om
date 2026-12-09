from omcore import dataclasses as dc
from omcore import inject as inj

from ..hub.hub import MuxHub
from .bridge import TelegramBridgeConfig
from .bridge import TelegramMuxBridge
from .client import HttpTelegramApiClient
from .client import TelegramApiClient


##


@dc.dataclass(frozen=True, kw_only=True)
class TelegramConfig:
    bot_token: str
    bridge: TelegramBridgeConfig = TelegramBridgeConfig()
    base_url: str = HttpTelegramApiClient.DEFAULT_BASE_URL


def _provide_api_client(config: TelegramConfig) -> TelegramApiClient:
    return HttpTelegramApiClient(
        config.bot_token,
        base_url=config.base_url,
    )


def _provide_bridge(
        hub: MuxHub,
        client: TelegramApiClient,
        config: TelegramConfig,
) -> TelegramMuxBridge:
    return TelegramMuxBridge(
        hub=hub,
        client=client,
        config=config.bridge,
    )


def bind_telegram(config: TelegramConfig) -> inj.Elements:
    return inj.as_elements(
        inj.bind(config),
        inj.bind(TelegramApiClient, to_fn=_provide_api_client, singleton=True),
        inj.bind(TelegramMuxBridge, to_fn=_provide_bridge, singleton=True),
    )
