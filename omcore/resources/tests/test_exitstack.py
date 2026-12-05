import contextlib
import typing as ta

import pytest

from ..exitstack import AsyncKeyedExitStack
from ..exitstack import KeyedExitStack


def test_key_reusable_after_early_exit() -> None:
    exits = []

    @contextlib.contextmanager
    def cm(value):
        yield value
        exits.append(value)

    with KeyedExitStack() as stack:
        assert stack.enter_context(cm(1), key='key') == 1
        stack.exit_keyed_context('key')
        assert exits == [1]

        assert stack.enter_context(cm(2), key='key') == 2

    assert exits == [1, 2]


@pytest.mark.asyncs('asyncio')
async def test_async_key_reusable_after_early_exit() -> None:
    exits = []

    @contextlib.asynccontextmanager
    async def cm(value):
        yield value
        exits.append(value)

    async with AsyncKeyedExitStack() as stack:
        assert await stack.enter_async_context(cm(1), key='key') == 1
        await stack.async_exit_keyed_context('key')
        assert exits == [1]

        assert await stack.enter_async_context(cm(2), key='key') == 2

    assert exits == [1, 2]


##


def test_enter_context_classmethod() -> None:
    result: list[ta.Any] = []

    class TestCM:
        @classmethod
        def __enter__(cls) -> str:
            result.append(('enter', cls))
            return 'val'

        @classmethod
        def __exit__(cls, *exc_details: object) -> None:
            result.append(('exit', cls, *exc_details))

    cm = TestCM()
    with KeyedExitStack() as stack:
        assert stack.enter_context(cm) == 'val'
        assert result == [('enter', TestCM)]
    assert result == [('enter', TestCM), ('exit', TestCM, None, None, None)]


def test_enter_context_staticmethod() -> None:
    result: list[ta.Any] = []

    class TestCM:
        @staticmethod
        def __enter__() -> str:
            result.append('enter')
            return 'val'

        @staticmethod
        def __exit__(*exc_details: object) -> None:
            result.append(('exit', *exc_details))

    cm = TestCM()
    with KeyedExitStack() as stack:
        assert stack.enter_context(cm) == 'val'
        assert result == ['enter']
    assert result == ['enter', ('exit', None, None, None)]


def test_enter_context_slots() -> None:
    result: list[ta.Any] = []

    class TestCM:
        __slots__ = ('__enter__', '__exit__')

        def __init__(self) -> None:
            def enter() -> str:
                result.append('enter')
                return 'val'

            def exit_(*exc_details: ta.Any) -> None:
                result.append(('exit', *exc_details))

            self.__enter__ = enter
            self.__exit__ = exit_

    cm = TestCM()
    with KeyedExitStack() as stack:
        assert stack.enter_context(cm, key='k') == 'val'
        assert result == ['enter']
        stack.exit_keyed_context('k')
        assert result == ['enter', ('exit', None, None, None)]


def test_enter_context_property_and_errors() -> None:
    result: list[ta.Any] = []

    class PropCM:
        @property
        def __enter__(self) -> ta.Callable[[], str]:
            def enter() -> str:
                result.append(('enter', self))
                return 'prop'
            return enter

        @property
        def __exit__(self) -> ta.Callable[..., None]:  # noqa: PLE0302, PYI036
            def exit_(*exc_details: ta.Any) -> None:
                result.append(('exit', self, *exc_details))
            return exit_

    cm: ta.Any = PropCM()
    with KeyedExitStack() as stack:
        assert stack.enter_context(cm) == 'prop'
        assert result == [('enter', cm)]
    assert result == [('enter', cm), ('exit', cm, None, None, None)]

    # Instance __dict__ attributes are ignored for special methods, matching `with`.
    class InstanceOnly:
        def __init__(self) -> None:
            self.__enter__ = lambda: None
            self.__exit__ = lambda *args: None

    class OnlyEnter:
        def __enter__(self) -> None:
            pass

    class OnlyExit:
        def __exit__(self, *args: object) -> None:
            pass

    with KeyedExitStack() as stack:
        for bad in (InstanceOnly(), OnlyEnter(), OnlyExit()):
            with pytest.raises(TypeError, match='context manager protocol'):
                stack.enter_context(bad)  # type: ignore[arg-type]


