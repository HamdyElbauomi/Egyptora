"""Logging and request ids (OBS-001). Owner: Person 1 (shared).

setup_logging() runs once when the app starts: every "egyptora.*" logger writes to stdout at LOG_LEVEL (INFO),
as JSON lines in production (LOG_FORMAT=json, the default there; CloudWatch and any log tool can search the
fields) and as readable text in development.

RequestContext (middleware) gives each request an id: the caller's X-Request-ID when it looks like one (a load
balancer or the frontend can pass theirs), else a new one. The id is in every log line written while the request
runs, in the X-Request-ID response header, and in the one "request" line logged when it finishes:
method, path, status and duration. The path shows path parameters by name (/api/v1/shared/{token}, not the token itself;
no query string either: searches and tokens can be there).
uvicorn's own access log is switched off (it would print raw paths and query strings).

OBS-004: JSON lines (production) also hide the user part of any email address that reaches a log line, e.g. in a
database error ("***@gmail.com"), as a last line of defence.
"""

import json
import logging
import re
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime

from app.core.config import settings

request_id: ContextVar[str] = ContextVar("request_id", default="-")
# Facts about the request that deeper code needs (e.g. "the user turned the AI off", PRIV-003). A dict set per
# request, so values written in the threadpool (dependencies, sync routes) are seen by the rest of the request.
request_state: ContextVar[dict | None] = ContextVar("request_state", default=None)
VALID_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
log = logging.getLogger("egyptora.http")
_STANDARD = set(logging.LogRecord("", 0, "", 0, "", None, None).__dict__) | {"message", "asctime", "request_id"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        line |= {k: v for k, v in record.__dict__.items() if k not in _STANDARD and not k.startswith("_")}
        if record.exc_info:
            line["error"] = self.formatException(record.exc_info)
        return EMAIL.sub(r"***@\1", json.dumps(line, default=str, ensure_ascii=False))


class TextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        extras = {k: v for k, v in record.__dict__.items() if k not in _STANDARD and not k.startswith("_")}
        tail = " ".join(f"{k}={v}" for k, v in extras.items())
        base = f"{record.levelname:<7} {record.name} [{getattr(record, 'request_id', '-')}] {record.getMessage()}"
        text = f"{base} {tail}".rstrip()
        return f"{text}\n{self.formatException(record.exc_info)}" if record.exc_info else text


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id.get()
        return True


def setup_logging() -> None:
    """Idempotent: calling it again (tests, reload) doesn't add a second handler."""
    logger = logging.getLogger("egyptora")
    logger.setLevel(settings.log_level.upper())
    logger.propagate = False
    for handler in list(logger.handlers):
        if getattr(handler, "_egyptora", False):
            logger.removeHandler(handler)
    handler = logging.StreamHandler(sys.stdout)
    handler._egyptora = True  # type: ignore[attr-defined]
    handler.addFilter(RequestIdFilter())
    handler.setFormatter(JsonFormatter() if log_format() == "json" else TextFormatter())
    logger.addHandler(handler)
    # Our "request" line replaces uvicorn's access log, which prints the raw path and query string (share tokens,
    # searches) as text. Off here too, so a server started without --no-access-log leaks nothing (OBS-004).
    logging.getLogger("uvicorn.access").disabled = True


def route_path(scope) -> str:
    """The path with each path parameter shown as its name (/api/v1/shared/{token}, /api/v1/trips/{trip_id}): ids
    and tokens stay out of the logs and requests group by route. Unmatched paths are logged as sent, cut short."""
    path = str(scope.get("path", ""))[:200]
    for name, value in (scope.get("path_params") or {}).items():
        value = str(value)
        if not value:
            continue
        if "/" in value:
            path = path.replace(value, f"{{{name}}}", 1)
        else:
            path = "/".join(f"{{{name}}}" if part == value else part for part in path.split("/"))
    return path


def log_format() -> str:
    if settings.log_format in ("json", "text"):
        return settings.log_format
    return "json" if settings.environment == "prod" else "text"


class RequestContext:
    """Pure ASGI middleware (no extra task per request): request id, response header, one log line."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = dict(scope.get("headers") or []).get(b"x-request-id", b"").decode("latin-1")
        rid = incoming if VALID_ID.match(incoming) else uuid.uuid4().hex
        token = request_id.set(rid)
        state_token = request_state.set({})
        scope.setdefault("state", {})["request_id"] = rid
        started = time.perf_counter()
        status = 500

        async def send_with_id(message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [*message.get("headers", []), (b"x-request-id", rid.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            took = round((time.perf_counter() - started) * 1000, 1)
            if scope.get("path") not in ("/health", "/health/ready"):  # load balancer probes every few seconds
                log.info(
                    "request",
                    extra={"method": scope.get("method"), "path": route_path(scope), "status": status, "ms": took},
                )
            request_id.reset(token)
            request_state.reset(state_token)
