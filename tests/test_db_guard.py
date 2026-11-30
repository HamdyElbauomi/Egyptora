"""DB-001: the test suite only ever runs on a database whose name ends with _test."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.config import settings
from app.core.database import engine
from tests.conftest import TEST_DATABASE_URL, check_test_database_url

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://egyptora:egyptora@localhost:5433/egyptora",
        "postgresql+psycopg://app:secret@db.internal:5432/egyptora_prod",
        "postgresql+psycopg://app:secret@db.internal:5432/test_egyptora",
        "postgresql+psycopg://app:secret@db.internal:5432",
    ],
)
def test_non_test_database_names_stop_the_run(url):
    with pytest.raises(pytest.exit.Exception, match="not a test database"):
        check_test_database_url(url)


def test_test_database_names_pass():
    check_test_database_url("postgresql+psycopg://egyptora:egyptora@localhost:5433/egyptora_test")


def test_the_app_uses_the_test_database_not_database_url():
    assert settings.database_url == TEST_DATABASE_URL
    assert engine.url.database.endswith("_test")


def run(code_or_args: list[str], env_changes: dict[str, str]) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ("TEST_DATABASE_URL", "DATABASE_URL")} | env_changes
    command = [sys.executable, *code_or_args]
    return subprocess.run(command, env=env, cwd=ROOT, capture_output=True, text=True, timeout=60)


REAL_DB = "postgresql+psycopg://egyptora:egyptora@localhost:5433/egyptora"


def test_pytest_refuses_a_non_test_database():
    """The run stops while loading conftest, before anything connects: nothing is dropped.
    (--collect-only so a mistake here could never start a second session on the shared test database.)"""
    result = run(["-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"], {"TEST_DATABASE_URL": REAL_DB})
    assert result.returncode != 0
    assert "not a test database" in result.stdout + result.stderr


def test_an_exported_database_url_is_ignored():
    """A shell with DATABASE_URL pointing at real data still gets the test database."""
    code = "import tests.conftest; from app.core.config import settings; print(settings.database_url)"
    result = run(["-c", code], {"DATABASE_URL": REAL_DB})
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith("/egyptora_test")
