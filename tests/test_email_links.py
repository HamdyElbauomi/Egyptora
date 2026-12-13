"""SEC-013: confirming the email address and resetting a forgotten password, by single-use email links."""

import logging
import re
from datetime import date, timedelta

import pytest
from sqlalchemy import text

from app.core import clock, jobs, mailer
from app.core.config import settings
from app.core.database import engine
from app.modules.accounts.links import _hash
from tests.conftest import API, auth_header
from tests.test_offers import PDF, company, hotel, offer  # noqa: F401  pytest fixtures and helper
from tests.test_rate_limits import limits_on  # noqa: F401
from tests.test_trips import admin, uid  # noqa: F401

LINK = re.compile(r"/(verify-email|reset-password)\?token=([\w-]+)")


def link_in_last_email(to: str, kind: str) -> str:
    mail = next(m for m in reversed(mailer.outbox) if m.to == to)
    found = LINK.search(mail.body)
    assert found and found.group(1) == kind, mail.body
    assert mail.body.count(settings.frontend_url) == 1
    return found.group(2)


def sign_up(client, email: str) -> dict:
    res = client.post(
        f"{API}/auth/register", json={"name": "Nour", "email": email, "password": "password123", "accept_terms": True}
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def me(client, headers) -> dict:
    return client.get(f"{API}/me", headers=headers).json()


def expire(token: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE account_tokens SET expires_at = now() - interval '1 minute' WHERE token_hash = :h"),
            {"h": _hash(token)},
        )


# ---------- confirming the email ----------


def test_sign_up_sends_a_confirmation_link(client):
    email = f"confirm-{uid()}@test.dev"
    headers = sign_up(client, email)
    assert me(client, headers)["email_verified"] is False
    token = link_in_last_email(email, "verify-email")
    res = client.post(f"{API}/auth/verify-email", json={"token": token})  # no login needed: another device
    assert res.status_code == 200 and res.json()["email_verified"] is True
    assert me(client, headers)["email_verified"] is True
    assert client.post(f"{API}/auth/verify-email", json={"token": token}).status_code == 400  # once only


@pytest.mark.parametrize("token", ["x" * 43, "not-a-real-token-but-long-enough"])
def test_wrong_links_are_refused(client, token):
    res = client.post(f"{API}/auth/verify-email", json={"token": token})
    assert res.status_code == 400 and "not valid or has expired" in res.json()["detail"]


def test_expired_confirmation_link(client):
    email = f"late-{uid()}@test.dev"
    sign_up(client, email)
    token = link_in_last_email(email, "verify-email")
    expire(token)
    assert client.post(f"{API}/auth/verify-email", json={"token": token}).status_code == 400


def test_resend_replaces_the_old_link(client):
    email = f"resend-{uid()}@test.dev"
    headers = sign_up(client, email)
    first = link_in_last_email(email, "verify-email")
    assert client.post(f"{API}/me/verify-email", headers=headers).status_code == 202
    second = link_in_last_email(email, "verify-email")
    assert first != second
    assert client.post(f"{API}/auth/verify-email", json={"token": first}).status_code == 400
    assert client.post(f"{API}/auth/verify-email", json={"token": second}).status_code == 200
    assert client.post(f"{API}/me/verify-email", headers=headers).status_code == 409  # already confirmed
    assert client.post(f"{API}/me/verify-email").status_code == 401


def test_tokens_are_stored_as_hashes(client):
    email = f"hash-{uid()}@test.dev"
    sign_up(client, email)
    token = link_in_last_email(email, "verify-email")
    with engine.connect() as conn:
        stored = conn.scalars(text("SELECT token_hash FROM account_tokens")).all()
    assert token not in stored and _hash(token) in stored


# ---------- what needs a confirmed email ----------


def test_booking_needs_a_confirmed_email(client, hotel, company):  # noqa: F811
    h = hotel(f"Confirm Hotel {uid()}")
    seller, _ = company(f"Confirm Seller {uid()}")
    o = offer(client, seller, h["id"], 900)
    email = f"booker-{uid()}@test.dev"
    headers = sign_up(client, email)
    body = {"offer_id": o["id"], "check_in": (clock.today() + timedelta(days=10)).isoformat(), "nights": 1,
            "guest_name": "Nour", "guest_phone": "01001234567", "accept_terms": True}  # fmt: skip
    refused = client.post(f"{API}/bookings", json=body, headers=headers)
    assert refused.status_code == 403 and "Confirm your email" in refused.json()["detail"]
    client.post(f"{API}/auth/verify-email", json={"token": link_in_last_email(email, "verify-email")})
    assert client.post(f"{API}/bookings", json=body, headers=headers).status_code == 201


def test_company_approval_needs_a_confirmed_email(client, admin):  # noqa: F811
    email = f"partner-{uid()}@test.dev"
    form = {"owner_name": "Owner", "email": email, "password": "password123",
            "company_name": f"Unconfirmed Co {uid()}", "license_no": "ETA-1", "accept_terms": "true"}  # fmt: skip
    res = client.post(f"{API}/company/register", data=form, files={"license_file": ("l.pdf", PDF, "application/pdf")})
    assert res.status_code == 201
    company_id = res.json()["company"]["id"]
    checklist = {"license_verified": True, "google_rating": 4.0, "years_active": 5, "social_presence": 4}
    refused = client.post(f"{API}/admin/companies/{company_id}/approve", json=checklist, headers=admin)
    assert refused.status_code == 409 and "confirmed its email" in refused.json()["detail"]
    client.post(f"{API}/auth/verify-email", json={"token": link_in_last_email(email, "verify-email")})
    assert client.post(f"{API}/admin/companies/{company_id}/approve", json=checklist, headers=admin).status_code == 200


# ---------- forgotten password ----------


def forgot(client, email):
    return client.post(f"{API}/auth/password/forgot", json={"email": email})


def test_reset_a_forgotten_password(client):
    email = f"forgot-{uid()}@test.dev"
    headers = sign_up(client, email)
    res = forgot(client, email)
    assert res.status_code == 202
    token = link_in_last_email(email, "reset-password")
    done = client.post(f"{API}/auth/password/reset", json={"token": token, "new_password": "brand-new-pass"})
    assert done.status_code == 200, done.text
    old = client.post(f"{API}/auth/login", json={"email": email, "password": "password123"})
    new = client.post(f"{API}/auth/login", json={"email": email, "password": "brand-new-pass"})
    assert (old.status_code, new.status_code) == (401, 200)
    assert client.get(f"{API}/me", headers=headers).status_code == 401  # signed out everywhere (SEC-007)
    fresh = {"Authorization": f"Bearer {new.json()['access_token']}"}
    assert me(client, fresh)["email_verified"] is True  # the reset link proved the inbox too
    again = client.post(f"{API}/auth/password/reset", json={"token": token, "new_password": "another-pass"})
    assert again.status_code == 400


def test_forgot_answers_the_same_for_unknown_emails(client):
    known = f"known-{uid()}@test.dev"
    sign_up(client, known)
    sent_before = len(mailer.outbox)
    unknown = forgot(client, f"nobody-{uid()}@test.dev")
    assert unknown.status_code == 202 and len(mailer.outbox) == sent_before  # nothing sent
    assert unknown.json() == forgot(client, known).json()


def test_reset_link_expires_and_new_password_is_checked(client):
    email = f"expiry-{uid()}@test.dev"
    sign_up(client, email)
    forgot(client, email)
    token = link_in_last_email(email, "reset-password")
    short = client.post(f"{API}/auth/password/reset", json={"token": token, "new_password": "short"})
    assert short.status_code == 422
    expire(token)
    late = client.post(f"{API}/auth/password/reset", json={"token": token, "new_password": "long-enough-pass"})
    assert late.status_code == 400


def test_a_new_reset_link_cancels_the_previous_one(client):
    email = f"twice-{uid()}@test.dev"
    sign_up(client, email)
    forgot(client, email)
    first = link_in_last_email(email, "reset-password")
    forgot(client, email)
    second = link_in_last_email(email, "reset-password")
    assert (
        client.post(f"{API}/auth/password/reset", json={"token": first, "new_password": "pass-one-1"}).status_code
        == 400
    )
    assert (
        client.post(f"{API}/auth/password/reset", json={"token": second, "new_password": "pass-two-2"}).status_code
        == 200
    )


def test_reset_emails_are_capped_per_address_and_unlock_the_account(client, limits_on, monkeypatch):  # noqa: F811
    from app.core import rate_limit

    email = f"capped-{uid()}@test.dev"
    auth_header(client, email)
    monkeypatch.setattr(rate_limit, "LOGIN_FAILURES_PER_EMAIL", 2)
    for _ in range(2):
        client.post(f"{API}/auth/login", json={"email": email, "password": "wrong-password"})
    assert client.post(f"{API}/auth/login", json={"email": email, "password": "password123"}).status_code == 429

    before = len([m for m in mailer.outbox if m.to == email])
    answers = {forgot(client, email).status_code for _ in range(rate_limit.RESET_EMAILS_PER_ADDRESS + 2)}
    sent = len([m for m in mailer.outbox if m.to == email]) - before
    assert answers == {202} and sent == rate_limit.RESET_EMAILS_PER_ADDRESS

    token = link_in_last_email(email, "reset-password")
    client.post(f"{API}/auth/password/reset", json={"token": token, "new_password": "fresh-password"})
    assert client.post(f"{API}/auth/login", json={"email": email, "password": "fresh-password"}).status_code == 200


# ---------- email in production ----------


def test_production_never_logs_or_keeps_email_text(monkeypatch, caplog):
    monkeypatch.setattr(settings, "environment", "prod")
    monkeypatch.setattr(settings, "smtp_host", "127.0.0.1")
    monkeypatch.setattr(settings, "smtp_port", 9)  # nothing listens: sending fails
    before = len(mailer.outbox)
    with caplog.at_level(logging.INFO, logger="egyptora.mail"):
        mailer.send_email(
            "someone@example.com", "Reset your Egyptora password", "secret link /reset-password?token=abc"
        )
        while jobs.run_one():  # the worker's part (BE-005)
            pass
    assert len(mailer.outbox) == before
    logged = " ".join(f"{r.getMessage()} {r.__dict__}" for r in caplog.records)
    assert "token=abc" not in logged and "someone@" not in logged and "example.com" in logged
