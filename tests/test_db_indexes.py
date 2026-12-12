"""DB-002: every foreign key has an index, so joins, filters and ON DELETE actions on it don't scan whole tables."""

import pytest
from sqlalchemy import text

from app.core.database import engine

FK_WITHOUT_INDEX = """
SELECT c.conrelid::regclass::text, a.attname
FROM pg_constraint c
JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
WHERE c.contype = 'f' AND array_length(c.conkey, 1) = 1
  AND NOT EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid = c.conrelid AND i.indkey[0] = c.conkey[1])
ORDER BY 1, 2
"""


def test_every_foreign_key_has_an_index():
    with engine.connect() as conn:
        missing = conn.execute(text(FK_WITHOUT_INDEX)).all()
    assert missing == [], f"add index=True on: {[f'{t}.{c}' for t, c in missing]}"


@pytest.mark.parametrize(
    ("query", "index"),
    [
        ("SELECT count(*) FROM trip_days WHERE offer_id = 1", "ix_trip_days_offer_id"),  # company dashboard
        ("SELECT id FROM bookings WHERE offer_id = 1", "ix_bookings_offer_id"),
        ("SELECT id FROM bookings WHERE hotel_id = 1", "ix_bookings_hotel_id"),
        ("SELECT id FROM trip_items WHERE place_id = 1", "ix_trip_items_place_id"),  # deleting a place
        ("SELECT id FROM scans WHERE place_id = 1", "ix_scans_place_id"),
        ("SELECT id FROM reviews WHERE trip_id = 1", "ix_reviews_trip_id"),
    ],
)
def test_hot_queries_can_use_their_index(query, index):
    """The test tables are tiny, so the planner would scan them anyway; with scans turned off it must find the
    index, which proves the index exists and fits the query."""
    with engine.connect() as conn:
        conn.execute(text("SET LOCAL enable_seqscan = off"))
        plan = "\n".join(row[0] for row in conn.execute(text(f"EXPLAIN {query}")))
    assert index in plan, plan
