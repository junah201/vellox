# Vellox

<a href="https://pypi.org/project/vellox">
    <img src="https://badge.fury.io/py/vellox.svg" alt="Package version">
</a>
<img alt="PyPI - Python Version" src="https://img.shields.io/pypi/pyversions/vellox.svg?style=flat-square">

Vellox is an adapter for running [ASGI](https://asgi.readthedocs.io/en/latest) applications in GCP Cloud Functions.

## Requirements

Python 3.10+

## Installation

```bash
pip install vellox
```

## Example

```python
from vellox import Vellox


async def app(scope, receive, send):
    await send(
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [[b"content-type", b"text/plain; charset=utf-8"]],
        }
    )
    await send({"type": "http.response.body", "body": b"Hello, world!"})


vellox = Vellox(app=app, lifespan="off")


def handler(request):
    return vellox(request)
```

Or using a framework:

```python
from fastapi import FastAPI
from vellox import Vellox

app = FastAPI()


@app.get("/")
def read_root():
    return {"Hello": "World"}


@app.get("/items/{item_id}")
def read_item(item_id: int, q: str = None):
    return {"item_id": item_id, "q": q}


vellox = Vellox(app=app, lifespan="off")


def handler(request):
    return vellox(request)
```

## Acknowledgements

Vellox is a fork of [Mangum](https://github.com/Kludex/mangum), an ASGI adapter for AWS Lambda created by Jordan Eremieff.

The commit history up to and including [`6086c26`](https://github.com/junah201/vellox/commit/6086c26) comes from Mangum. Issue and pull request numbers in those commit messages refer to [Kludex/mangum](https://github.com/Kludex/mangum), not to this repository. For example, `#277` in those commits means [Kludex/mangum#277](https://github.com/Kludex/mangum/pull/277).
