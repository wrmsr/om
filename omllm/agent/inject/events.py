import typing as ta

from omcore import inject as inj
from omcore import lang

from ..types.events import Event
from ..types.events import EventSubscriber
from ..types.events import EventSubscribers


##


@lang.cached_function
def event_subscribers_binder() -> inj.ItemsBinderHelper[EventSubscriber]:
    return inj.items_binder_helper[EventSubscriber](EventSubscribers)


#


class HasOnAgentEvent(ta.Protocol):
    def on_agent_event(self, ev: Event) -> ta.Awaitable[None]: ...


def bind_on_agent_event_subscriber(cls: type[HasOnAgentEvent]) -> inj.Elements:
    return event_subscribers_binder().bind_item(to_fn=inj.target(o=cls)(lambda o: o.on_agent_event))


##


def bind_events() -> inj.Elements:
    lst: list[inj.Elemental] = []

    #

    lst.extend([
        event_subscribers_binder().bind_items_provider(singleton=True),
    ])

    #

    return inj.as_elements(*lst)
