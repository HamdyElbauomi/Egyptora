"""SEC-003: the /api/v1/ai/* test routes are admin-only when mounted, and not mounted unless asked for."""

import subprocess
import sys
from pathlib import Path

import pytest

from app.main import app
from tests.conftest import API, auth_header

ROOT = Path(__file__).resolve().parents[1]
# from the OpenAPI schema: app.routes holds included routers as a whole, not their routes
AI_ROUTES = sorted(
    (method.upper(), path)
    for path, operations in app.openapi()["paths"].items()
    if path.startswith(f"{API}/ai/")
    for method in operations
)


def test_all_six_ai_routes_are_mounted_in_tests():
    names = {path.rsplit("/", 1)[1] for _, path in AI_ROUTES}
    assert names == {"sentiment", "plan", "chat", "recognize", "ask", "nl2sql"}


@pytest.mark.parametrize(("method", "path"), AI_ROUTES)
def test_ai_route_needs_a_login(client, method, path):
    assert client.request(method, path).status_code == 401


@pytest.mark.parametrize(("method", "path"), AI_ROUTES)
def test_ai_route_refuses_travelers_and_companies(client, method, path):
    for email, role in (("ai-route-traveler@example.com", "traveler"), ("ai-route-company@example.com", "company")):
        assert client.request(method, path, headers=auth_header(client, email, role)).status_code == 403


def test_admin_can_use_an_ai_route(client):
    admin = auth_header(client, "ai-route-admin@example.com", "admin")
    res = client.post(f"{API}/ai/sentiment", json={"reviews": ["Great stay, lovely staff"]}, headers=admin)
    assert res.status_code == 200


def test_ai_routes_are_off_unless_asked_for(tmp_path):
    """Default settings (no EXPOSE_AI_ROUTES, no .env): the routes don't exist."""
    env = {"PYTHONPATH": str(ROOT), "UPLOAD_DIR": str(tmp_path)}
    code = "from app.main import app; print(sum(p.startswith('/api/v1/ai/') for p in app.openapi()['paths']))"
    result = subprocess.run([sys.executable, "-c", code], env=env, cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "0"
