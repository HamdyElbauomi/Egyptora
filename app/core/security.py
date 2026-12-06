"""Password hashing and JWT tokens.

Owner: Person 1.
"""

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import settings
from app.core.limits import MAX_PASSWORD_BYTES


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    # bcrypt refuses passwords over 72 bytes with an error; no stored password can be that long, so it's a miss
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        return False
    return bcrypt.checkpw(password.encode(), password_hash.encode())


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
