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


NON_ASCII_VALUES = [
    pytest.param("café".encode(), id="utf8-latin"),
    pytest.param("한글".encode(), id="utf8-hangul"),
    pytest.param(b"caf\xe9", id="latin1"),
    pytest.param(b"\xff\xfe", id="invalid-utf8"),
]


@pytest.mark.parametrize("sent", NON_ASCII_VALUES)
def test_non_ascii_request_header_reaches_app_unchanged(sent):
    received = {}

    async def app(scope, receive, send):
        received.update(dict(scope["headers"]))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    # A WSGI server passes header bytes to the app as latin-1 strings (PEP 3333).
    request = flask.Request.from_values(
        path="/", headers={"X-Name": sent.decode("latin-1")}
    )
    Vellox(app, lifespan="off")(request)

    assert received[b"x-name"] == sent


@pytest.mark.parametrize("sent", NON_ASCII_VALUES)
def test_non_ascii_response_header_reaches_client_unchanged(sent):
    app = make_app([(b"x-name", sent)])

    response = call(app)

    assert response.status_code == 200
    # A WSGI server encodes header strings as latin-1 to write them (PEP 3333).
    assert response.headers["X-Name"].encode("latin-1") == sent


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
