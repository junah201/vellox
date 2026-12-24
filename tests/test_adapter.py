import warnings

import flask
import pytest

from vellox import Vellox
from vellox.adapter import DEFAULT_TEXT_MIME_TYPES
from vellox.exceptions import ConfigurationError


async def app(scope, receive, send): ...


def test_default_settings():
    handler = Vellox(app)

    assert handler.lifespan == "auto"
    assert handler.config["base_path"] == "/"
    assert sorted(handler.config["text_mime_types"]) == sorted(DEFAULT_TEXT_MIME_TYPES)
    assert handler.config["exclude_headers"] == []


@pytest.mark.parametrize(
    "arguments,message",
    [
        (
            {"lifespan": "unknown"},
            "Invalid argument supplied for `lifespan`. Choices are: auto|on|off",
        ),
    ],
)
def test_invalid_options(arguments, message):
    with pytest.raises(ConfigurationError) as exc:
        Vellox(app, **arguments)

    assert str(exc.value) == message


@pytest.mark.parametrize("text_mime_types", [["text/"], []])
def test_text_mime_types_is_deprecated(text_mime_types):
    with pytest.warns(DeprecationWarning, match="text_mime_types") as record:
        Vellox(app, text_mime_types=text_mime_types)

    assert len(record) == 1
    # The warning points at the caller, not at vellox itself.
    assert record[0].filename == __file__


def test_default_settings_do_not_warn():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        Vellox(app)


def test_handler_method_is_deprecated_but_handles_request():
    async def ok_app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    handler = Vellox(ok_app, lifespan="off")

    with pytest.warns(DeprecationWarning, match="entrypoint") as record:
        response = handler.handler(flask.Request.from_values(path="/"))

    assert record[0].filename == __file__

    assert response.status_code == 200
    assert response.get_data() == b"ok"
