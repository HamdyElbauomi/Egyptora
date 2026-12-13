"""Unexpected errors (REL-002). Owner: Person 1 (shared).

CatchErrors sits just outside the routes (inside CORS, so the browser can read the answer): an exception no route
handled is logged once, with its traceback and the request id, and the caller gets a JSON 500 in the same shape
as every other error ({"detail": ...}) plus the request id, so a user can quote it and support can find the log
line. Nothing about the error itself (message, SQL, file names) goes to the caller.
"""

import json
import logging

from app.core.logs import request_id, route_path

log = logging.getLogger("egyptora.errors")


def error_body(rid: str) -> dict:
    return {
        "detail": f"Something went wrong on our side. Please try again; if it keeps happening, quote code {rid}.",
        "request_id": rid,
    }


class CatchErrors:
    """Pure ASGI middleware: turns an unhandled exception into a logged, JSON 500."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def watch(message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, watch)
        except Exception:
            log.exception("unhandled error", extra={"method": scope.get("method"), "path": route_path(scope)})
            if started:  # half an answer is already out: nothing better to send, let the server close it
                raise
            body = json.dumps(error_body(request_id.get())).encode()
            await send(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
                }
            )
            await send({"type": "http.response.body", "body": body})
