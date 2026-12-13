"""SEC-006: company licences and scan photos are private; place photos stay public."""

import time
from urllib.parse import parse_qs, urlsplit

import pytest

from app.core import storage
from app.core.storage import LINK_STEP_SECONDS, link_for
from tests.conftest import API, auth_header, image_bytes
from tests.test_scans import admin as scans_admin  # noqa: F401  (pytest fixtures)
from tests.test_scans import photo, traveler  # noqa: F401
from tests.test_trips import PDF, admin, make_company, uid  # noqa: F401


def stored_path(link: str) -> str:
    """The stored /uploads/... URL a signed link stands for."""
    return "/uploads/" + urlsplit(link).path.removeprefix(f"{API}/files/")


def query(link: str) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(urlsplit(link).query).items()}


@pytest.fixture
def company(client, admin):  # noqa: F811
    headers = make_company(client, admin, f"Private Co {uid()}")
    return headers, client.get(f"{API}/company/me", headers=headers).json()


# ---------- company licences ----------


def test_licence_link_is_signed_and_opens_the_file(client, company):
    _, me = company
    link = me["license_doc_url"]
    assert link.startswith(f"{API}/files/companies/") and {"expires", "signature"} <= query(link).keys()
    res = client.get(link)  # no login header: <a href> and <img src> must work
    assert res.status_code == 200 and res.content == PDF
    assert res.headers["content-type"] == "application/pdf" and res.headers["x-content-type-options"] == "nosniff"


def test_licence_is_not_public(client, company):
    _, me = company
    assert client.get(stored_path(me["license_doc_url"])).status_code == 404


def test_admin_gets_a_working_licence_link(client, admin, company):  # noqa: F811
    _, me = company
    detail = client.get(f"{API}/admin/companies/{me['id']}", headers=admin).json()
    assert client.get(detail["license_doc_url"]).status_code == 200


def test_public_company_page_has_no_licence(client, company):
    _, me = company
    assert "license_doc_url" not in client.get(f"{API}/companies/{me['id']}").json()


@pytest.mark.parametrize("change", ["signature", "expires", "path", "missing"])
def test_tampered_links_are_refused(client, company, change):
    _, me = company
    link = me["license_doc_url"]
    parts, q = urlsplit(link), query(link)
    if change == "signature":
        bad = f"{parts.path}?expires={q['expires']}&signature={'0' * 64}"
    elif change == "expires":
        bad = f"{parts.path}?expires={int(q['expires']) + LINK_STEP_SECONDS}&signature={q['signature']}"
    elif change == "path":
        bad = f"{parts.path.rsplit('/', 1)[0]}/other.pdf?{parts.query}"
    else:
        bad = parts.path
    assert client.get(bad).status_code in (403, 422)


def test_expired_link_is_refused(client, company, monkeypatch):
    _, me = company
    link = link_for(stored_path(me["license_doc_url"]), now=time.time() - 3 * LINK_STEP_SECONDS)
    assert client.get(link).status_code == 403


def test_links_last_15_to_30_minutes_and_stay_stable():
    now = 1_800_000_123
    expires = int(query(link_for("/uploads/companies/1/x.pdf", now=now))["expires"])
    assert 15 * 60 <= expires - now <= 30 * 60
    assert link_for("/uploads/companies/1/x.pdf", now=now) == link_for("/uploads/companies/1/x.pdf", now=now + 60)


def test_path_traversal_is_refused(client):
    sneaky = "companies/../../../etc/passwd"
    expires = int(time.time()) + 600
    link = f"{API}/files/{sneaky}?expires={expires}&signature={storage._signature(sneaky, expires)}"
    assert client.get(link).status_code == 404  # even with a valid signature, nothing outside the upload folder


# ---------- scan photos ----------


def test_scan_photo_is_private_and_the_owner_gets_a_link(client, traveler):  # noqa: F811
    res = client.post(f"{API}/scans", files={"photo": photo("", 0.2)}, headers=traveler)
    assert res.status_code == 201, res.text
    link = res.json()["image_url"]
    assert link.startswith(f"{API}/files/scans/")
    assert client.get(link).status_code == 200
    assert client.get(stored_path(link)).status_code == 404
    mine = client.get(f"{API}/scans", headers=traveler).json()["data"][0]["image_url"]
    assert client.get(mine).status_code == 200


def test_admin_review_queue_gets_scan_links(client, scans_admin, traveler):  # noqa: F811
    client.post(f"{API}/scans", files={"photo": photo("", 0.1)}, headers=traveler)
    queue = client.get(f"{API}/admin/ai/scans", headers=scans_admin).json()["data"]
    assert queue and all(item["image_url"].startswith(f"{API}/files/scans/") for item in queue)


# ---------- place photos stay public ----------


def test_place_photos_are_public(client, scans_admin):  # noqa: F811
    city = client.post(f"{API}/admin/cities", json={"name": f"Photo City {uid()}"}, headers=scans_admin).json()
    body = {"city_id": city["id"], "name": f"Photo Place {uid()}", "type": "monument"}
    place = client.post(f"{API}/admin/places", json=body, headers=scans_admin).json()
    image = ("p.jpg", image_bytes(), "image/jpeg")
    res = client.post(f"{API}/admin/places/{place['id']}/images", files={"files": image}, headers=scans_admin)
    assert res.status_code == 201, res.text
    url = res.json()[0]["image_url"]
    assert url.startswith("/uploads/places/")
    assert client.get(url).status_code == 200


def test_other_travelers_scans_are_not_listed(client, traveler):  # noqa: F811
    client.post(f"{API}/scans", files={"photo": photo("", 0.2)}, headers=traveler)
    other = auth_header(client, f"private-other-{uid()}@test.dev")
    assert client.get(f"{API}/scans", headers=other).json()["total"] == 0
