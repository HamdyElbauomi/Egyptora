"""BE-002: an `async def` route runs on the event loop, so anything blocking inside it (a database query, bcrypt,
the model, reading a file) stalls every other request on that worker. Routes are plain `def` (FastAPI runs them
in worker threads). The one exception reads the request body asynchronously and hands the rest to a thread."""

import ast
from pathlib import Path

from fastapi.routing import APIRoute

from app.main import app

ALLOWED_ASYNC = {"paymob_webhook"}  # awaits request.json(), then run_in_threadpool(handle_paymob_callback, ...)


def test_no_async_route_does_blocking_work():
    async_routes = {r.endpoint.__name__ for r in app.routes if isinstance(r, APIRoute) and _is_async(r.endpoint)}
    assert async_routes <= ALLOWED_ASYNC, f"make these plain def: {sorted(async_routes - ALLOWED_ASYNC)}"


def test_the_webhook_only_awaits_the_body_and_the_thread():
    source = Path("app/modules/payments/router.py").read_text()
    fn = next(
        n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.AsyncFunctionDef) and n.name == "paymob_webhook"
    )
    awaited = sorted(ast.unparse(n.value.func) for n in ast.walk(fn) if isinstance(n, ast.Await))
    assert awaited == ["request.json", "run_in_threadpool"]


def _is_async(fn) -> bool:
    import inspect

    return inspect.iscoroutinefunction(fn)
