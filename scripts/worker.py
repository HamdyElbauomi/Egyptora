"""The background job worker (REL-005). Run it next to the API, as its own process (one is enough, more are safe):

    python -m scripts.worker

It runs queued jobs one at a time, queues the periodic ones (app/jobs.py) when they are due and puts back jobs a
dead worker left running. On SIGTERM or Ctrl+C it finishes the job in hand and exits, so a deploy loses nothing.
"""

import logging
import signal
import threading
import time

from app.core import jobs
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logs import setup_logging
from app.core.monitoring import setup_sentry
from app.jobs import PERIODIC

log = logging.getLogger("egyptora.worker")
HOUSEKEEPING_SECONDS = 30


def housekeeping() -> None:
    with SessionLocal() as db:
        jobs.requeue_stale(db)
        jobs.queue_periodic(db, PERIODIC)


def main(stop: threading.Event | None = None) -> None:
    setup_logging()
    setup_sentry()
    stop = stop or threading.Event()
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.set())
    log.info("worker started", extra={"kinds": sorted(jobs.HANDLERS)})
    last_housekeeping = 0.0
    while not stop.is_set():
        try:
            if time.monotonic() - last_housekeeping >= HOUSEKEEPING_SECONDS:
                housekeeping()
                last_housekeeping = time.monotonic()
            if not jobs.run_one():
                stop.wait(settings.worker_poll_seconds)
        except Exception:  # the database went away for a moment: log it, wait, carry on
            log.exception("worker loop error")
            stop.wait(5)
    log.info("worker stopped")


if __name__ == "__main__":
    main()
