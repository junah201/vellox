from __future__ import annotations

import logging
import warnings
from collections.abc import Callable
from contextlib import ExitStack
from itertools import chain

import flask

from vellox.exceptions import ConfigurationError
from vellox.handlers import GCP
from vellox.protocols import HTTPCycle, LifespanCycle
from vellox.types import (
    ASGI,
    Config,
    Handler,
    LifespanMode,
)

logger = logging.getLogger("vellox")


HANDLERS: list[type[Handler]] = [GCP]

DEFAULT_TEXT_MIME_TYPES: list[str] = [
    "text/",
    "application/json",
    "application/javascript",
    "application/xml",
    "application/vnd.api+json",
    "application/vnd.oai.openapi",
]


class Vellox:
    def __init__(
        self,
        app: ASGI,
        lifespan: LifespanMode = "auto",
        base_path: str = "/",
        custom_handlers: list[type[Handler]] | None = None,
        text_mime_types: list[str] | None = None,
        exclude_headers: list[str] | None = None,
    ) -> None:
        if lifespan not in ("auto", "on", "off"):
            raise ConfigurationError(
                "Invalid argument supplied for `lifespan`. Choices are: auto|on|off"
            )

        if text_mime_types is not None:
            warnings.warn(
                "`text_mime_types` has no effect on responses and will be removed in "
                "a future release.",
                DeprecationWarning,
                stacklevel=2,
            )

        self.app = app
        self.lifespan = lifespan
        self.custom_handlers = custom_handlers or []
        exclude_headers = exclude_headers or []
        self.config = Config(
            base_path=base_path or "/",
            text_mime_types=text_mime_types or [*DEFAULT_TEXT_MIME_TYPES],
            exclude_headers=[header.lower() for header in exclude_headers],
        )

    def infer(self, request: flask.Request) -> Handler:
        for handler_cls in chain(self.custom_handlers, HANDLERS):
            if handler_cls.infer(request, self.config):
                return handler_cls(request, self.config)
        raise RuntimeError(
            "The adapter was unable to infer a handler to use for the event. This "
            "is likely related to how the GCP Cloud Functions was invoked. (Are you "
            "testing locally? Make sure the request payload is valid for a "
            "supported handler.)"
        )  # pragma: no cover

    def handler(self, request: flask.Request) -> flask.Response:
        warnings.warn(
            "`Vellox.handler()` is deprecated and will be removed in a future "
            "release. Call the instance directly, or create the function's entry "
            "point with `vellox.entrypoint()`.",
            DeprecationWarning,
            stacklevel=2,
        )
        return self.__call__(request)

    def __call__(self, request: flask.Request) -> flask.Response:
        handler = self.infer(request)
        with ExitStack() as stack:
            lifespan_cycle = None
            if self.lifespan in ("auto", "on"):
                lifespan_cycle = LifespanCycle(self.app, self.lifespan)
                stack.enter_context(lifespan_cycle)

            scope = handler.scope
            if lifespan_cycle is not None:
                scope["state"] = lifespan_cycle.app_state.copy()
            http_cycle = HTTPCycle(scope, handler.body)
            http_response = http_cycle(self.app)

            return handler(http_response)

        assert False, "unreachable"  # pragma: no cover


def entrypoint(
    app: ASGI,
    *,
    lifespan: LifespanMode = "auto",
    base_path: str = "/",
    custom_handlers: list[type[Handler]] | None = None,
    exclude_headers: list[str] | None = None,
) -> Callable[[flask.Request], flask.Response]:
    """Create a Cloud Functions entry point for an ASGI application."""
    adapter = Vellox(
        app,
        lifespan=lifespan,
        base_path=base_path,
        custom_handlers=custom_handlers,
        exclude_headers=exclude_headers,
    )

    # functions-framework rejects targets that are not plain functions, such as
    # Vellox instances and bound methods.
    def handler(request: flask.Request) -> flask.Response:
        return adapter(request)

    return handler
