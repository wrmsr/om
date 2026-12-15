from omcore import inject as inj

from ..hub.drivers import DriverFactory
from .factory import StandardDriverFactory


##


def bind_drivers() -> inj.Elements:
    return inj.as_elements(
        inj.bind(StandardDriverFactory, singleton=True),
        inj.bind(DriverFactory, to_key=StandardDriverFactory),
    )
