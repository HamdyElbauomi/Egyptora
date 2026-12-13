"""Response shape for the admin overview. Owner: Person 3."""

import datetime as dt

from pydantic import BaseModel, Field


class UserStats(BaseModel):
    travelers: int
    company_accounts: int
    admins: int
    new_last_7_days: int


class DayCount(BaseModel):
    date: dt.date
    trips: int


class CityShare(BaseModel):
    city_id: int
    city_name: str
    trips: int
    share: float = Field(description="Share of all trips that visit this city (0-1)")


class TripStats(BaseModel):
    total: int
    saved: int
    drafts: int
    shared: int
    created_last_7_days: int
    avg_days: float | None
    avg_total_cost: float | None
    per_day: list[DayCount] = Field(description="Trips created on each of the last 14 days, oldest first")


class CompanyStats(BaseModel):
    pending: int
    approved: int
    rejected: int
    suspended: int


class OfferStats(BaseModel):
    active: int
    paused: int
    flagged: int
    hotels_with_offers: int
    nights_booked_in_trips: int


class CatalogStats(BaseModel):
    cities: int
    places: int
    hotels: int


class ReviewStats(BaseModel):
    total: int
    average_rating: float | None


class AIStats(BaseModel):
    search_success_rate: float | None
    scan_recognition_rate: float | None  # recognized / all scans
    chat_keep_rate: float | None


class BookingStats(BaseModel):
    total: int
    pending: int = Field(description="Waiting for the company to confirm")
    confirmed: int = Field(description="Confirmed, waiting for the traveler to pay")
    paid: int
    rejected: int
    cancelled: int
    paid_revenue: int = Field(description="Sum of paid bookings, EGP")


class NeedsAttention(BaseModel):
    """The admin's to-do list, each with the screen that handles it."""

    pending_companies: int  # GET /admin/companies?status=pending
    low_price_offers: int  # GET /admin/offers (price_check = low, not flagged yet)
    scans_to_review: int  # GET /admin/ai/scans
    failed_searches: int  # GET /admin/ai/queries?status=failed (not fixed yet)
    stale_bookings: int  # GET /admin/bookings?status=pending, waiting 12+ hours (they expire at 24, BL-002)
    refunds_due: int = Field(description="Payments owed back to travelers after a failed automatic refund (BE-010)")
    ai_calls_today: int = Field(description="Model calls today, whole site (AI-001)")
    ai_daily_limit: int = Field(description="LLM_DAILY_LIMIT; 0 = no cap. The overview warns from 80%")
    failed_jobs: int = Field(0, description="Background jobs (emails...) that used up their retries (REL-004)")
    late_jobs: int = Field(0, description="Jobs due 5+ minutes ago and not started: the worker isn't running (REL-005)")


class StatsOut(BaseModel):
    users: UserStats
    trips: TripStats
    companies: CompanyStats
    offers: OfferStats
    catalog: CatalogStats
    reviews: ReviewStats
    ai: AIStats
    bookings: BookingStats
    top_destinations: list[CityShare] = Field(description="Cities by how many trips visit them, top 5")
    needs_attention: NeedsAttention
