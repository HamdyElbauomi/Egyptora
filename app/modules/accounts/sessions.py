"""Signed-in sessions: sign out for real, single-use refresh tokens, sign out everywhere (SEC-007). Owner: Person 1.

Why: tokens used to be stateless. Signing out did nothing on the server, a stolen refresh token worked for 14
days, and changing the password left every old session signed in.

How:
- Signing in starts a session row (user_sessions). Both tokens carry its id ("sid"); every request checks that
  the session exists, belongs to the user, is not revoked and has not expired (one primary-key lookup).
- A refresh token is single-use. Refreshing stores the hash of the new token's id and returns a new pair.
- Using a refresh token twice means it was copied: the session is revoked at once (both tokens stop working).
  Exception: the token it just replaced, within REUSE_GRACE, is answered 401 without revoking, because two
  browser tabs can refresh at the same moment.
- Sign out revokes this session; "sign out everywhere", a password change (other sessions) and a password reset
  (all sessions) revoke many. Tokens issued before sessions existed have no sid and must sign in again.
"""

import hashlib
import logging
import random
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.modules.accounts.models import User, UserSession
from app.modules.accounts.schemas import TokensOut

log = logging.getLogger("egyptora.sessions")
REUSE_GRACE = timedelta(seconds=60)
CLEANUP_CHANCE = 0.02
ENDED = "Your session has ended. Please sign in again."


def _hash(jti: str) -> str:
    return hashlib.sha256(jti.encode()).hexdigest()


def _pair(user: User, session: UserSession, jti: str) -> TokensOut:
    return TokensOut(
        access_token=create_access_token(user.id, user.role, session.id),
        refresh_token=create_refresh_token(user.id, user.role, session.id, jti),
        role=user.role,
    )


def start(db: Session, user: User) -> TokensOut:
    """A new session for a sign-in or a sign-up. The caller commits."""
    now = datetime.now(UTC)
    jti = secrets.token_hex(16)
    session = UserSession(
        id=secrets.token_hex(16),
        user_id=user.id,
        refresh_jti_hash=_hash(jti),
        last_used_at=now,
        expires_at=now + timedelta(days=settings.refresh_token_days),
    )
    db.add(session)
    if random.random() < CLEANUP_CHANCE:  # noqa: S311 - housekeeping, not security
        old = now - timedelta(days=30)
        db.execute(delete(UserSession).where(or_(UserSession.expires_at < old, UserSession.revoked_at < old)))
    db.flush()
    return _pair(user, session, jti)


def is_active(session: UserSession | None, user_id: int, now: datetime | None = None) -> bool:
    now = now or datetime.now(UTC)
    return (
        session is not None and session.user_id == user_id and session.revoked_at is None and session.expires_at > now
    )


def refresh(db: Session, refresh_token: str) -> TokensOut:
    """Swaps a refresh token for a new pair, or raises 401. Revokes the session when a used token comes back."""
    try:
        payload = decode_token(refresh_token, "refresh")
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token") from exc
    sid, jti, user_id = payload.get("sid"), payload.get("jti"), int(payload["sub"])
    session = db.get(UserSession, sid, with_for_update=True) if sid and jti else None
    now = datetime.now(UTC)
    if not is_active(session, user_id, now):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, ENDED)
    presented = _hash(jti)
    if presented != session.refresh_jti_hash:
        just_replaced = (
            presented == session.previous_jti_hash and session.rotated_at and now - session.rotated_at < REUSE_GRACE
        )
        if not just_replaced:
            session.revoked_at, session.revoke_reason = now, "refresh_reuse"
            db.commit()
            log.warning("a used refresh token came back: session revoked (user %s)", user_id)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, ENDED)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, ENDED)
    new_jti = secrets.token_hex(16)
    session.previous_jti_hash, session.refresh_jti_hash = session.refresh_jti_hash, _hash(new_jti)
    session.rotated_at = session.last_used_at = now
    session.expires_at = now + timedelta(days=settings.refresh_token_days)
    db.commit()
    return _pair(user, session, new_jti)


def revoke(db: Session, sid: str, reason: str) -> None:
    db.execute(
        update(UserSession)
        .where(UserSession.id == sid, UserSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC), revoke_reason=reason)
    )


def revoke_all(db: Session, user_id: int, reason: str, keep: str | None = None) -> int:
    """Ends every session of the user, except `keep` (the device making the change). Returns how many."""
    query = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if keep:
        query = query.where(UserSession.id != keep)
    return db.execute(query.values(revoked_at=datetime.now(UTC), revoke_reason=reason)).rowcount


def active_count(db: Session, user_id: int) -> int:
    now = datetime.now(UTC)
    return len(
        db.scalars(
            select(UserSession.id).where(
                UserSession.user_id == user_id, UserSession.revoked_at.is_(None), UserSession.expires_at > now
            )
        ).all()
    )
