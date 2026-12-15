import flask
import pytest

from vellox import Vellox


def get_scope(request: flask.Request, **kwargs) -> dict:
    received = {}

    async def app(scope, receive, send):
        received.update(scope)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    Vellox(app, lifespan="off", **kwargs)(request)
    return received


@pytest.mark.parametrize(
    "request_path,expected_path",
    [
        ("/plain", "/plain"),
        ("/a%20b", "/a b"),
        ("/a%2520b", "/a%20b"),
        ("/a%252Fb", "/a%2Fb"),
        ("/%2525", "/%25"),
        ("/caf%C3%A9", "/café"),
        ("/caf%25C3%25A9", "/caf%C3%A9"),
    ],
)
def test_path_is_decoded_once(request_path, expected_path):
    scope = get_scope(flask.Request.from_values(path=request_path))

    assert scope["path"] == expected_path


@pytest.mark.parametrize("base_path", ["/api", "api"])
def test_path_is_decoded_once_with_base_path(base_path):
    request = flask.Request.from_values(path="/api/a%2520b")

    scope = get_scope(request, base_path=base_path)

    assert scope["path"] == "/a%20b"
