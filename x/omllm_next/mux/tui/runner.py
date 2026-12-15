import asyncio
import contextlib

from omdev import minitui as mt

from .app import MuxTuiApp
from .backend import TuiBackend


##


async def run_tui(backend: TuiBackend) -> None:
    """Run the fullscreen `omllm.mux` TUI until quit."""

    driver = mt.AsyncioDriver(
        mt.AltSurface(kitty_keys=True),
        app_handles_eof=True,
    )
    bg_tasks: set[asyncio.Task] = set()

    def schedule(coro) -> None:
        task = asyncio.create_task(coro)
        bg_tasks.add(task)
        task.add_done_callback(bg_tasks.discard)

    app = MuxTuiApp(
        backend,
        on_invalidate=driver.invalidate,
        on_quit=driver.stop,
        schedule_task=schedule,
    )

    await app.refresh_initial()
    stop_pump = await backend.start_event_pump(
        after=app.state.last_seq,
        on_event=app.on_event_envelope,
    )
    timer = driver.timers.call_every(0.15, app.tick_spinner)

    try:
        await driver.run(app)
    finally:
        timer.cancel()
        await stop_pump()
        for t in list(bg_tasks):
            t.cancel()
        if bg_tasks:
            with contextlib.suppress(BaseException):
                await asyncio.gather(*bg_tasks, return_exceptions=True)
