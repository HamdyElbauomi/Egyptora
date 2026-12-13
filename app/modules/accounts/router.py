"""Feature T1 · Sign up and account. Owner: Person 1.

Already working, because every other person needs login and the role check from day one.
"""

import json
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import legal
from app.core.database import get_db
from app.core.deps import Auth, get_auth, get_current_user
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
    hash_password,
    verify_password,
)
from app.modules.accounts import links, privacy, sessions
from app.modules.accounts.models import User
from app.modules.accounts.schemas import (
    AccountMessageOut,
    ConsentIn,
    DeleteAccountIn,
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
    legal.record(db, user.id, "terms")  # PRIV-001: which version they accepted, and when
    token = links.issue(db, user, "verify_email")
    tokens = sessions.start(db, user)
    db.commit()
    links.send_verification(user, token)
    return tokens


@router.post("/auth/login", response_model=TokensOut, dependencies=[Depends(by_ip("login"))])
def login(body: LoginIn, db: Session = Depends(get_db)) -> TokensOut:
    """Why: returns the token every protected endpoint checks.
    Then: all other people use this token in their routes."""
    check_login_lock(body.email)
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    # an unknown email still costs a full password check, so the timing doesn't reveal which emails exist (SEC-012)
    if not verify_password(body.password, user.password_hash if user else None) or user is None:
        record_login_failure(body.email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    tokens = sessions.start(db, user)
    db.commit()
    return tokens


@router.post("/auth/refresh", response_model=TokensOut, dependencies=[Depends(by_ip("refresh"))])
def refresh(body: RefreshIn, db: Session = Depends(get_db)) -> TokensOut:
    """Why: access tokens expire quickly for safety.
    Then: the front end stays signed in without asking for the password again.
    The refresh token works once: use the new one returned here. A used one coming back ends the session."""
    return sessions.refresh(db, body.refresh_token)


@router.post("/auth/logout", status_code=204)
def logout(auth: Auth = Depends(get_auth), db: Session = Depends(get_db)) -> None:
    """Why: ends the session on shared devices. Its access and refresh tokens stop working at once."""
    sessions.revoke(db, auth.session.id, "logout")
    db.commit()


@router.post("/auth/logout-all", status_code=204)
def logout_everywhere(auth: Auth = Depends(get_auth), db: Session = Depends(get_db)) -> None:
    """Why: a lost phone or a shared computer. Ends every session of the account, this one included."""
    sessions.revoke_all(db, auth.user.id, "logout_all")
    db.commit()


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserOut:
    """Why: the app needs to know who is logged in and their role.
    needs_terms (PRIV-001): the terms or privacy policy changed since this account accepted them; the app asks
    again (POST /me/consents).
    Then: the front end shows the traveler, company or admin interface based on role."""
    return UserOut.model_validate(user).model_copy(update={"needs_terms": legal.needs_terms(db, user.id)})


@router.post("/me/consents", response_model=UserOut, status_code=201)
def accept_terms(body: ConsentIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserOut:
    """Why: the terms of service or privacy policy changed (PRIV-001). Records that this account accepts the current
    version, with the time."""
    if legal.needs_terms(db, user.id):
        legal.record(db, user.id, body.kind)
        db.commit()
    return UserOut.model_validate(user)


@router.patch("/me", response_model=UserOut)
def update_me(body: UpdateMeIn, auth: Auth = Depends(get_auth), db: Session = Depends(get_db)) -> User:
    """Why: users change name, language, password or the AI switch (PRIV-003: ai_enabled=false sends nothing of
    theirs to the model provider; every feature answers with its rules). A new password signs out every other device."""
    user = auth.user
    if body.name is not None:
        user.name = body.name
    if body.language is not None:
        user.language = body.language
    if body.ai_enabled is not None:
        user.ai_enabled = body.ai_enabled
    if body.new_password is not None:
        check(LIMITS["password-change"], f"user:{user.id}")
        if not body.current_password or not verify_password(body.current_password, user.password_hash):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong")
        user.password_hash = hash_password(body.new_password)
        sessions.revoke_all(db, user.id, "password_change", keep=auth.session.id)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ---------- your data: download it, delete the account (PRIV-002) ----------


@router.get("/me/export", responses={200: {"content": {"application/json": {}}}}, response_class=Response)
def export_my_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    """Why: travelers may see and keep everything Egyptora stores about them. One JSON file: profile, trips with
    days and chats, scans (signed photo links), bookings, payments, reviews, searches, signed-in devices."""
    check(LIMITS["data-export"], f"user:{user.id}")
    body = json.dumps(privacy.export_data(db, user), default=str, ensure_ascii=False, indent=2)
    return Response(
        body,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="egyptora-my-data.json"', "Cache-Control": "no-store"},
    )


@router.delete("/me", status_code=204)
def delete_my_account(
    body: DeleteAccountIn, background: BackgroundTasks, user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:  # fmt: skip
    """Why: a traveler may leave and take their data with them (owner decision 2026-12-13: immediate).
    Needs the password. 409 while a paid stay is still ahead; 403 for company and admin accounts (Egyptora closes
    those on request). Bookings waiting on the company or on payment are cancelled and the company is told; paid
    bookings and payments stay for accounting without the guest's details; everything else is deleted."""
    check(LIMITS["password-change"], f"user:{user.id}")
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Password is wrong")
    cancelled, files = privacy.delete_account(db, user)
    db.commit()
    background.add_task(privacy.delete_files, files)
    background.add_task(_tell_companies, cancelled)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _tell_companies(booking_ids: list[int]) -> None:
    from app.core.database import SessionLocal
    from app.modules.bookings.models import Booking
    from app.modules.bookings.service import notify

    with SessionLocal() as db:
        for booking in db.scalars(select(Booking).where(Booking.id.in_(booking_ids))):
            notify(db, booking, "cancelled")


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
def forgot_password(
    body: ForgotPasswordIn, background: BackgroundTasks, db: Session = Depends(get_db)
) -> AccountMessageOut:
    """Why: a traveler or company who forgot the password gets a reset link by email (valid 30 minutes, once).
    The answer is the same whether or not the email has an account, so it can't be used to find accounts;
    at most 3 emails per address per hour. The email goes out after the answer, so talking to the mail server
    doesn't make answers for real accounts slower (SEC-012)."""
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is not None and reset_email_allowed(user.email):
        token = links.issue(db, user, "reset_password")
        db.commit()
        background.add_task(links.send_password_reset, user, token)
    return AccountMessageOut(detail=FORGOT_ANSWER)


@router.post("/auth/password/reset", response_model=AccountMessageOut, dependencies=[Depends(by_ip("email-link"))])
def reset_password(body: ResetPasswordIn, db: Session = Depends(get_db)) -> AccountMessageOut:
    """Why: sets the new password from the reset link (400 if the link is wrong, used or expired).
    Then: sign in with the new password. Every existing session is signed out. Opening the link also proves the
    email, so it counts as confirmed, and the wrong-password lock on the account is lifted."""
    user = links.consume(db, body.token, "reset_password")
    user.password_hash = hash_password(body.new_password)
    if user.email_verified_at is None:
        user.email_verified_at = datetime.now(UTC)
    sessions.revoke_all(db, user.id, "password_reset")  # whoever had the old password is signed out
    db.commit()
    clear_login_failures(user.email)
    return AccountMessageOut(detail="Your password is changed. You can sign in with it now.")
