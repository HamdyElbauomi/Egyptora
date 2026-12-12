"""SEC-002: with ENVIRONMENT=prod the app refuses to start on development settings."""

import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import DEV_JWT_SECRET, Settings, UnsafeSettingsError, check_settings

ROOT = Path(__file__).resolve().parents[1]

# A production configuration that passes every check. Values are placeholders, not real secrets.
SAFE = dict(
    environment="prod",
    jwt_secret="x" * 48,
    ai_mock=False,
    expose_ai_routes=False,
    database_url="postgresql+psycopg://app:placeholder-db-password@db.internal:5432/egyptora",
    readonly_database_url="postgresql+psycopg://ai_reader:placeholder-ro-password@db.internal:5432/egyptora",
    cors_origins=["https://egyptora.example"],
    frontend_url="https://egyptora.example",
    public_api_url="https://api.egyptora.example",
    rate_limits_enabled=True,
    smtp_host="smtp.example.com",
    payment_provider="paymob",
    paymob_secret_key="placeholder",
    paymob_public_key="placeholder",
    paymob_integration_id=1,
    paymob_hmac_secret="placeholder",
)


def prod(**changes) -> Settings:
    # _env_file=None: the developer's .env must not change what the test checks
    return Settings(_env_file=None, **{**SAFE, **changes})


def problems_of(**changes) -> str:
    with pytest.raises(UnsafeSettingsError) as info:
        check_settings(prod(**changes))
    return str(info.value)


def test_safe_production_settings_start():
    check_settings(prod())


def test_dev_defaults_still_work_outside_prod():
    for environment in ("dev", "test"):
        dev = Settings(_env_file=None, environment=environment, jwt_secret=DEV_JWT_SECRET, ai_mock=True)
        check_settings(dev)


def test_unknown_environment_is_refused():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, environment="production")


@pytest.mark.parametrize(
    ("changes", "variable"),
    [
        ({"jwt_secret": DEV_JWT_SECRET}, "JWT_SECRET"),
        ({"jwt_secret": "short-secret"}, "JWT_SECRET"),
        ({"ai_mock": True}, "AI_MOCK"),
        ({"expose_ai_routes": True}, "EXPOSE_AI_ROUTES"),
        ({"database_url": "postgresql+psycopg://egyptora:egyptora@db.internal:5432/egyptora"}, "DATABASE_URL"),
        ({"database_url": "postgresql+psycopg://app@db.internal/egyptora"}, "DATABASE_URL"),
        ({"database_url": "not a url"}, "DATABASE_URL"),
        ({"cors_origins": ["http://localhost:5173"]}, "CORS_ORIGINS"),
        ({"cors_origins": ["*"]}, "CORS_ORIGINS"),
        ({"cors_origins": ["http://egyptora.example"]}, "CORS_ORIGINS"),
        ({"cors_origins": []}, "CORS_ORIGINS"),
        ({"frontend_url": "http://localhost:5173"}, "FRONTEND_URL"),
        ({"public_api_url": "http://api.egyptora.example"}, "PUBLIC_API_URL"),
        ({"payment_provider": "fake"}, "DEMO_MODE=true"),
        ({"paymob_hmac_secret": None}, "PAYMOB_HMAC_SECRET"),
        ({"demo_mode": True}, "DEMO_MODE=true takes no real money"),
        ({"readonly_database_url": None}, "READONLY_DATABASE_URL must be set"),
        ({"rate_limits_enabled": False}, "RATE_LIMITS_ENABLED"),
        ({"smtp_host": None}, "SMTP_HOST"),
        ({"readonly_database_url": "postgresql+psycopg://app:other@db.internal/egyptora"}, "its own read-only user"),
        ({"readonly_database_url": "not a url"}, "READONLY_DATABASE_URL is not a valid"),
    ],
)
def test_each_unsafe_value_is_named(changes, variable):
    assert variable in problems_of(**changes)


def test_all_problems_are_listed_at_once():
    message = problems_of(ai_mock=True, expose_ai_routes=True, jwt_secret=DEV_JWT_SECRET)
    assert all(v in message for v in ("JWT_SECRET", "AI_MOCK", "EXPOSE_AI_ROUTES"))


def test_secret_values_are_not_echoed():
    message = problems_of(jwt_secret="short-secret", database_url="postgresql+psycopg://u:egyptora@db/x")
    assert "short-secret" not in message
    assert "egyptora@" not in message
    assert "input_value" not in message


def test_app_refuses_to_start_with_dev_settings_in_prod(tmp_path):
    """The real startup path: importing the app with ENVIRONMENT=prod and nothing else set fails."""
    # run from an empty folder so no .env is read; the repository is found through PYTHONPATH
    env = {"ENVIRONMENT": "prod", "PYTHONPATH": str(ROOT), "UPLOAD_DIR": str(tmp_path)}
    command = [sys.executable, "-c", "import app.main"]
    result = subprocess.run(command, env=env, cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0
    assert "ENVIRONMENT=prod refuses these settings" in result.stderr
    assert "JWT_SECRET" in result.stderr
    assert DEV_JWT_SECRET not in result.stderr  # the error names variables, never their values


def test_api_docs_are_not_served_in_production(tmp_path):
    """SEC-017: with complete production settings the app starts, but Swagger, ReDoc and the schema are 404."""
    env = {key.upper(): str(value) for key, value in SAFE.items()}
    env |= {"CORS_ORIGINS": '["https://egyptora.example"]', "PYTHONPATH": str(ROOT), "UPLOAD_DIR": str(tmp_path)}
    script = (
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "c = TestClient(app)\n"
        "print([c.get(p).status_code for p in ('/docs', '/redoc', '/openapi.json', '/health')])\n"
    )
    result = subprocess.run([sys.executable, "-c", script], env=env, cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr[-2000:]
    assert result.stdout.strip().splitlines()[-1] == "[404, 404, 404, 200]"


def test_api_docs_are_served_in_development(client):
    assert [client.get(p).status_code for p in ("/docs", "/openapi.json")] == [200, 200]


# ---------- SEC-001: payments never fall back to fake on their own ----------


def test_demo_site_runs_fake_payments_in_production():
    check_settings(prod(payment_provider="fake", demo_mode=True, paymob_secret_key=None))


def test_half_configured_paymob_is_refused_in_every_environment():
    for environment in ("dev", "test", "prod"):
        broken = Settings(_env_file=None, environment=environment, payment_provider="paymob", paymob_secret_key="sk")
        with pytest.raises(UnsafeSettingsError) as info:
            check_settings(broken)
        assert "PAYMOB_PUBLIC_KEY" in str(info.value) and "PAYMOB_SECRET_KEY" not in str(info.value)
        assert "sk" not in str(info.value).replace("PAYMOB_", "")  # no key values in the message


def test_unknown_payment_provider_is_refused():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, payment_provider="stripe")
