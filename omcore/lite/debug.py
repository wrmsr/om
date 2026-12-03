import inspect

from .cached import cached_nullary


##


@cached_nullary
def is_debugger_attached() -> bool:
    return any(frame[1].endswith(('pydevd.py', 'pydevd_runpy.py')) for frame in inspect.stack())
