"""REL-002: an unexpected error is a JSON 500 with a request id that is also in the log line."""

import pytest

from app.main import app
from tests.test_logging import captured  # noqa: F401  (fixture)


@pytest.fixture
def broken_route():
    def boom():
        raise RuntimeError("database password is hunter2")  # a message that must never reach the caller

    app.add_api_route("/api/v1/_boom", boom, methods=["GET"])
    yield "/api/v1/_boom"
    app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", "") != "/api/v1/_boom"]


def test_unexpected_error_is_a_json_500_with_the_request_id(client, broken_route, captured):  # noqa: F811
    res = client.get(broken_route, headers={"Origin": "http://localhost:5173"})
    assert res.status_code == 500
    body, rid = res.json(), res.headers["x-request-id"]
    assert body["request_id"] == rid and rid in body["detail"] and "hunter2" not in res.text
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"  # the browser can read it
    error = next(r for r in captured if r["message"] == "unhandled error")
    assert error["request_id"] == rid and error["level"] == "ERROR"
    assert "RuntimeError" in error["error"] and error["path"] == broken_route
    done = next(r for r in captured if r["message"] == "request")
    assert (done["request_id"], done["status"]) == (rid, 500)


def test_expected_errors_keep_their_own_answer(client):
    res = client.get("/api/v1/trips/999999")
    assert res.status_code in (401, 403, 404) and "request_id" not in res.json()