##


@pytest.mark.asyncs('asyncio')
async def test_enter_async_context_classmethod() -> None:
    result: list[ta.Any] = []

    class TestCM:
        @classmethod
        async def __aenter__(cls) -> str:
            result.append(('enter', cls))
            return 'val'

        @classmethod
        async def __aexit__(cls, *exc_details: object) -> None:
            result.append(('exit', cls, *exc_details))

    cm = TestCM()
    async with AsyncKeyedExitStack() as stack:
        assert await stack.enter_async_context(cm) == 'val'
        assert result == [('enter', TestCM)]
    assert result == [('enter', TestCM), ('exit', TestCM, None, None, None)]


@pytest.mark.asyncs('asyncio')
async def test_enter_async_context_staticmethod() -> None:
    result: list[ta.Any] = []

    class TestCM:
        @staticmethod
        async def __aenter__() -> str:
            result.append('enter')
            return 'val'

        @staticmethod
        async def __aexit__(*exc_details: object) -> None:
            result.append(('exit', *exc_details))

    cm = TestCM()
    async with AsyncKeyedExitStack() as stack:
        assert await stack.enter_async_context(cm) == 'val'
        assert result == ['enter']
    assert result == ['enter', ('exit', None, None, None)]


@pytest.mark.asyncs('asyncio')
async def test_enter_async_context_slots() -> None:
    result: list[ta.Any] = []

    class TestCM:
        __slots__ = ('__aenter__', '__aexit__')

        def __init__(self) -> None:
            async def enter() -> str:
                result.append('enter')
                return 'val'

            async def exit_(*exc_details: ta.Any) -> None:
                result.append(('exit', *exc_details))

            self.__aenter__ = enter
            self.__aexit__ = exit_

    cm = TestCM()
    async with AsyncKeyedExitStack() as stack:
        assert await stack.enter_async_context(cm, key='k') == 'val'
        assert result == ['enter']
        await stack.async_exit_keyed_context('k')
        assert result == ['enter', ('exit', None, None, None)]


@pytest.mark.asyncs('asyncio')
async def test_enter_async_context_property_and_errors() -> None:
    result: list[ta.Any] = []

    class PropCM:
        @property
        def __aenter__(self) -> ta.Callable[[], ta.Awaitable[str]]:
            async def enter() -> str:
                result.append(('enter', self))
                return 'prop'
            return enter

        @property
        def __aexit__(self) -> ta.Callable[..., ta.Awaitable[None]]:  # noqa: PLE0302
            async def exit_(*exc_details: ta.Any) -> None:
                result.append(('exit', self, *exc_details))
            return exit_

    cm: ta.Any = PropCM()
    async with AsyncKeyedExitStack() as stack:
        assert await stack.enter_async_context(cm) == 'prop'
        assert result == [('enter', cm)]
    assert result == [('enter', cm), ('exit', cm, None, None, None)]

    class InstanceOnly:
        def __init__(self) -> None:
            async def enter() -> None:
                pass

            async def exit_(*args: ta.Any) -> None:
                pass

            self.__aenter__ = enter
            self.__aexit__ = exit_

    class OnlyAEnter:
        async def __aenter__(self) -> None:
            pass

    class OnlyAExit:
        async def __aexit__(self, *args: object) -> None:
            pass

    async with AsyncKeyedExitStack() as stack:
        for bad in (InstanceOnly(), OnlyAEnter(), OnlyAExit()):
            with pytest.raises(TypeError, match='asynchronous context manager protocol'):
                await stack.enter_async_context(bad)  # type: ignore[arg-type]
