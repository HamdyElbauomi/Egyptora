"""Expires overdue bookings and emails both sides (BL-002). Safe to run as often as you like.

    python -m scripts.expire_bookings

The job worker (python -m scripts.worker) already runs this every 15 minutes; this script is for running it once
by hand. The API also expires overdue bookings whenever bookings are shown or changed.
"""

from app.core.database import SessionLocal
from app.modules.bookings.expiry import expire_overdue, send_expiry_emails


def main() -> None:
    with SessionLocal() as db:
        ids = expire_overdue(db)
    if ids:
        send_expiry_emails(ids)
    print(f"expired {len(ids)} booking(s)")


if __name__ == "__main__":
    main()
