"""DEV-003: every migration can be applied, undone and applied again ("stairway"), and undoing them all leaves an
empty database. Runs on its own scratch database next to the test database (name ending in _migrations_test)."""

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core import health
from app.core.config import settings
from tests.conftest import TEST_DATABASE_URL


@pytest.fixture
def scratch(monkeypatch):
    url = make_url(TEST_DATABASE_URL)
    name = url.database.removesuffix("_test") + "_migrations_test"
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    scratch_url = url.set(database=name).render_as_string(hide_password=False)
    monkeypatch.setattr(settings, "database_url", scratch_url)  # migrations/env.py reads it
    yield scratch_url
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


def alembic_config() -> Config:
    config = Config(str(health.ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(health.ROOT / "migrations"))
    config.set_main_option("path_separator", "os")
    return config


def test_every_migration_goes_up_down_and_up_again(scratch):
    config = alembic_config()
    revisions = [r.revision for r in reversed(list(ScriptDirectory.from_config(config).walk_revisions()))]
    for revision in revisions:
        command.upgrade(config, revision)
        command.downgrade(config, "-1")  # its downgrade works on the schema it just made
        command.upgrade(config, revision)

    command.downgrade(config, "base")
    engine = create_engine(scratch)
    with engine.connect() as conn:
        tables = set(conn.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")))
        enums = list(conn.scalars(text(
            "SELECT typname FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace "
            "WHERE n.nspname = 'public' AND t.typtype = 'e'"
        )))  # fmt: skip
        functions = list(conn.scalars(text(
            "SELECT proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'public'"
        )))  # fmt: skip
    engine.dispose()
    assert tables <= {"alembic_version"} and enums == [] and functions == []  # nothing left behind
    command.upgrade(config, "head")
