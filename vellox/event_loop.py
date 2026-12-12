from __future__ import annotations

import asyncio
import atexit
import threading

_thread_local = threading.local()
_loops: set[asyncio.AbstractEventLoop] = set()


def get_event_loop() -> asyncio.AbstractEventLoop:
    """Returns this thread's event loop, reused across requests."""
    loop = getattr(_thread_local, "loop", None)
    if loop is None or loop.is_closed():
        _loops.discard(loop)
        loop = asyncio.new_event_loop()
        _thread_local.loop = loop
        _loops.add(loop)
    asyncio.set_event_loop(loop)
    return loop


# Worker threads (gunicorn gthread) live until exit; closing here avoids noisy GC of open loops.
@atexit.register
def close_event_loops() -> None:
    for loop in list(_loops):
        if not loop.is_running():
            loop.close()
            _loops.discard(loop)
