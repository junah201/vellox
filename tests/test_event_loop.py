import asyncio
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

import pytest
from fastapi import FastAPI

from vellox import Vellox, event_loop
from vellox.event_loop import close_event_loops

REQUEST = {"method": "GET", "path": "/"}


# TODO: These tests reach into vellox.event_loop internals (_thread_local, _loops).
# Replace them with public helpers when the loop storage changes
# (for example, moving to asyncio.Runner after Python 3.10 support ends).
@pytest.fixture(autouse=True)
def fresh_event_loops():
    """Start each test with no loop set for the main thread."""
    close_event_loops()
    event_loop._thread_local.__dict__.clear()
    asyncio.set_event_loop(None)
    yield
    close_event_loops()
    event_loop._thread_local.__dict__.clear()
    asyncio.set_event_loop(None)


def loop_recording_app(loops):
    async def app(scope, receive, send):
        loops.append(asyncio.get_running_loop())
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    return app


@pytest.mark.parametrize("mock_flask_request", [REQUEST], indirect=True)
def test_loop_reused_across_requests_in_worker_thread(mock_flask_request):
    loops = []
    handler = Vellox(loop_recording_app(loops), lifespan="off")

    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(handler, mock_flask_request).result()
        pool.submit(handler, mock_flask_request).result()

    assert len(loops) == 2
    assert loops[0] is loops[1]
    assert not loops[0].is_closed()


@pytest.mark.parametrize("mock_flask_request", [REQUEST], indirect=True)
def test_close_event_loops_closes_created_loops(mock_flask_request):
    loops = []
    handler = Vellox(loop_recording_app(loops), lifespan="off")

    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(handler, mock_flask_request).result()
    handler(mock_flask_request)
    close_event_loops()

    assert len(loops) == 2
    assert all(loop.is_closed() for loop in loops)

    # Requests still work after the loops are closed.
    assert handler(mock_flask_request).status_code == 200
    assert not loops[2].is_closed()


@pytest.mark.parametrize("mock_flask_request", [REQUEST], indirect=True)
def test_loop_bound_globals_survive_requests(mock_flask_request):
    app = FastAPI()
    state = {}

    @app.get("/")
    async def root():
        if "loop" not in state:
            state["lock"] = asyncio.Lock()
            state["loop"] = asyncio.get_running_loop()
        fut = state["loop"].create_future()
        asyncio.get_running_loop().call_soon(fut.set_result, None)
        await fut
        return {}

    handler = Vellox(app, lifespan="off")

    assert [handler(mock_flask_request).status_code for _ in range(3)] == [200] * 3


def lifespan_app(loops, startups):
    @asynccontextmanager
    async def lifespan(app):
        loops.add(asyncio.get_running_loop())
        startups.append("startup")
        yield

    app = FastAPI(lifespan=lifespan)

    @app.get("/")
    async def root():
        loops.add(asyncio.get_running_loop())
        return {}

    return app


@pytest.mark.parametrize("mock_flask_request", [REQUEST], indirect=True)
@pytest.mark.parametrize("lifespan", ["auto", "on"])
def test_lifespan_reuses_one_loop_in_main_thread(mock_flask_request, lifespan):
    loops, startups = set(), []
    handler = Vellox(lifespan_app(loops, startups), lifespan=lifespan)

    assert [handler(mock_flask_request).status_code for _ in range(5)] == [200] * 5
    assert len(startups) == 5
    assert len(loops) == 1


@pytest.mark.parametrize("mock_flask_request", [REQUEST], indirect=True)
@pytest.mark.parametrize("lifespan", ["auto", "on"])
def test_lifespan_reuses_one_loop_in_worker_thread(mock_flask_request, lifespan):
    loops, startups = set(), []
    handler = Vellox(lifespan_app(loops, startups), lifespan=lifespan)

    with ThreadPoolExecutor(max_workers=1) as pool:
        codes = [
            pool.submit(handler, mock_flask_request).result().status_code
            for _ in range(5)
        ]

    assert codes == [200] * 5
    assert len(startups) == 5
    assert len(loops) == 1


FIRST_REQUEST_SCRIPT = """
import sys

import flask
from fastapi import FastAPI

from vellox import Vellox

app = FastAPI()
app.get("/")(lambda: {})
handler = Vellox(app, lifespan=sys.argv[1])
assert handler(flask.Request.from_values(path="/")).status_code == 200
"""


@pytest.mark.skipif(
    not ((3, 12) <= sys.version_info < (3, 14)),
    reason="Only Python 3.12 and 3.13 warn when there is no current event loop",
)
@pytest.mark.parametrize("lifespan", ["auto", "on", "off"])
def test_first_request_in_fresh_main_thread_does_not_warn(lifespan):
    # Needs a fresh interpreter: once set_event_loop() has been called,
    # asyncio.get_event_loop() raises instead of emitting the warning.
    result = subprocess.run(
        [
            sys.executable,
            "-W",
            "error:There is no current event loop:DeprecationWarning",
            "-c",
            FIRST_REQUEST_SCRIPT,
            lifespan,
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("mock_flask_request", [REQUEST], indirect=True)
def test_each_thread_gets_its_own_loop(mock_flask_request):
    loops = []
    handler = Vellox(loop_recording_app(loops), lifespan="off")
    loops_by_thread = {}
    barrier = threading.Barrier(2)

    def worker(name):
        barrier.wait()  # Make sure both threads are alive at the same time.
        handler(mock_flask_request)
        handler(mock_flask_request)
        loops_by_thread[name] = event_loop._thread_local.loop

    threads = [threading.Thread(target=worker, args=(name,)) for name in ("a", "b")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(loops) == 4
    assert set(loops) == set(loops_by_thread.values())
    assert loops_by_thread["a"] is not loops_by_thread["b"]


@pytest.mark.parametrize("mock_flask_request", [REQUEST], indirect=True)
def test_closed_loop_is_replaced(mock_flask_request):
    loops = []
    handler = Vellox(loop_recording_app(loops), lifespan="off")

    handler(mock_flask_request)
    first = loops[-1]
    first.close()

    assert handler(mock_flask_request).status_code == 200
    second = loops[-1]
    assert second is not first
    assert not second.is_closed()
    assert first not in event_loop._loops
    assert second in event_loop._loops
