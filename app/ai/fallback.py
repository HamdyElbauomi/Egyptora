"""Records when an AI feature answers without a model. Owner: Person 1 (shared).

Why (AI-008): the rule-based versions are real features that run in production whenever no model answers;
operators need to see how often that happens. Only the feature, the reason and counts are logged, never what
the user wrote, their photo or their name. The first use per feature and process is a WARNING (visible even
before logging is configured, OBS-001); every later use is INFO.
"""

import logging

log = logging.getLogger("egyptora.ai.fallback")
_announced: set[str] = set()


def record_fallback(feature: str, answer: str, reason: str, **counts: int) -> None:
    """feature: "trip planner"; answer: what answered instead, e.g. "rule-based planner"; reason: why no model
    answered, e.g. "no model planner yet". counts: sizes only, e.g. days=3, places=12."""
    details = " ".join(f"{key}={value}" for key, value in sorted(counts.items()))
    level = logging.INFO if feature in _announced else logging.WARNING
    _announced.add(feature)
    log.log(level, "%s answered by the %s (%s) %s", feature, answer, reason, details)
