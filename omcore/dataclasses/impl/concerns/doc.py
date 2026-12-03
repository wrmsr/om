import annotationlib
import inspect

from ..processing.base import Processor
from ..processing.phases import ProcessorPhase
from ..processing.registry import register_processor_type


##


# A non-data descriptor to autogenerate class docstring from the signature of its __init__ method on demand. The primary
# reason is to be able to lazy import `inspect` module.
class _AutoDocstring:
    def __get__(self, _obj, cls):
        try:
            # In some cases fetching a signature is not possible. But, we surely should not fail in this case.
            text_sig = str(inspect.signature(
                cls,
                annotation_format=annotationlib.Format.FORWARDREF,
            )).replace(' -> None', '')
        except TypeError, ValueError:
            text_sig = ''

        doc = cls.__name__ + text_sig
        setattr(cls, '__doc__', doc)
        return doc


_AUTO_DOCSTRING = _AutoDocstring()


##


@register_processor_type(phase=ProcessorPhase.POST_GENERATION)
class DocProcessor(Processor):
    def process(self, cls: type) -> type:
        # FIXME: doesn't update doc in subclasses lol, as per stdlib
        if getattr(cls, '__doc__'):
            return cls

        cls.__doc__ = _AUTO_DOCSTRING  # type: ignore
        return cls
