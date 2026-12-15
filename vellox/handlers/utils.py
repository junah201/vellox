from __future__ import annotations

import flask

from vellox.types import Config


def get_server_and_port(request: flask.Request) -> tuple[str, int]:
    server_name = request.headers.get("host", "vellox")
    server_port = 80
    server = (server_name, int(server_port))

    return server


def strip_path(path: str, *, base_path: str) -> str:
    """Return the ASGI ``path``: the request path without ``base_path``.

    ``path`` must already be percent-decoded (as ``flask.Request.path`` is),
    so it is not decoded again here.
    """
    if not path:
        return "/"

    if base_path and base_path != "/":
        if not base_path.startswith("/"):
            base_path = f"/{base_path}"
        if path.startswith(base_path):
            path = path[len(base_path) :]

    return path


def handle_exclude_headers(
    headers: list[tuple[bytes, bytes]], config: Config
) -> list[tuple[str, str]]:
    finalized_headers = []
    for header_key, header_value in headers:
        header_key = header_key.decode()
        header_value = header_value.decode()
        if header_key.lower() in config["exclude_headers"]:
            continue
        finalized_headers.append((header_key, header_value))

    return finalized_headers
