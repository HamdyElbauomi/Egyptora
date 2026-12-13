"""OBS-002: Sentry only with SENTRY_DSN, errors tagged with the request id and stripped of personal data; business
events as log lines CloudWatch can count."""

import json

import pytest
import sentry_sdk
from sentry_sdk.transport import Transport

from app.ai import usage
from app.core import monitoring
from app.core.config import settings
from tests.conftest import API
from tests.test_bookings import book, confirmed, pay, stay  # noqa: F401  (fixture and helpers)
from tests.test_errors import broken_route  # noqa: F401  (fixture)
from tests.test_logging import captured  # noqa: F401  (fixture)
from tests.test_offers import company, hotel  # noqa: F401  (fixtures)
from tests.test_trips import admin  # noqa: F401  (fixture)


class Capture(Transport):
    events: list[dict] = []

    def capture_envelope(self, envelope):
        event = envelope.get_event()
        if event is not None:
            Capture.events.append(event)


@pytest.fixture
def sentry(monkeypatch):
    monkeypatch.setattr(settings, "sentry_dsn", "https://public@o0.ingest.sentry.io/1")
    Capture.events = []
    sentry_sdk.init(**monitoring.options(), transport=Capture)
    yield Capture.events
    sentry_sdk.init(dsn=None)  # off again for the other tests


def test_off_without_a_dsn(monkeypatch):
    monkeypatch.setattr(settings, "sentry_dsn", None)
    assert monitoring.setup_sentry() is False


def test_an_unexpected_error_reaches_sentry_with_the_request_id_and_no_personal_data(client, sentry, monkeypatch):
    def boom():
        raise RuntimeError("could not save sara.ali@example.com")

    from app.main import app

    app.add_api_route("/api/v1/_boom_sentry", boom, methods=["GET"])
    try:
        res = client.get(
            "/api/v1/_boom_sentry?search=private", headers={"Authorization": "Bearer secret-token", "Cookie": "a=b"}
        )
    finally:
        app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", "") != "/api/v1/_boom_sentry"]
    sentry_sdk.flush()
    assert res.status_code == 500 and sentry
    event = next(e for e in sentry if e.get("exception"))
    assert event["exception"]["values"][-1]["type"] == "RuntimeError"
    assert event["tags"]["request_id"] == res.headers["x-request-id"] and event["environment"] == settings.environment
    text = json.dumps(event)
    assert "sara.ali" not in text and "***@example.com" in text
    assert "secret-token" not in text and "search=private" not in text and '"a=b"' not in text
    assert '"vars"' not in text  # no local variables


def test_business_events_are_log_lines_with_an_event_field(client, stay, captured):  # noqa: F811
    booking = confirmed(client, stay)
    pay(client, stay, booking["id"], success=False)
    usage.record("chat", "some-model", "skipped")
    lines = [r for r in captured if "event" in r]
    events = [(r["event"], r.get("booking_id") or r.get("feature") or r.get("provider")) for r in lines]
    assert ("booking.created", booking["id"]) in events and ("booking.confirmed", booking["id"]) in events
    assert ("payment.failed", "fake") in events and ("ai.fallback", "chat") in events
    assert "Sara Ali" not in json.dumps(lines)


def test_the_admin_api_stays_quiet_without_sentry(client):
    assert client.get(f"{API}/cities").status_code == 200
