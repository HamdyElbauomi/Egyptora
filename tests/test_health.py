"""REL-001: /health is liveness only; /health/ready checks the database and the migration head (503 if not)."""

import pytest
from sqlalchemy import create_engine, text

from app.core import health
from app.core.database import engine


@pytest.fixture
def stamped():
    """The test database is built with create_all, so stamp it like `alembic upgrade head` would."""

    def stamp(version: str | None) -> None:
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
            if version:
                conn.execute(text("CREATE TABLE alembic_version (version_num varchar(32) PRIMARY KEY)"))
                conn.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": version})

    yield stamp
    stamp(None)


def test_liveness_says_nothing_about_the_setup(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ready_when_the_database_is_up_and_at_head(client, stamped):
    (head,) = health.code_heads()
    stamped(head)
    res = client.get("/health/ready")
    assert res.status_code == 200
    assert res.json() == {"status": "ready", "checks": {"database": "ok", "migrations": "ok"}}


@pytest.mark.parametrize("version", [None, "20250101_0001"])
def test_not_ready_until_the_migrations_have_run(client, stamped, version):
    stamped(version)
    res = client.get("/health/ready")
    assert res.status_code == 503 and res.json()["checks"] == {"database": "ok", "migrations": "not at head"}


def test_not_ready_when_the_database_is_down(client, monkeypatch):
    nowhere = create_engine("postgresql+psycopg://x:x@127.0.0.1:1/x", connect_args={"connect_timeout": 1})
    monkeypatch.setattr(health, "probe_engine", lambda: nowhere)
    res = client.get("/health/ready")
    assert res.status_code == 503
    assert res.json() == {"status": "not ready", "checks": {"database": "down", "migrations": "unknown"}}
    assert client.get("/health").status_code == 200  # liveness doesn't depend on the database


def test_the_code_has_a_single_migration_head():
    assert len(health.code_heads()) == 1  # two heads would mean two unmerged migration branches
