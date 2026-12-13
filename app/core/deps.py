"""Shared FastAPI dependencies: database session, current user, role checks.

Owner: Person 1. Everyone uses these in their routers:

    @router.get("/something")
    def handler(user: User = Depends(require_role("traveler")), db: Session = Depends(get_db)):
        ...
"""

from collections.abc import Callable
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.audit import note_actor
from app.core.database import get_db
from app.core.logs import request_state
from app.core.security import decode_token
from app.modules.accounts.models import User, UserSession
from app.modules.accounts.sessions import ENDED, is_active

bearer = HTTPBearer(auto_error=False)


@dataclass
class Auth:
    user: User
    session: UserSession


def get_auth(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Auth:
    """The signed-in user and their session (SEC-007): a token whose session was ended is refused."""
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    try:
        payload = decode_token(creds.credentials, "access")
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc
    user_id, sid = int(payload["sub"]), payload.get("sid")
    session = db.get(UserSession, sid) if sid else None
    if not is_active(session, user_id):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, ENDED)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    state = request_state.get()
    if state is not None:
        state["ai_off"] = not user.ai_enabled  # PRIV-003: read by the model client
    return Auth(user=user, session=session)


def get_current_user(auth: Auth = Depends(get_auth)) -> User:
    return auth.user


def require_role(*roles: str) -> Callable[..., User]:
    """Dependency factory: require_role("admin"), require_role("company"), require_role("traveler", "admin")."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Requires role: {', '.join(roles)}")
        note_actor(user)  # SEC-014: admin and company writes are audited
        return user

    return checker


def not_implemented(owner: str) -> HTTPException:
    """Placeholder for endpoints not built yet. Replace the `raise not_implemented(...)` line with real code."""
    return HTTPException(status.HTTP_501_NOT_IMPLEMENTED, f"Not implemented yet (owner: {owner})")
