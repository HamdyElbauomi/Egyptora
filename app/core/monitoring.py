"""Error tracking with Sentry (OBS-002). Owner: Person 1 (shared).

Off unless SENTRY_DSN is set. Then the API and the worker send every unexpected error (and every ERROR log line,
e.g. a job that failed for good or a refund that failed) to Sentry, tagged with the environment, the release and
the request id the user sees in the error message (REL-002), so a report leads straight to the stack trace.

Privacy (OBS-004): no user details, cookies, request bodies, query strings or local variables are sent, only a few
plain headers, and any email address left in a message is masked.
"""

import json
import logging

from app.core.config import settings
from app.core.logs import EMAIL, request_id

log = logging.getLogger("egyptora.monitoring")

SAFE_HEADERS = ["user-agent", "content-type", "x-request-id", "origin", "referer"]


def scrub(event: dict, hint: dict | None = None) -> dict:
    """before_send: adds the request id and masks email addresses anywhere in the event."""
    rid = request_id.get()
    if rid != "-":
        event.setdefault("tags", {})["request_id"] = rid
    return json.loads(EMAIL.sub(r"***@\1", json.dumps(event, default=str)))


def options() -> dict:
    from sentry_sdk.integrations.logging import LoggingIntegration

    return {
        # ERROR log lines become Sentry events (the SDK's default since 3.0 is breadcrumbs only): the unexpected
        # errors CatchErrors logs (REL-002), jobs that failed for good, failed refunds...
        "integrations": [LoggingIntegration(event_level=logging.ERROR)],
        "dsn": settings.sentry_dsn,
        "environment": settings.environment,
        "release": settings.sentry_release,
        "traces_sample_rate": settings.sentry_traces_sample_rate,
        "before_send": scrub,
        "data_collection": {
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "allowlist", "terms": SAFE_HEADERS}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "gen_ai": {"inputs": False, "outputs": False},
            "database_query_data": False,
            "stack_frame_variables": False,
        },
    }


def setup_sentry() -> bool:
    """Starts Sentry when SENTRY_DSN is set. Returns whether it did."""
    if not settings.sentry_dsn:
        return False
    import sentry_sdk

    sentry_sdk.init(**options())
    log.info("error tracking on", extra={"environment": settings.environment})
    return True
