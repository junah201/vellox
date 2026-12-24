import inspect

import flask
import pytest
from functions_framework import create_app

from vellox import Vellox, entrypoint
from vellox.exceptions import ConfigurationError

MAIN = """
from fastapi import FastAPI

from vellox import entrypoint

app = FastAPI()


@app.get("/items/{item_id}")
def read_item(item_id: int):
    return {"item_id": item_id}


handler = entrypoint(app)
"""


def test_functions_framework_serves_entrypoint(tmp_path):
    source = tmp_path / "main.py"
    source.write_text(MAIN)

    client = create_app("handler", str(source)).test_client()
    response = client.get("/items/3")

    assert response.status_code == 200
    assert response.get_json() == {"item_id": 3}


def test_options_are_applied():
    scopes = []

    # lifespan="off" keeps the app from receiving a lifespan scope.
    async def app(scope, receive, send):
        scopes.append(scope)
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"x-keep", b"1"), (b"x-drop", b"1")],
            }
        )
        await send({"type": "http.response.body", "body": b""})

    handler = entrypoint(
        app, lifespan="off", base_path="/api", exclude_headers=["X-Drop"]
    )
    response = handler(flask.Request.from_values(path="/api/items"))

    assert [(scope["type"], scope["path"]) for scope in scopes] == [("http", "/items")]
    assert "X-Keep" in response.headers
    assert "X-Drop" not in response.headers


def test_invalid_options_fail_when_created():
    async def app(scope, receive, send): ...

    with pytest.raises(ConfigurationError):
        entrypoint(app, lifespan="unknown")


def test_options_match_vellox():
    vellox = dict(inspect.signature(Vellox).parameters)
    del vellox["text_mime_types"]  # Deprecated, so entrypoint() leaves it out.
    options = inspect.signature(entrypoint).parameters

    assert {name: p.default for name, p in options.items()} == {
        name: p.default for name, p in vellox.items()
    }
