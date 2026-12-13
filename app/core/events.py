"""Business events as log lines (OBS-002). Owner: Person 1 (shared).

event("payment.failed", payment_id=12) writes one INFO line on the "egyptora.events" logger with an `event`
field. In production the lines are JSON, so CloudWatch metric filters count them, e.g.

    { $.event = "payment.failed" }

and alarms watch the counts (docs/operations/MONITORING.md lists them). Fields are ids and labels only, never
names, emails or text: these lines are kept with the rest of the logs (OBS-004).
"""

import logging

log = logging.getLogger("egyptora.events")


def event(name: str, **fields: object) -> None:
    log.info(name, extra={"event": name, **fields})
