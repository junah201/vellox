import asyncio
import logging

import flask

from vellox import Vellox


def call(app, request: flask.Request | None = None) -> flask.Response:
    handler = Vellox(app, lifespan="off")
    return handler(request or flask.Request.from_values(path="/"))


def test_error_before_response_start_returns_500(caplog):
    async def app(scope, receive, send):
        raise RuntimeError("boom")

    with caplog.at_level(logging.ERROR, logger="vellox.http"):
        response = call(app)

    assert response.status_code == 500
    assert response.get_data() == b"Internal Server Error"
    assert response.headers["Content-Type"] == "text/plain; charset=utf-8"
    assert "An error occurred running the application." in caplog.text
    assert "RuntimeError: boom" in caplog.text


def test_error_after_response_start_replaces_response_with_500():
    async def app(scope, receive, send):
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"x-partial", b"yes")],
            }
        )
        await send(
            {"type": "http.response.body", "body": b"partial", "more_body": True}
        )
        raise RuntimeError("boom")

    response = call(app)

    assert response.status_code == 500
    assert response.get_data() == b"Internal Server Error"
    assert "X-Partial" not in response.headers
    assert response.headers["Content-Type"] == "text/plain; charset=utf-8"


def test_error_after_response_complete_keeps_response():
    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": 201, "headers": []})
        await send({"type": "http.response.body", "body": b"done"})
        raise RuntimeError("boom")

    response = call(app)

    assert response.status_code == 201
    assert response.get_data() == b"done"


def test_app_receives_request_body_then_disconnect():
    messages = []

    async def app(scope, receive, send):
        messages.append(await receive())
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": messages[0]["body"]})
        # Fail fast instead of hanging if the disconnect is never queued.
        messages.append(await asyncio.wait_for(receive(), timeout=1))

    request = flask.Request.from_values(path="/", method="POST", data=b"hello")

    response = call(app, request)

    assert response.get_data() == b"hello"
    assert messages == [
        {"type": "http.request", "body": b"hello", "more_body": False},
        {"type": "http.disconnect"},
    ]
