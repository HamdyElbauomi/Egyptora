"""indexes on foreign keys

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-13 01:00:00

- DB-002: every foreign key without an index gets one (19). Joins and filters on them (company
  dashboards on trip_days.offer_id, bookings by hotel or offer, scans by place) and ON DELETE actions (deleting an
  offer, a place, a city) no longer scan whole tables. tests/test_db_indexes.py keeps it that way.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(op.f("ix_companies_approved_by"), "companies", ["approved_by"])
    op.create_index(op.f("ix_nl_queries_reviewed_by"), "nl_queries", ["reviewed_by"])
    op.create_index(op.f("ix_place_interests_interest_id"), "place_interests", ["interest_id"])
    op.create_index(op.f("ix_reviews_trip_id"), "reviews", ["trip_id"])
    op.create_index(op.f("ix_scans_place_id"), "scans", ["place_id"])
    op.create_index(op.f("ix_training_examples_added_by"), "training_examples", ["added_by"])
    op.create_index(op.f("ix_training_examples_source_query_id"), "training_examples", ["source_query_id"])
    op.create_index(op.f("ix_trip_cities_city_id"), "trip_cities", ["city_id"])
    op.create_index(op.f("ix_trip_interests_interest_id"), "trip_interests", ["interest_id"])
    op.create_index(op.f("ix_price_alerts_offer_id"), "price_alerts", ["offer_id"])
    op.create_index(op.f("ix_trip_changes_message_id"), "trip_changes", ["message_id"])
    op.create_index(op.f("ix_trip_days_city_id"), "trip_days", ["city_id"])
    op.create_index(op.f("ix_trip_days_offer_id"), "trip_days", ["offer_id"])
    op.create_index(op.f("ix_trip_items_place_id"), "trip_items", ["place_id"])
    op.create_index(op.f("ix_trip_template_cities_city_id"), "trip_template_cities", ["city_id"])
    op.create_index(op.f("ix_trip_template_interests_interest_id"), "trip_template_interests", ["interest_id"])
    op.create_index(op.f("ix_bookings_cancelled_by_user_id"), "bookings", ["cancelled_by_user_id"])
    op.create_index(op.f("ix_bookings_hotel_id"), "bookings", ["hotel_id"])
    op.create_index(op.f("ix_bookings_offer_id"), "bookings", ["offer_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_bookings_offer_id"), table_name="bookings")
    op.drop_index(op.f("ix_bookings_hotel_id"), table_name="bookings")
    op.drop_index(op.f("ix_bookings_cancelled_by_user_id"), table_name="bookings")
    op.drop_index(op.f("ix_trip_template_interests_interest_id"), table_name="trip_template_interests")
    op.drop_index(op.f("ix_trip_template_cities_city_id"), table_name="trip_template_cities")
    op.drop_index(op.f("ix_trip_items_place_id"), table_name="trip_items")
    op.drop_index(op.f("ix_trip_days_offer_id"), table_name="trip_days")
    op.drop_index(op.f("ix_trip_days_city_id"), table_name="trip_days")
    op.drop_index(op.f("ix_trip_changes_message_id"), table_name="trip_changes")
    op.drop_index(op.f("ix_price_alerts_offer_id"), table_name="price_alerts")
    op.drop_index(op.f("ix_trip_interests_interest_id"), table_name="trip_interests")
    op.drop_index(op.f("ix_trip_cities_city_id"), table_name="trip_cities")
    op.drop_index(op.f("ix_training_examples_source_query_id"), table_name="training_examples")
    op.drop_index(op.f("ix_training_examples_added_by"), table_name="training_examples")
    op.drop_index(op.f("ix_scans_place_id"), table_name="scans")
    op.drop_index(op.f("ix_reviews_trip_id"), table_name="reviews")
    op.drop_index(op.f("ix_place_interests_interest_id"), table_name="place_interests")
    op.drop_index(op.f("ix_nl_queries_reviewed_by"), table_name="nl_queries")
    op.drop_index(op.f("ix_companies_approved_by"), table_name="companies")
