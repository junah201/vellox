# Adapter

The heart of Vellex is the adapter class. It is a configurable wrapper that allows any [ASGI](https://asgi.readthedocs.io/en/latest) application (or framework) to run in [GCP Cloud Functions](https://cloud.google.com/functions) deployment. The adapter accepts a number of keyword arguments to configure settings related to HTTP responses, ASGI lifespan, and Base path configuration.

```python
vellox = Vellox(
    app,
    lifespan="auto",
    base_path="/",
    custom_handlers=None,
    exclude_headers=None
)
```

All arguments are optional.

**Deprecated:** `text_mime_types` has no effect on responses and will be removed in a future release. Passing it emits a `DeprecationWarning`.

## Configuring an adapter instance

::: vellox.adapter.Vellox
    :docstring:

## Creating an Cloud Functions handler

The adapter can be used to wrap any application without referencing the underlying methods. `entrypoint()` returns a function to deploy as the [Cloud Functions](https://cloud.google.com/functions) entry point. It accepts the same options as `Vellox`, except for the deprecated `text_mime_types`.

```python
from fastapi import FastAPI
from vellox import entrypoint

app = FastAPI()


@app.get("/")
def read_root():
    return {"Hello": "World"}


@app.get("/items/{item_id}")
def read_item(item_id: int, q: str = None):
    return {"item_id": item_id, "q": q}

handler = entrypoint(app, lifespan="off")
```

Deploy it by name, for example with `--entry-point=handler`.

::: vellox.entrypoint
    :docstring:

### Custom request handling

To run your own code before or after the application, write the function yourself and call a `Vellox` instance in it. The instance cannot be the entry point itself, because functions-framework only accepts plain functions.

```python
vellox = Vellox(app)

def handler(request: flask.Request):
    if request.method not in ["GET", "POST"]:
        return "Method not allowed", 405

    return vellox(request)
```

**Deprecated:** `Vellox.handler()` does the same as calling the instance and will be removed in a future release. Calling it emits a `DeprecationWarning`.

## Retrieving the AWS event and context

The [GCP Cloud Functions](https://cloud.google.com/functions) handler `request` arguments are made available to an ASGI application in the ASGI connection scope.

```python
scope['flask.request']
```

For example, if you're using FastAPI it can be retrieved from the `scope` attribute of the request object.

```python
from fastapi import FastAPI
from vellox import entrypoint
from starlette.requests import Request

app = FastAPI()


@app.get("/")
def hello(request: Request):
    return {"aws_event": request.scope['flask.request']}

handler = entrypoint(app)
```
