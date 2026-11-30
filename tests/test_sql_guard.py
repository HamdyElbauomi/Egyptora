"""SEC-004: AI-written SQL can only read hotel_best_price and offers.

Layer 1: check_sql parses the SQL and checks the tree (the audit's bypasses and more are refused).
Layer 2: the read-only database role can't read anything else even if layer 1 were wrong.
"""

import uuid

import psycopg
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.ai.nl2sql import CityRef, NL2SQLIn, to_sql
from app.core.config import settings
from app.core.database import engine
from app.modules.ai_quality import service
from app.modules.ai_quality.service import UnsafeSQL, check_sql, run_readonly
from scripts.create_readonly_role import RoleRefused, apply_readonly_role

# ---------- layer 1: the parse-tree check ----------

BYPASSES = [
    # found in the audit: comma join and quoted names were invisible to the old regex
    "SELECT hotel_id FROM hotel_best_price h, users u WHERE u.role = 'admin'",
    'SELECT hotel_id FROM hotel_best_price h, "users" u',
    'SELECT * FROM "users"',
    'SELECT * FROM "Users"',
    "SELECT hotel_id FROM hotel_best_price WHERE current_setting('server_version') IS NOT NULL",
    "SELECT generate_series(1, 3) AS hotel_id FROM hotel_best_price",
    "SELECT 1 AS hotel_id FROM generate_series(1, 3)",
    # other ways to reach a table or a function
    'SELECT * FROM U&"\\0075sers"',
    "SELECT * FROM public.users",
    "SELECT * FROM public.offers",
    "SELECT * FROM pg_catalog.pg_user",
    "SELECT * FROM pg_user",
    "SELECT hotel_id FROM hotel_best_price WHERE hotel_id = (SELECT 1 FROM users LIMIT 1)",
    "SELECT hotel_id FROM hotel_best_price WHERE EXISTS (SELECT 1 FROM users WHERE id = 1)",
    "SELECT (SELECT email FROM users LIMIT 1) AS hotel_id FROM hotel_best_price",
    "SELECT hotel_id FROM hotel_best_price UNION SELECT id FROM users",
    "SELECT hotel_id FROM hotel_best_price UNION ALL SELECT hotel_id FROM offers",
    "SELECT hotel_id FROM hotel_best_price, LATERAL (SELECT id FROM users) x",
    "SELECT query_to_xml('select * from users', true, true, '') AS hotel_id FROM offers",
    "SELECT hotel_id FROM hotel_best_price WHERE pg_sleep(5) IS NULL",
    "SELECT hotel_id FROM hotel_best_price WHERE set_config('a.b', 'c', false) IS NULL",
    "SELECT hotel_id FROM hotel_best_price WHERE version() IS NOT NULL",
    "SELECT hotel_id FROM hotel_best_price FOR UPDATE",
    "SELECT * INTO copy FROM offers",
    "WITH users AS (SELECT * FROM hotel_best_price) SELECT * FROM users",
    "SELECT $$x$$ AS hotel_id FROM offers; DELETE FROM offers",
    "SELECT * FROM hotel_best_price -- hi",
    "SELECT * FROM hotel_best_price /* hi */",
    "DELETE FROM offers",
    "SELECT",
    "SELECT * FROM (",
]


@pytest.mark.parametrize("sql", BYPASSES)
def test_bypasses_are_refused(sql):
    with pytest.raises(UnsafeSQL):
        check_sql(sql)


CITIES = [CityRef(id=1, name="Cairo & Giza"), CityRef(id=2, name="Luxor"), CityRef(id=3, name="Aswan")]
QUESTIONS = [
    "cheap hotel in luxor with breakfast",
    "luxury 5 star hotel in aswan under 3000",
    "family hotel with free cancellation and airport pickup",
    "best hotels",
    "hotel in cairo all inclusive",
]
VALID = [
    # the training examples' and the model prompt's shapes
    "SELECT hotel_id, hotel_name, min_price FROM hotel_best_price WHERE city_id = 1 AND hotel_id IN "
    "(SELECT hotel_id FROM offers WHERE status = 'active' AND breakfast_included) "
    "ORDER BY stars DESC NULLS LAST, min_price",
    "SELECT hotel_id, hotel_name, offers_count FROM hotel_best_price WHERE city_id = 2 "
    "ORDER BY offers_count DESC, min_price",
    "SELECT hotel_id FROM hotel_best_price WHERE LOWER(hotel_name) LIKE '%nile%' OR hotel_name ILIKE '%view%'",
    "SELECT h.hotel_id, COALESCE(h.stars, 0) AS stars FROM hotel_best_price h WHERE EXISTS "
    "(SELECT 1 FROM offers o WHERE o.hotel_id = h.hotel_id AND o.free_cancellation) ORDER BY LEAST(h.min_price, 5000)",
    "SELECT hotel_id FROM offers GROUP BY hotel_id HAVING COUNT(*) > 1 AND MIN(price_per_night) < 2000",
]


