"""SEC-007: sign out for real, single-use refresh tokens, and password changes that sign other devices out."""

from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.modules.accounts import sessions
from tests.conftest import API, auth_header
from tests.test_trips import uid


def sign_in(client, email, password="password123"):
    res = client.post(f"{API}/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def bearer(tokens):
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def me_status(client, tokens):
    return client.get(f"{API}/me", headers=bearer(tokens)).status_code


def refresh(client, tokens):
    return client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]})


def user(client):
    email = f"sess-{uid()}@test.dev"
    auth_header(client, email)
    return email


def test_sign_out_ends_both_tokens_at_once(client):
    tokens = sign_in(client, user(client))
    assert me_status(client, tokens) == 200
    assert client.post(f"{API}/auth/logout", headers=bearer(tokens)).status_code == 204
    assert me_status(client, tokens) == 401  # the access token too, not only after it expires
    assert refresh(client, tokens).status_code == 401


def test_sign_out_ends_only_this_device(client):
    email = user(client)
    phone, laptop = sign_in(client, email), sign_in(client, email)
    client.post(f"{API}/auth/logout", headers=bearer(phone))
    assert (me_status(client, phone), me_status(client, laptop)) == (401, 200)


def test_sign_out_everywhere(client):
    email = user(client)
    phone, laptop = sign_in(client, email), sign_in(client, email)
    assert client.post(f"{API}/auth/logout-all", headers=bearer(laptop)).status_code == 204
    assert (me_status(client, phone), me_status(client, laptop)) == (401, 401)
    assert sign_in(client, email)  # can still sign in again


def test_refresh_tokens_work_once_and_rotate(client):
    first = sign_in(client, user(client))
    second = refresh(client, first)
    assert second.status_code == 200
    second = second.json()
    assert second["refresh_token"] != first["refresh_token"]
    third = refresh(client, second)
    assert third.status_code == 200 and me_status(client, third.json()) == 200


def test_a_reused_refresh_token_ends_the_session(client, monkeypatch):
    first = sign_in(client, user(client))
    second = refresh(client, first).json()
    third = refresh(client, second).json()  # `first` is now two rotations old: someone copied it
    reused = refresh(client, first)
    assert reused.status_code == 401
    assert me_status(client, third) == 401 and refresh(client, third).status_code == 401  # the thief and the owner


def test_two_tabs_refreshing_together_do_not_sign_out(client):
    first = sign_in(client, user(client))
    tab_a = refresh(client, first).json()
    tab_b = refresh(client, first)  # the other tab sent the same token a moment later
    assert tab_b.status_code == 401  # it gets no new pair, but nothing is revoked
    assert me_status(client, tab_a) == 200 and refresh(client, tab_a).status_code == 200


def test_the_grace_for_two_tabs_is_short(client, monkeypatch):
    first = sign_in(client, user(client))
    newer = refresh(client, first).json()
    with engine.begin() as conn:  # the replaced token comes back two minutes later: that's a copy
        conn.execute(text("UPDATE user_sessions SET rotated_at = rotated_at - interval '2 minutes'"))
    assert refresh(client, first).status_code == 401
    assert me_status(client, newer) == 401


def test_password_change_signs_out_other_devices(client):
    email = user(client)
    phone, laptop = sign_in(client, email), sign_in(client, email)
    body = {"current_password": "password123", "new_password": "password456"}
    assert client.patch(f"{API}/me", json=body, headers=bearer(laptop)).status_code == 200
    assert (me_status(client, phone), me_status(client, laptop)) == (401, 200)  # the device that changed it stays
    assert refresh(client, phone).status_code == 401


def test_tokens_from_before_sessions_are_refused(client):
    email = user(client)
    user_id = client.get(f"{API}/me", headers=bearer(sign_in(client, email))).json()["id"]
    now = datetime.now(UTC)
    old = jwt.encode(
        {"sub": str(user_id), "role": "traveler", "type": "access", "iat": now, "exp": now + timedelta(minutes=5)},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {old}"}).status_code == 401


def test_a_session_of_someone_else_is_refused(client):
    mine, theirs = sign_in(client, user(client)), sign_in(client, user(client))
    my_claims = jwt.decode(mine["access_token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    their_sid = jwt.decode(theirs["access_token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm])["sid"]
    forged = jwt.encode({**my_claims, "sid": their_sid}, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_sessions_are_counted_and_expire(client):
    email = user(client)
    tokens = sign_in(client, email)
    user_id = client.get(f"{API}/me", headers=bearer(tokens)).json()["id"]
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE user_sessions SET expires_at = now() - interval '1 second' WHERE user_id = :u"), {"u": user_id}
        )
    assert me_status(client, tokens) == 401 and refresh(client, tokens).status_code == 401
    from app.core.database import SessionLocal

    with SessionLocal() as db:
        assert sessions.active_count(db, user_id) == 0
