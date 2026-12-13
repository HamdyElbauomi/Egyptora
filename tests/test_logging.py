"""OBS-001: every request has an id (header and logs) and one log line; logs are JSON in production."""

import json
import logging

import pytest

from app.core import logs
from app.core.config import settings


@pytest.fixture
def captured(monkeypatch):
    """The lines the app writes, as dicts (JSON formatter)."""
    lines: list[dict] = []

    class Collect(logging.Handler):
        def emit(self, record):
            lines.append(json.loads(logs.JsonFormatter().format(record)))

    handler = Collect()
    handler.addFilter(logs.RequestIdFilter())
    logger = logging.getLogger("egyptora")
    logger.addHandler(handler)
    yield lines
    logger.removeHandler(handler)


def test_every_answer_has_a_request_id(client):
    first, second = client.get("/api/v1/cities"), client.get("/api/v1/cities")
    assert len(first.headers["x-request-id"]) == 32 and first.headers["x-request-id"] != second.headers["x-request-id"]


def test_a_callers_id_is_kept_and_a_bad_one_replaced(client):
    assert (
        client.get("/api/v1/cities", headers={"X-Request-ID": "lb-1234abcd"}).headers["x-request-id"] == "lb-1234abcd"
    )
    bad = client.get("/api/v1/cities", headers={"X-Request-ID": "x\nforged log line"}).headers["x-request-id"]
    assert bad != "x\nforged log line" and len(bad) == 32


def test_one_line_per_request_with_its_id(client, captured):
    res = client.get("/api/v1/cities?search=secret-ish")
    line = next(r for r in captured if r["message"] == "request")
    assert line["request_id"] == res.headers["x-request-id"]
    assert (line["method"], line["path"], line["status"]) == ("GET", "/api/v1/cities", 200)
    assert isinstance(line["ms"], float) and "secret-ish" not in json.dumps(line)  # no query string


def test_app_info_logs_carry_the_request_id(client, captured):
    logging.getLogger("egyptora.test").info("inside", extra={"thing": 1})
    assert captured[-1]["message"] == "inside" and captured[-1]["thing"] == 1 and captured[-1]["level"] == "INFO"
    res = client.get("/api/v1/interests")
    assert any(r["request_id"] == res.headers["x-request-id"] for r in captured)


def test_health_probes_are_not_logged(client, captured):
    client.get("/health")
    assert not any(r.get("path") == "/health" for r in captured)


def test_format_is_json_in_production_and_text_in_development(monkeypatch):
    monkeypatch.setattr(settings, "log_format", "auto")
    monkeypatch.setattr(settings, "environment", "prod")
    assert logs.log_format() == "json"
    monkeypatch.setattr(settings, "environment", "dev")
    assert logs.log_format() == "text"
    record = logging.LogRecord("egyptora.x", logging.WARNING, __file__, 1, "hello %s", ("there",), None)
    record.request_id = "abc"
    assert logs.TextFormatter().format(record) == "WARNING egyptora.x [abc] hello there"
    assert json.loads(logs.JsonFormatter().format(record))["message"] == "hello there"


def test_setup_is_idempotent():
    logs.setup_logging()
    logs.setup_logging()
    mine = [h for h in logging.getLogger("egyptora").handlers if getattr(h, "_egyptora", False)]
    assert len(mine) == 1 and logging.getLogger("egyptora").level == logging.INFO
