"""Feature T1 · Sign up and account. Owner: Person 1.

Already working, because every other person needs login and the role check from day one.
"""

from datetime import UTC, datetime

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.rate_limit import (
    LIMITS,
    by_ip,
    by_user,
    check,
    check_login_lock,
    clear_login_failures,
    record_login_failure,
    reset_email_allowed,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.modules.accounts import links
from app.modules.accounts.models import User
from app.modules.accounts.schemas import (
    AccountMessageOut,
    ForgotPasswordIn,
    LoginIn,
    RefreshIn,
    RegisterIn,
    ResetPasswordIn,
    TokenIn,
    TokensOut,
    UpdateMeIn,
    UserOut,
)

router = APIRouter(tags=["T1 · Accounts"])


def _tokens(user: User) -> TokensOut:
    return TokensOut(
        access_token=create_access_token(user.id, user.role),
        refresh_token=create_refresh_token(user.id, user.role),
        role=user.role,
    )


@router.post("/auth/register", response_model=TokensOut, status_code=201, dependencies=[Depends(by_ip("register"))])
def register(body: RegisterIn, db: Session = Depends(get_db)) -> TokensOut:
    """Why: a traveler needs an account to save trips and chat history.
    Then: the account works right away, and an email asks to confirm the address (needed before booking)."""
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        name=body.name,
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        role="traveler",
        language=body.language,
    )
    db.add(user)
    db.flush()
    token = links.issue(db, user, "verify_email")
    db.commit()
    db.refresh(user)
    links.send_verification(user, token)
    return _tokens(user)


@router.post("/auth/login", response_model=TokensOut, dependencies=[Depends(by_ip("login"))])
def login(body: LoginIn, db: Session = Depends(get_db)) -> TokensOut:
    """Why: returns the token every protected endpoint checks.
    Then: all other people use this token in their routes."""
    check_login_lock(body.email)
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        record_login_failure(body.email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    return _tokens(user)


@router.post("/auth/refresh", response_model=TokensOut, dependencies=[Depends(by_ip("refresh"))])
def refresh(body: RefreshIn, db: Session = Depends(get_db)) -> TokensOut:
    """Why: access tokens expire quickly for safety.
    Then: the front end stays logged in without asking for the password again."""
    try:
        payload = decode_token(body.refresh_token, "refresh")
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token") from exc
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return _tokens(user)


@router.post("/auth/logout", status_code=204)
def logout(_: User = Depends(get_current_user)) -> None:
    """Why: ends the session on shared devices.
    TODO(Person 1): store revoked refresh tokens if we need server-side logout.
    For now the client deletes its tokens."""


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    """Why: the app needs to know who is logged in and their role.
    Then: the front end shows the traveler, company or admin interface based on role."""
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: UpdateMeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    """Why: users change name, language or password."""
    if body.name is not None:
        user.name = body.name
    if body.language is not None:
        user.language = body.language
    if body.new_password is not None:
        check(LIMITS["password-change"], f"user:{user.id}")
        if not body.current_password or not verify_password(body.current_password, user.password_hash):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong")
        user.password_hash = hash_password(body.new_password)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ---------- email confirmation and password reset (SEC-013) ----------


@router.post("/auth/verify-email", response_model=UserOut, dependencies=[Depends(by_ip("email-link"))])
def verify_email(body: TokenIn, db: Session = Depends(get_db)) -> User:
    """Why: proves the account owns its email address; bookings and company approval need it.
    The token comes from the link in the confirmation email; it works once, for 48 hours (400 otherwise).
    No login needed: the link may be opened on another device."""
    user = links.consume(db, body.token, "verify_email")
    if user.email_verified_at is None:
        user.email_verified_at = datetime.now(UTC)
    db.commit()
    db.refresh(user)
    return user


@router.post(
    "/me/verify-email",
    response_model=AccountMessageOut,
    status_code=202,
    dependencies=[Depends(by_user("verify-email-resend"))],
)
def resend_verification(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> AccountMessageOut:
    """Why: the first email got lost or expired. Sends a new link; earlier links stop working. 409 if confirmed."""
    if user.email_verified:
        raise HTTPException(status.HTTP_409_CONFLICT, "Your email is already confirmed")
    token = links.issue(db, user, "verify_email")
    db.commit()
    links.send_verification(user, token)
    return AccountMessageOut(detail=f"We sent a new confirmation link to {user.email}.")


FORGOT_ANSWER = "If an account uses this email, we've sent it a link to choose a new password."


@router.post(
    "/auth/password/forgot",
    response_model=AccountMessageOut,
    status_code=202,
    dependencies=[Depends(by_ip("password-forgot"))],
)
def forgot_password(body: ForgotPasswordIn, db: Session = Depends(get_db)) -> AccountMessageOut:
    """Why: a traveler or company who forgot the password gets a reset link by email (valid 30 minutes, once).
    The answer is the same whether or not the email has an account, so it can't be used to find accounts;
    at most 3 emails per address per hour."""
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is not None and reset_email_allowed(user.email):
        token = links.issue(db, user, "reset_password")
        db.commit()
        links.send_password_reset(user, token)
    return AccountMessageOut(detail=FORGOT_ANSWER)


@router.post("/auth/password/reset", response_model=AccountMessageOut, dependencies=[Depends(by_ip("email-link"))])
def reset_password(body: ResetPasswordIn, db: Session = Depends(get_db)) -> AccountMessageOut:
    """Why: sets the new password from the reset link (400 if the link is wrong, used or expired).
    Then: sign in with the new password. Opening the link also proves the email, so it counts as confirmed,
    and the wrong-password lock on the account is lifted."""
    user = links.consume(db, body.token, "reset_password")
    user.password_hash = hash_password(body.new_password)
    if user.email_verified_at is None:
        user.email_verified_at = datetime.now(UTC)
    db.commit()
    clear_login_failures(user.email)
    return AccountMessageOut(detail="Your password is changed. You can sign in with it now.")
