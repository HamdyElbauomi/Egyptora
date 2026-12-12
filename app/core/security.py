"""Password hashing and JWT tokens.

Owner: Person 1.
"""

import secrets
from datetime import UTC, datetime, timedelta
from functools import cache

import bcrypt
import jwt

from app.core.config import settings
from app.core.limits import MAX_PASSWORD_BYTES


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


@cache
def _stand_in_hash() -> str:
    """A hash of a random password nobody knows, made with the same cost as real ones."""
    return hash_password(secrets.token_urlsafe(32))


def verify_password(password: str, password_hash: str | None) -> bool:
    """password_hash=None means there is no such account. A stand-in hash is still checked, so a sign-in with an
    unknown email takes as long as one with a wrong password and the timing doesn't tell which emails have
    accounts (SEC-012). It never matches."""
    # bcrypt refuses passwords over 72 bytes with an error; no stored password can be that long, so it's a miss
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        return False
    matches = bcrypt.checkpw(password.encode(), (password_hash or _stand_in_hash()).encode())
    return matches and password_hash is not None


def _token(user_id: int, role: str, kind: str, lifetime: timedelta, **claims: str) -> str:
    now = datetime.now(UTC)
    payload = {"sub": str(user_id), "role": role, "type": kind, "iat": now, "exp": now + lifetime, **claims}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: int, role: str, sid: str) -> str:
    """sid: the session (app/modules/accounts/sessions.py). A token whose session is ended is refused."""
    return _token(user_id, role, "access", timedelta(minutes=settings.access_token_minutes), sid=sid)


def create_refresh_token(user_id: int, role: str, sid: str, jti: str) -> str:
    """jti: this refresh token's own id; it can be swapped for new tokens once."""
    return _token(user_id, role, "refresh", timedelta(days=settings.refresh_token_days), sid=sid, jti=jti)


def decode_token(token: str, expected_type: str) -> dict:
    """Raises jwt.PyJWTError if the token is invalid, expired or of the wrong type."""
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("wrong token type")
    return payload