@pytest.mark.parametrize(
    "sql", VALID + [to_sql(NL2SQLIn(question=q, cities=CITIES, examples=[])).sql for q in QUESTIONS]
)
def test_hotel_search_sql_still_passes(sql):
    checked = check_sql(sql)
    assert checked.upper().startswith("SELECT") and check_sql(checked) == checked  # stable when checked again


def test_what_runs_is_rebuilt_from_the_checked_tree():
    # an escaped name is checked, and run, as the name it really is
    assert check_sql('SELECT hotel_id FROM U&"hotel\\005fbest\\005fprice"') == 'SELECT hotel_id FROM "hotel_best_price"'


# ---------- layer 2: the read-only database role ----------


def can_create_roles() -> bool:
    with engine.connect() as conn:
        return bool(conn.scalar(text("SELECT rolsuper OR rolcreaterole FROM pg_roles WHERE rolname = current_user")))


needs_createrole = pytest.mark.skipif(not can_create_roles(), reason="the test database user can't create roles")


@pytest.fixture
def readonly_role():
    """A throwaway read-only role on the test database; dropped afterwards."""
    role, password = f"egyptora_ai_ro_{uuid.uuid4().hex[:8]}", uuid.uuid4().hex
    with engine.connect() as conn:
        apply_readonly_role(conn, role, password)
        conn.commit()
    url = make_url(settings.database_url).set(username=role, password=password)
    ro_engine = create_engine(url)
    yield url, ro_engine
    ro_engine.dispose()
    with engine.connect() as conn:  # take back the grants, then drop (DROP OWNED needs membership of the role)
        conn.execute(text(f'REVOKE ALL ON hotel_best_price, offers FROM "{role}"'))
        conn.execute(text(f'REVOKE ALL ON SCHEMA public FROM "{role}"'))
        conn.execute(text(f'REVOKE ALL ON DATABASE "{conn.engine.url.database}" FROM "{role}"'))
        conn.execute(text(f'DROP ROLE "{role}"'))
        conn.commit()


@needs_createrole
def test_readonly_role_reads_only_hotel_search_tables(readonly_role):
    _, ro_engine = readonly_role
    with ro_engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM hotel_best_price")) >= 0
        assert conn.scalar(text("SELECT count(*) FROM offers")) >= 0
        assert conn.scalar(text("SHOW statement_timeout")) == "3s"
        assert conn.scalar(text("SHOW default_transaction_read_only")) == "on"
    for forbidden in ("SELECT count(*) FROM users", "SELECT count(*) FROM payments", "SELECT count(*) FROM hotels"):
        with ro_engine.connect() as conn, pytest.raises(Exception) as info:
            conn.execute(text(forbidden))
        assert isinstance(info.value.orig, psycopg.errors.InsufficientPrivilege)


@needs_createrole
def test_the_audit_bypass_fails_at_the_database_even_without_the_checker(readonly_role):
    """Layer 2 alone: the SQL the old checker let through is refused by the role's grants."""
    _, ro_engine = readonly_role
    bypass = "SELECT h.hotel_id FROM hotel_best_price h, users u WHERE u.role = 'admin'"
    with ro_engine.connect() as conn, pytest.raises(Exception) as info:
        conn.execute(text(bypass))
    assert isinstance(info.value.orig, psycopg.errors.InsufficientPrivilege)
    with ro_engine.connect() as conn, pytest.raises(Exception) as info:
        conn.execute(text("UPDATE offers SET price_per_night = 1"))
    assert isinstance(info.value.orig, psycopg.errors.ReadOnlySqlTransaction | psycopg.errors.InsufficientPrivilege)


@needs_createrole
def test_hotel_search_runs_as_the_readonly_role(readonly_role, monkeypatch):
    url, _ = readonly_role
    monkeypatch.setattr(settings, "readonly_database_url", url.render_as_string(hide_password=False))
    service.readonly_engine.cache_clear()
    try:
        with service.readonly_engine().connect() as conn:
            assert conn.scalar(text("SELECT current_user")) == url.username
        rows = run_readonly("SELECT hotel_id, min_price FROM hotel_best_price ORDER BY min_price")
        assert all("hotel_id" in r for r in rows)
    finally:
        service.readonly_engine().dispose()
        service.readonly_engine.cache_clear()


@needs_createrole
def test_role_script_is_safe_to_run_again(readonly_role):
    url, _ = readonly_role
    new_password = uuid.uuid4().hex
    with engine.connect() as conn:
        apply_readonly_role(conn, url.username, new_password)
        conn.commit()
    with create_engine(url.set(password=new_password)).connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM offers")) >= 0


@needs_createrole
def test_role_script_refuses_a_role_with_extra_powers():
    with engine.connect() as conn, pytest.raises(RoleRefused, match="extra powers"):
        apply_readonly_role(conn, conn.scalar(text("SELECT current_user")), uuid.uuid4().hex)


def test_role_script_refuses_a_short_password():
    with engine.connect() as conn, pytest.raises(RoleRefused, match="at least 16"):
        apply_readonly_role(conn, "egyptora_ai_ro_short", "short")
