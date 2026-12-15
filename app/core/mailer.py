"""Email: booking updates, email confirmation and password reset links. Owner: Person 1 (shared).

With SMTP_HOST set, send_email() only queues an "email.send" job (BE-005): the request doesn't wait for the mail
server, and the job worker (python -m scripts.worker) sends it, retrying with growing pauses when the server fails
(REL-004). An email that still fails is kept as a failed job the admin sees on the overview and can retry. Once
sent, its text is wiped from the queue.

Without SMTP_HOST (development), emails are written to the log (and kept in `outbox` for tests), so the
confirmation and reset links can be copied from there. Production requires SMTP_HOST and keeps no outbox.
send_email() never raises.

OBS-004: outside development an email is logged only as its template (e.g. "booking.paid") and the recipient's
domain: never the address, subject or text (reset links, guest names, stays, prices) and never the mail server's
error text, which can quote the address.
"""

import logging
import smtplib
from collections import deque
from dataclasses import dataclass
from email.message import EmailMessage

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.jobs import PRIVATE_PAYLOADS, enqueue, handler

log = logging.getLogger("egyptora.mail")


@dataclass
class Mail:
    to: str
    subject: str
    body: str


EMAIL_JOB = "email.send"
PRIVATE_PAYLOADS.add(EMAIL_JOB)  # the text (reset links, guest names) is wiped once it is sent

outbox: deque[Mail] = deque(maxlen=100)  # the latest emails, newest last (handy in tests and dev)


def send_email(to: str | None, subject: str, body: str, *, template: str = "email") -> None:
    """Queues an email (BE-005): the request only adds a job; the worker sends it and retries if the mail server
    fails (REL-004). Without SMTP_HOST (development) it is logged instead. Never raises."""
    if not to:
        return
    production = settings.deployed  # staging too: never print emails on a server
    if not production:
        outbox.append(Mail(to, subject, body))
    if not settings.smtp_host:
        if production:  # can't happen after the startup check
            log.warning("email not sent, no SMTP_HOST", extra=_about(to, template))
            return
        # development only: shown as a warning so the confirmation and reset links are visible in the console
        log.warning("email (not sent, no SMTP_HOST) to=%s subject=%s\n%s", to, subject, body)
        return
    try:
        with SessionLocal() as db:
            enqueue(db, EMAIL_JOB, {"to": to, "subject": subject, "body": body, "template": template})
            db.commit()
    except Exception as exc:  # the database is down: the request that sent it still succeeds
        log.error("could not queue email", extra=_about(to, template) | {"error": exc.__class__.__name__})


@handler(EMAIL_JOB)
def deliver(payload: dict) -> None:
    """Sends one queued email. Raises on a mail server problem, so the worker retries it."""
    to, template = payload["to"], payload.get("template", "email")
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings.mail_from, to, payload["subject"]
    message.set_content(payload["body"])
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password or "")
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        log.warning("could not send email", extra=_about(to, template) | {"error": exc.__class__.__name__})
        raise
    log.info("email sent", extra=_about(to, template))


def _about(to: str, template: str) -> dict:
    return {"template": template, "to_domain": to.rsplit("@", 1)[-1].lower()}
