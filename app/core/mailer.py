"""Email: booking updates, email confirmation and password reset links. Owner: Person 1 (shared).

Without SMTP_HOST in .env, emails are written to the log (and kept in `outbox` for tests), so nothing breaks
in dev: the confirmation and reset links can be copied from there. Production requires SMTP_HOST, never logs
an email's text (it holds reset links and personal data) and keeps no outbox. Sending never raises: a mail
server problem is logged and the request that triggered it still succeeds.
"""

import logging
import smtplib
from collections import deque
from dataclasses import dataclass
from email.message import EmailMessage

from app.core.config import settings

log = logging.getLogger("egyptora.mail")


@dataclass
class Mail:
    to: str
    subject: str
    body: str


outbox: deque[Mail] = deque(maxlen=100)  # the latest emails, newest last (handy in tests and dev)


def send_email(to: str | None, subject: str, body: str) -> None:
    if not to:
        return
    production = settings.environment == "prod"
    if not production:
        outbox.append(Mail(to, subject, body))
    if not settings.smtp_host:
        if production:  # can't happen after the startup check; never log a reset link
            log.warning("email not sent, no SMTP_HOST: %s", subject)
            return
        # development only: shown as a warning so the confirmation and reset links are visible in the console
        log.warning("email (not sent, no SMTP_HOST) to=%s subject=%s\n%s", to, subject, body)
        return
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings.mail_from, to, subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password or "")
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        log.warning("could not send email (%s) to a %s address: %s", subject, to.rsplit("@", 1)[-1], exc)
