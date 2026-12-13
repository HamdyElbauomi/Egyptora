"""SEC-012: sign-in and password-reset answers don't reveal which emails have accounts, by content or by timing."""

import time
from statistics import median

from app.core.security import _stand_in_hash, hash_password, verify_password
from tests.conftest import API, auth_header
from tests.test_trips import uid


def timed(fn, runs=5) -> float:
    took = []
    for _ in range(runs):
        start = time.perf_counter()
        fn()
        took.append(time.perf_counter() - start)
    return median(took)


def test_unknown_email_never_matches_even_with_the_stand_in_password():
    assert verify_password("anything", None) is False
    assert verify_password("x" * 100, None) is False
    assert verify_password("right", hash_password("right")) is True


def test_the_stand_in_hash_costs_as_much_as_a_real_one():
    real = hash_password("password123")
    assert _stand_in_hash()[:7] == real[:7]  # same algorithm and cost factor, e.g. "$2b$12$"


def test_sign_in_answer_and_timing_are_the_same_for_unknown_emails(client):
    email = f"enum-{uid()}@test.dev"
    auth_header(client, email)
    _stand_in_hash()  # made once per process; don't count that first time

    def attempt(address):
        res = client.post(f"{API}/auth/login", json={"email": address, "password": "wrong-password"})
        assert res.status_code == 401 and res.json()["detail"] == "Wrong email or password"

    known = timed(lambda: attempt(email))
    unknown = timed(lambda: attempt(f"nobody-{uid()}@test.dev"))
    # both are one bcrypt check (hundreds of ms); without it an unknown email answered in a few ms
    assert 0.5 < unknown / known < 2, (known, unknown)


def test_forgot_password_answer_does_not_depend_on_the_account(client, monkeypatch):
    """The timing side (the email goes out after the answer) is checked against a slow mail server in the e2e run."""
    email = f"enum-{uid()}@test.dev"
    auth_header(client, email)
    sent = []
    monkeypatch.setattr("app.modules.accounts.links.send_email", lambda to, subject, body, **_: sent.append(to))

    def ask(address):
        res = client.post(f"{API}/auth/password/forgot", json={"email": address})
        return res.status_code, res.json()["detail"]

    assert ask(email) == ask(f"nobody-{uid()}@test.dev")
    assert sent == [email]  # the email still goes out, once
