"""BE-001: over-long input is a 422 naming the field, never a 500 from the database or bcrypt."""

import pytest

from app.core.limits import MAX_PASSWORD_BYTES
from app.core.security import hash_password, verify_password
from app.main import app
from tests.conftest import API, auth_header
from tests.test_trips import PDF, admin, uid  # noqa: F401  (admin is a fixture)

LONG_PASSWORD = "p" * 80
ARABIC_PASSWORD = "كلمة" * 10  # 40 characters but 80 bytes


def register(client, **changes):
    body = {"name": "Limits", "email": f"limits-{uid()}@test.dev", "password": "password123", "accept_terms": True}
    body |= changes
    return client.post(f"{API}/auth/register", json=body)


def field_of(res) -> str:
    return " ".join(str(part) for error in res.json()["detail"] for part in error["loc"])


# ---------- passwords and language (the 500s found in the audit) ----------


@pytest.mark.parametrize("password", [LONG_PASSWORD, ARABIC_PASSWORD])
def test_register_with_a_password_over_72_bytes_is_a_422(client, password):
    res = register(client, password=password)
    assert res.status_code == 422 and "password" in field_of(res)


def test_register_with_exactly_72_bytes_works(client):
    assert register(client, password="p" * MAX_PASSWORD_BYTES).status_code == 201


def test_register_with_an_unknown_language_is_a_422(client):
    res = register(client, language="english-language")
    assert res.status_code == 422 and "language" in field_of(res)


def test_register_in_arabic_works(client):
    res = register(client, language="ar")
    assert res.status_code == 201
    me = client.get(f"{API}/me", headers={"Authorization": f"Bearer {res.json()['access_token']}"})
    assert me.json()["language"] == "ar"


def test_login_with_a_password_over_72_bytes_is_a_422(client):
    res = client.post(f"{API}/auth/login", json={"email": "nobody@test.dev", "password": LONG_PASSWORD})
    assert res.status_code == 422


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"language": "english-language"}, "language"),
        ({"current_password": "password123", "new_password": LONG_PASSWORD}, "new_password"),
        ({"current_password": LONG_PASSWORD, "new_password": "password456"}, "current_password"),
    ],
)
def test_update_me_limits(client, body, field):
    me = auth_header(client, f"limits-me-{uid()}@test.dev")
    res = client.patch(f"{API}/me", json=body, headers=me)
    assert res.status_code == 422 and field in field_of(res)


def test_verify_password_treats_over_long_input_as_a_miss():
    stored = hash_password("password123")
    assert verify_password("x" * 100, stored) is False


# ---------- company sign-up form ----------


def company_form(**changes):
    form = {
        "owner_name": "Owner",
        "email": f"limits-co-{uid()}@test.dev",
        "password": "password123",
        "company_name": f"Limits Co {uid()}",
        "license_no": "ETA-1",
        "accept_terms": "true",
        **changes,
    }
    return form


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"phone": "1" * 41}, "phone"),
        ({"website": "javascript:alert(1)"}, "website"),  # SEC-015
        ({"website": "ftp://files.example.com"}, "website"),
        ({"website": "sunrise travel"}, "website"),
        ({"password": LONG_PASSWORD}, "password"),
        ({"password": ARABIC_PASSWORD}, "password"),
    ],
)
def test_company_register_limits(client, changes, field):
    files = {"license_file": ("l.pdf", PDF, "application/pdf")}
    res = client.post(f"{API}/company/register", data=company_form(**changes), files=files)
    assert res.status_code == 422 and field in res.text


@pytest.mark.parametrize(
    ("website", "stored"),
    [("https://sunrise-travel.example", "https://sunrise-travel.example/"), ("", None), ("  ", None)],
)
def test_company_register_accepts_http_links_or_nothing(client, website, stored):
    files = {"license_file": ("l.pdf", PDF, "application/pdf")}
    res = client.post(f"{API}/company/register", data=company_form(website=website), files=files)
    assert res.status_code == 201, res.text
    assert res.json()["company"]["website"] == stored  # stored the way PATCH /company/me stores it


# ---------- text fields stored as TEXT ----------


def test_review_comment_is_limited(client):
    me = auth_header(client, f"limits-rev-{uid()}@test.dev")
    res = client.post(f"{API}/companies/1/reviews", json={"rating": 5, "comment": "x" * 2001}, headers=me)
    assert res.status_code == 422 and "comment" in field_of(res)


@pytest.mark.parametrize(
    ("path", "body", "field"),
    [
        ("/admin/hotels", {"city_id": 1, "name": "Long Hotel", "amenities": ["pool"] * 41}, "amenities"),
        ("/admin/hotels", {"city_id": 1, "name": "Long Hotel", "amenities": ["x" * 61]}, "amenities"),
        ("/admin/hotels", {"city_id": 1, "name": "Long Hotel", "address": "x" * 301}, "address"),
        (
            "/admin/places",
            {"city_id": 1, "name": "Long Place", "type": "monument", "verified_info": "x" * 20001},
            "verified_info",
        ),
        ("/admin/cities", {"name": "Long City", "image_url": "https://x.dev/" + "x" * 2048}, "image_url"),
    ],
)
def test_admin_text_fields_are_limited(client, admin, path, body, field):  # noqa: F811
    res = client.post(f"{API}{path}", json=body, headers=admin)
    assert res.status_code == 422 and field in field_of(res)


# ---------- every request field has a limit ----------


def test_every_text_field_in_a_request_has_a_limit():
    """New request fields need a length (or enum/format/pattern), and lists a max size: see app/core/limits.py."""
    spec = app.openapi()
    schemas = spec["components"]["schemas"]
    missing = []

    def check(name, schema, seen):
        if name in seen:
            return
        seen.add(name)
        for prop, prop_schema in schema.get("properties", {}).items():
            for v in prop_schema.get("anyOf", [prop_schema]):
                if "$ref" in v:
                    ref = v["$ref"].split("/")[-1]
                    check(ref, schemas[ref], seen)
                elif v.get("type") == "string" and not ({"maxLength", "enum", "const", "format", "pattern"} & v.keys()):
                    missing.append(f"{name}.{prop}")
                elif v.get("type") == "array":
                    items = v.get("items", {})
                    if items.get("format") == "binary" or items.get("contentMediaType"):
                        continue  # uploaded files: limited by size in app/core/storage.py
                    if "maxItems" not in v:
                        missing.append(f"{name}.{prop} (list size)")
                    if items.get("type") == "string" and not ({"maxLength", "enum"} & items.keys()):
                        missing.append(f"{name}.{prop} (each item)")
                    if "$ref" in items:
                        ref = items["$ref"].split("/")[-1]
                        check(ref, schemas[ref], seen)

    for path, operations in spec["paths"].items():
        if path.startswith(f"{API}/ai/"):
            continue  # the AI pieces' admin-only test routes (SEC-003), not part of the app
        for method, operation in operations.items():
            if method not in ("post", "put", "patch"):
                continue
            for content in operation.get("requestBody", {}).get("content", {}).values():
                ref = content["schema"].get("$ref", "")
                if ref:
                    name = ref.split("/")[-1]
                    check(name, schemas[name], set())
    assert sorted(set(missing)) == [], sorted(set(missing))
