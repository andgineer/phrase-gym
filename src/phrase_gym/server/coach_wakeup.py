import asyncio
import threading
from collections.abc import Awaitable, Callable


class CoachWakeup:
    """Lets a waiting Coach claim new work as soon as it is queued instead of polling."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._waiters: set[tuple[asyncio.AbstractEventLoop, asyncio.Event]] = set()

    def notify(self) -> None:
        with self._lock:
            waiters = list(self._waiters)
        for loop, event in waiters:
            loop.call_soon_threadsafe(event.set)

    async def claim[T](self, check: Callable[[], Awaitable[T | None]], wait: float) -> T | None:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + wait
        while True:
            event = asyncio.Event()
            waiter = (loop, event)
            # Registering before the check means work queued during the check still wakes us.
            with self._lock:
                self._waiters.add(waiter)
            try:
                found = await check()
                remaining = deadline - loop.time()
                if found is not None or remaining <= 0:
                    return found
                try:
                    await asyncio.wait_for(event.wait(), remaining)
                except TimeoutError:
                    return await check()
            finally:
                with self._lock:
                    self._waiters.discard(waiter)
