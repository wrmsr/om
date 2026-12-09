import os

from omcore import dataclasses as dc
from omcore import inject as inj

from ..hub.hub import MuxHub
from ..server.client import MuxHttpClient
from .backend import DirectHubTuiBackend
from .backend import RemoteHttpTuiBackend
from .backend import TuiBackend


##


@dc.dataclass(frozen=True, kw_only=True)
class TuiConfig:
    attach_url: str | None = None
    attach_token: str = ''
    default_cwd: str | None = None


def _provide_remote_backend(config: TuiConfig) -> TuiBackend:
    url = config.attach_url or 'http://127.0.0.1:8089'
    client = MuxHttpClient(url, token=config.attach_token)
    return RemoteHttpTuiBackend(client, default_cwd=config.default_cwd or os.getcwd())


def _provide_direct_backend(hub: MuxHub, config: TuiConfig) -> TuiBackend:
    return DirectHubTuiBackend(hub, default_cwd=config.default_cwd or os.getcwd())


def bind_tui(config: TuiConfig = TuiConfig()) -> inj.Elements:
    if config.attach_url is not None:
        return inj.as_elements(
            inj.bind(config),
            inj.bind(TuiBackend, to_fn=_provide_remote_backend, singleton=True),
        )
    return inj.as_elements(
        inj.bind(config),
        inj.bind(TuiBackend, to_fn=_provide_direct_backend, singleton=True),
    )
