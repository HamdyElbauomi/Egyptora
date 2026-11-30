"""SEC-010: no published admin password on a server, a safe way to create the first admin, and a catalog-only seed."""

from contextlib import nullcontext

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import engine
from app.core.security import verify_password
from app.modules.accounts import seed as accounts_seed
from app.modules.accounts.models import User
from app.modules.catalog.models import City
from app.modules.places.models import Place
from scripts import seed as seed_script
from scripts.create_admin import AdminRefused, create_admin
from scripts.seed import SeedRefused, seed_plan

STRONG = "a-long-demo-password-42"


@pytest.fixture
def scratch():
    """A session whose changes are rolled back, so seeding here leaves the shared test database as it was."""
    with engine.connect() as conn:
        outer = conn.begin()
        with Session(bind=conn) as db:
            yield db
        outer.rollback()


def settings_for(environment: str, demo_mode: bool = False) -> Settings:
    return Settings(_env_file=None, environment=environment, demo_mode=demo_mode)


# ---------- seed_plan ----------


def test_dev_and_test_seed_everything_with_the_dev_password():
    for environment in ("dev", "test"):
        plan = seed_plan(settings_for(environment), {})
        assert plan.password == accounts_seed.DEV_PASSWORD and plan.with_admin


def test_live_server_refuses_sample_data():
    with pytest.raises(SeedRefused, match="create_admin"):
        seed_plan(settings_for("prod"), {"SEED_PASSWORD": STRONG})


@pytest.mark.parametrize("password", [None, "short", accounts_seed.DEV_PASSWORD])
def test_demo_server_needs_its_own_seed_password(password):
    env = {} if password is None else {"SEED_PASSWORD": password}
    with pytest.raises(SeedRefused, match="SEED_PASSWORD"):
        seed_plan(settings_for("prod", demo_mode=True), env)


def test_demo_server_seeds_with_its_password_and_no_admin():
    plan = seed_plan(settings_for("prod", demo_mode=True), {"SEED_PASSWORD": STRONG})
    assert plan.password == STRONG and not plan.with_admin


def test_accounts_seed_follows_the_plan(scratch):
    accounts_seed.seed(scratch, password=STRONG, with_admin=False)
    assert scratch.scalar(select(User).where(User.email == "admin@egyptora.dev")) is None
    traveler = scratch.scalar(select(User).where(User.email == "traveler1@egyptora.dev"))
    assert verify_password(STRONG, traveler.password_hash)
    assert not verify_password(accounts_seed.DEV_PASSWORD, traveler.password_hash)


def test_catalog_seed_runs_anywhere_and_creates_no_accounts(scratch, monkeypatch):
    def refuse(*_):
        raise AssertionError("--catalog must not ask for a seed plan")

    monkeypatch.setattr(seed_script, "seed_plan", refuse)
    monkeypatch.setattr(seed_script, "SessionLocal", lambda: nullcontext(scratch))
    users_before = scratch.scalar(select(func.count(User.id)))
    seed_script.main(["--catalog"])
    assert scratch.scalar(select(func.count(User.id))) == users_before
    assert scratch.scalar(select(City.id).where(City.name == "Luxor")) is not None
    assert scratch.scalar(select(func.count(Place.id))) > 0


def test_full_seed_on_a_live_server_points_to_the_catalog(monkeypatch):
    monkeypatch.setattr(seed_script, "settings", settings_for("prod"))
    with pytest.raises(SystemExit, match="--catalog"):
        seed_script.main([])


# ---------- create_admin ----------


def test_create_admin(scratch):
    user = create_admin(scratch, "  Boss@Example.com ", STRONG, "Boss")
    assert (user.email, user.role, user.name) == ("boss@example.com", "admin", "Boss")
    assert verify_password(STRONG, user.password_hash)


@pytest.mark.parametrize(
    ("email", "password", "reason"),
    [
        ("not-an-email", STRONG, "valid email"),
        ("boss@example.com", "short-pass", "at least 12"),
        ("boss@example.com", "x" * 73, "at most 72"),
        ("boss@example.com", accounts_seed.DEV_PASSWORD + "!", None),  # long enough and not the dev one: fine
    ],
)
def test_create_admin_checks_its_input(scratch, email, password, reason):
    if reason is None:
        create_admin(scratch, email, password)
        return
    with pytest.raises(AdminRefused, match=reason):
        create_admin(scratch, email, password)


def test_create_admin_refuses_the_dev_password(scratch, monkeypatch):
    monkeypatch.setattr("scripts.create_admin.MIN_ADMIN_PASSWORD_LENGTH", 8)
    with pytest.raises(AdminRefused, match="development password"):
        create_admin(scratch, "boss@example.com", accounts_seed.DEV_PASSWORD)


def test_create_admin_refuses_an_existing_email(scratch):
    create_admin(scratch, "boss@example.com", STRONG)
    with pytest.raises(AdminRefused, match="already has an account"):
        create_admin(scratch, "BOSS@example.com", STRONG)


def test_new_admin_can_sign_in(client, db):
    create_admin(db, "first-admin@example.com", STRONG)
    db.commit()
    res = client.post("/api/v1/auth/login", json={"email": "first-admin@example.com", "password": STRONG})
    assert res.status_code == 200 and res.json()["role"] == "admin"
