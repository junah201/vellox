import flask
import pytest

from vellox import Vellox


def make_app(headers):
    async def app(scope, receive, send):
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": headers,
            }
        )
        await send({"type": "http.response.body", "body": b""})

    return app


def call(app, **kwargs) -> flask.Response:
    handler = Vellox(app, lifespan="off", **kwargs)
    return handler(flask.Request.from_values(path="/"))


def test_repeated_set_cookie_headers_are_kept():
    app = make_app(
        [
            (b"set-cookie", b"a=1; Path=/"),
            (b"set-cookie", b"b=2; Path=/"),
            (b"set-cookie", b"c=3; Path=/"),
        ]
    )

    response = call(app)

    assert response.headers.getlist("Set-Cookie") == [
        "a=1; Path=/",
        "b=2; Path=/",
        "c=3; Path=/",
    ]


def test_repeated_headers_keep_their_order():
    app = make_app(
        [
            (b"x-multi", b"first"),
            (b"content-type", b"text/plain"),
            (b"x-multi", b"second"),
        ]
    )

    response = call(app)

    assert response.headers.getlist("X-Multi") == ["first", "second"]
    assert response.headers["Content-Type"] == "text/plain"


@pytest.mark.parametrize("header_name", [b"x-secret", b"X-Secret"])
def test_exclude_headers_removes_every_occurrence(header_name):
    app = make_app(
        [
            (header_name, b"1"),
            (b"x-keep", b"yes"),
            (header_name, b"2"),
        ]
    )

    response = call(app, exclude_headers=["X-Secret"])

    assert "X-Secret" not in response.headers
    assert response.headers.getlist("X-Keep") == ["yes"]
