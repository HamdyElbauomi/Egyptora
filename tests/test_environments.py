"""DEV-004: staging and prod are separate environments with the same checks, and their settings files are
complete, use known variable names and can be checked before use."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.config import Settings, UnsafeSettingsError, check_settings
from tests.test_settings import SAFE

ROOT = Path(__file__).resolve().parents[1]
SERVER_ONLY = {"WEB_CONCURRENCY", "GRACEFUL_TIMEOUT", "FORWARDED_ALLOW_IPS"}  # read by the start command
REQUIRED = {"ENVIRONMENT", "DATABASE_URL", "READONLY_DATABASE_URL", "JWT_SECRET", "FRONTEND_URL", "PUBLIC_API_URL",
            "CORS_ORIGINS", "AI_MOCK", "EXPOSE_AI_ROUTES", "SMTP_HOST", "RATE_LIMITS_ENABLED", "PAYMENT_PROVIDER",
            "DEMO_MODE", "SENTRY_DSN"} | SERVER_ONLY  # fmt: skip
FAKE = {
    "DATABASE_URL": "postgresql+psycopg://egyptora_app:s3cret-pw@db.internal:5432/egyptora",
    "READONLY_DATABASE_URL": "postgresql+psycopg://egyptora_ai_readonly:s3cret-ro@db.internal:5432/egyptora",
    "JWT_SECRET": "x" * 48,
}


def check(path: Path) -> subprocess.CompletedProcess:
    """The script in a clean environment: the test process's own settings (AI_MOCK...) must not leak in."""
    clean = {"PATH": "/usr/bin:/bin", "HOME": str(ROOT)}
    return subprocess.run([sys.executable, "-m", "scripts.check_settings", str(path)], cwd=ROOT, env=clean,
                          capture_output=True, text=True)  # fmt: skip


def example(env: str) -> dict[str, str]:
    lines = (ROOT / "deploy" / "env" / f"{env}.env.example").read_text().splitlines()
    return dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))


def filled(env: str, tmp_path: Path) -> Path:
    path = tmp_path / f"{env}.env"
    values = {k: (FAKE.get(k, "placeholder-value") if re.fullmatch(r"<.*>", v) else v) for k, v in example(env).items()}
    path.write_text("".join(f"{k}={v}\n" for k, v in values.items()))
    return path


def test_staging_gets_the_same_checks_as_prod():
    for environment in ("staging", "prod"):
        assert Settings(_env_file=None, **{**SAFE, "environment": environment}).deployed
        check_settings(Settings(_env_file=None, **{**SAFE, "environment": environment}))
        with pytest.raises(UnsafeSettingsError, match="JWT_SECRET"):
            check_settings(Settings(_env_file=None, **{**SAFE, "environment": environment, "jwt_secret": "short"}))
    assert not Settings(_env_file=None, environment="dev").deployed


def test_a_placeholder_left_in_is_refused():
    with pytest.raises(UnsafeSettingsError, match="SENTRY_DSN is still a placeholder"):
        check_settings(Settings(_env_file=None, **{**SAFE, "sentry_dsn": "<from Secrets Manager>"}))


@pytest.mark.parametrize("env", ["staging", "prod"])
def test_the_settings_files_are_complete_and_known(env, tmp_path):
    values = example(env)
    known = {name.upper() for name in Settings.model_fields} | SERVER_ONLY
    assert set(values) <= known, f"unknown variables: {set(values) - known}"  # a typo would be ignored silently
    assert REQUIRED <= set(values), f"missing: {REQUIRED - set(values)}"
    assert values["ENVIRONMENT"] == env
    run = check(filled(env, tmp_path))
    assert run.returncode == 0, run.stdout


def test_check_settings_lists_every_problem_without_secrets(tmp_path):
    raw = tmp_path / "raw.env"
    raw.write_text((ROOT / "deploy" / "env" / "staging.env.example").read_text())
    run = check(raw)
    assert run.returncode == 1
    assert "JWT_SECRET is still a placeholder" in run.stdout and "SMTP_PASSWORD is still a placeholder" in run.stdout


def test_staging_and_prod_do_not_share_addresses():
    staging, prod = example("staging"), example("prod")
    assert staging["FRONTEND_URL"] != prod["FRONTEND_URL"]
