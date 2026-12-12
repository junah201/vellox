import asyncio
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI

from vellox import Vellox
from vellox.event_loop import close_event_loops

REQUEST = {"method": "GET", "path": "/"}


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
