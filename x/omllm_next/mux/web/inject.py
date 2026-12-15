from omcore import inject as inj

from ..server.app import MuxStaticHandler
from ..server.inject import ServerConfig
from ..server.security import MuxAuthToken
from .static import MuxWebResources
from .static import MuxWebStaticHandler


##


def _provide_static_handler(
        resources: MuxWebResources,
        token: MuxAuthToken,
        config: ServerConfig,
) -> MuxWebStaticHandler:
    return MuxWebStaticHandler(
        resources=resources,
        token=token,
        no_auth=config.no_auth,
    )


def bind_web() -> inj.Elements:
    return inj.as_elements(
        inj.bind(MuxWebResources, singleton=True),
        inj.bind(MuxWebStaticHandler, to_fn=_provide_static_handler, singleton=True),
        inj.bind(MuxStaticHandler, to_key=MuxWebStaticHandler),
    )
