# HTTP

## Configuring binary responses

Binary responses are determined using the `Content-Type` and `Content-Encoding` headers from the event request and a list of text MIME types.

### Compression

If the `Content-Encoding` header is set to `gzip` or `br`, then a binary response will be returned regardless of MIME type.

## Header encoding

Header names and values pass between the WSGI server and the ASGI application as the same bytes. Following PEP 3333, vellox encodes request header strings as latin-1 to build the ASGI scope, and decodes response header bytes as latin-1 before handing them to Flask, so bytes outside ASCII are neither changed nor rejected.

On GCP, the Google Front End drops response headers whose values contain bytes above `0x7F`, so such headers do not reach the client even though the response itself is sent. Keep response header values ASCII, for example by percent-encoding them, if clients need to read them.

## State machine

The `HTTPCycle` is used by the adapter to communicate message events between the application and GCP. It is a state machine that handles the entire ASGI request and response cycle.

### HTTPCycle

::: vellox.protocols.http.HTTPCycle
    :docstring:
    :members: run receive send

### HTTPCycleState

::: vellox.protocols.http.HTTPCycleState
    :docstring:
