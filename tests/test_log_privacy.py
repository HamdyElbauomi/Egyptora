"""OBS-004: no personal data in production logs: emails are logged as template + domain, paths as route patterns,
and any email address that slips into a JSON log line loses its user part."""

import json
import logging
import smtplib

import pytest

from app.core import jobs, logs, mailer
from app.core.config import settings
from tests.test_bookings import book, stay  # noqa: F401  (fixture and helper)
from tests.test_logging import captured  # noqa: F401  (fixture)
from tests.test_offers import company, hotel  # noqa: F401  (fixtures)
from tests.test_trips import admin  # noqa: F401  (fixture)


class FakeSMTP:
    """Accepts every email; the test reads what was logged, not what was sent."""

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        pass

    def login(self, *args):
        pass

    def send_message(self, message):
        pass


@pytest.fixture
def smtp(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.test")
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)


def run_queued_emails() -> None:
    while jobs.run_one():
        pass


def test_booking_emails_are_logged_as_template_and_domain_only(client, stay, smtp, captured):  # noqa: F811
    assert book(client, stay).status_code == 201
    run_queued_emails()
    sent = [r for r in captured if r["message"] == "email sent"]
    assert {r["template"] for r in sent} == {"booking.created"} and len(sent) == 2
    text = json.dumps(captured)
    assert "Sara Ali" not in text and "booker-" not in text and "Booking #" not in text and "EGP" not in text
    assert {r["to_domain"] for r in sent} >= {"test.dev"}


def test_a_mail_server_error_is_logged_without_the_address(monkeypatch, captured):  # noqa: F811
    class Refusing(FakeSMTP):
        def send_message(self, message):
            raise smtplib.SMTPRecipientsRefused({"sara.ali@example.com": (550, b"no such user sara.ali@example.com")})

    monkeypatch.setattr(settings, "smtp_host", "smtp.test")
    monkeypatch.setattr(mailer.smtplib, "SMTP", Refusing)
    mailer.send_email(
        "sara.ali@example.com", "Paid, you're booked: Booking #7", "Cairo Inn...", template="booking.paid"
    )
    run_queued_emails()  # the worker's part (BE-005)
    (line,) = [r for r in captured if r["message"] == "could not send email"]
    assert line == line | {"template": "booking.paid", "to_domain": "example.com", "error": "SMTPRecipientsRefused"}
    assert "sara.ali" not in json.dumps(captured) and "Booking #7" not in json.dumps(captured)


def test_production_without_smtp_logs_no_email_content(monkeypatch, captured):  # noqa: F811
    monkeypatch.setattr(settings, "environment", "prod")
    monkeypatch.setattr(settings, "smtp_host", None)
    before = len(mailer.outbox)
    mailer.send_email("sara@example.com", "Reset your Egyptora password", "https://x/reset?token=abc", template="t")
    assert len(mailer.outbox) == before  # no outbox in production
    text = json.dumps(captured)
    assert "token=abc" not in text and "Reset your" not in text and "sara@" not in text


def test_paths_with_tokens_are_logged_as_their_route(client, captured):  # noqa: F811
    client.get("/api/v1/shared/s3cret-share-token-123")
    line = next(r for r in captured if r["message"] == "request")
    assert line["path"] == "/api/v1/shared/{token}" and "s3cret" not in json.dumps(captured)
    client.get("/api/v1/trips/424242")
    assert captured[-1]["path"] == "/api/v1/trips/{trip_id}"
    client.get("/api/v1/no-such-route")
    assert captured[-1]["path"] == "/api/v1/no-such-route"  # nothing matched: the raw path, cut to 200 characters


def test_json_lines_hide_the_user_part_of_any_email():
    record = logging.LogRecord(
        "egyptora.x", logging.ERROR, __file__, 1, "duplicate key (email)=(%s)", ("a.b@gmail.com",), None
    )
    record.request_id = "-"
    record.owner = "owner+tag@company.co.uk"
    line = json.loads(logs.JsonFormatter().format(record))
    assert line["message"] == "duplicate key (email)=(***@gmail.com)" and line["owner"] == "***@company.co.uk"


def test_uvicorn_access_log_is_off():
    """It prints raw paths and query strings; our request line replaces it, even without --no-access-log."""
    assert logging.getLogger("uvicorn.access").disabled is True
