"""Test setup: a separate database (egyptora_test) rebuilt for each test session.

Run: pytest

The session drops and recreates every table, so it only ever runs on a database whose name ends with "_test"
(DB-001). The database comes from TEST_DATABASE_URL, never from DATABASE_URL: an exported DATABASE_URL (a
server, staging, your dev data) is ignored here.
"""

import os
import tempfile

import pytest
from sqlalchemy.engine import make_url

DEFAULT_TEST_DATABASE_URL = "postgresql+psycopg://egyptora:egyptora@localhost:5433/egyptora_test"


def check_test_database_url(url: str) -> None:
    """Stops the run before anything connects unless the database name ends with _test."""
    name = make_url(url).database or ""
    if not name.endswith("_test"):
        pytest.exit(
            f'Refusing to run: the tests drop every table, and the database "{name}" is not a test database. '
            'Set TEST_DATABASE_URL to a database whose name ends with "_test".',
            returncode=2,
        )


TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)
check_test_database_url(TEST_DATABASE_URL)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["READONLY_DATABASE_URL"] = TEST_DATABASE_URL  # AI-written SQL reads the test data too
os.environ["AI_MOCK"] = "true"
os.environ["USE_LLM"] = "false"  # tests never call a real model; test_llm.py fakes one
os.environ["RATE_LIMITS_ENABLED"] = "false"  # tests sign in hundreds of times; test_rate_limits.py turns it on
os.environ["EXPOSE_AI_ROUTES"] = "true"  # mounted (admin-only) so tests can check them, whatever .env says
os.environ["PUBLIC_CACHE_SECONDS"] = (
    "0"  # tests change data directly and read it back; test_public_cache.py turns it on
)
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="egyptora-uploads-")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, text  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.offers.models import HOTEL_BEST_PRICE_SQL  # noqa: E402

API = "/api/v1"
REAL_TABLES = [t for t in Base.metadata.sorted_tables if not t.info.get("is_view")]


@pytest.fixture(scope="session", autouse=True)
def database():
    # Second check, on what the app actually connected to, right before the first DROP.
    with engine.connect() as conn:
        check_test_database_url(str(engine.url.set(database=conn.scalar(text("SELECT current_database()")))))
    with engine.begin() as conn:
        conn.execute(text("DROP VIEW IF EXISTS hotel_best_price"))
    Base.metadata.drop_all(engine, tables=REAL_TABLES)
    Base.metadata.create_all(engine, tables=REAL_TABLES)
    with engine.begin() as conn:
        conn.execute(text(HOTEL_BEST_PRICE_SQL))
    yield
    with engine.begin() as conn:
        conn.execute(text("DROP VIEW IF EXISTS hotel_best_price"))
    Base.metadata.drop_all(engine, tables=REAL_TABLES)


@pytest.fixture(autouse=True)
def closed_model_breaker():
    """The model's circuit breaker (AI-002) lives for the whole process: start every test with it closed."""
    from app.ai import llm

    llm.breaker.reset()
    yield
    llm.breaker.reset()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    return TestClient(app)


def confirm_email(email: str) -> None:
    """Marks the account's email as confirmed, as the link in the confirmation email would (tested in
    test_email_links.py). Booking and company approval need it."""
    from app.modules.accounts.models import User

    with SessionLocal() as s:
        user = s.query(User).filter_by(email=email.lower()).one()
        if user.email_verified_at is None:
            user.email_verified_at = func.now()
            s.commit()


def auth_header(client: TestClient, email: str, role: str = "traveler") -> dict:
    """Register (or log in) a user and return an Authorization header. Changes role directly in the DB."""
    from app.modules.accounts.models import User

    res = client.post(
        f"{API}/auth/register", json={"name": "Test", "email": email, "password": "password123", "accept_terms": True}
    )
    if res.status_code == 409:
        res = client.post(f"{API}/auth/login", json={"email": email, "password": "password123"})
    else:
        confirm_email(email)
    if role != "traveler":
        with SessionLocal() as s:
            user = s.query(User).filter_by(email=email).one()
            user.role = role
            s.commit()
        res = client.post(f"{API}/auth/login", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def image_bytes(fmt: str = "JPEG", after: bytes = b"", exif_gps: bool = False) -> bytes:
    """A real little image (uploads are decoded and saved again, SEC-011). `after` is appended after the image data
    (decoders ignore it): tests put the mock recognizer's marker there. exif_gps adds a GPS position to the EXIF."""
    import io

    from PIL import Image

    image = Image.new("RGB", (8, 6), (200, 120, 40))
    out = io.BytesIO()
    options = {}
    if exif_gps:
        exif = Image.Exif()
        exif[0x010F] = "CameraMaker"  # Make
        exif.get_ifd(0x8825)[2] = (30.0, 2.0, 0.0)  # GPSLatitude
        options["exif"] = exif.tobytes()
    image.save(out, format=fmt, **options)
    return out.getvalue() + after
