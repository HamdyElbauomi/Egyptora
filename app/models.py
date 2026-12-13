"""Imports every model so SQLAlchemy and Alembic see the full schema.

If you add a new models file, import it here.
"""

from app.ai.rag.models import KnowledgeChunk
from app.ai.usage import AIUsage
from app.core.audit import AuditEvent
from app.core.database import Base
from app.core.jobs import Job, JobSchedule
from app.core.legal import Consent
from app.core.rate_limit import RateLimitHit
from app.modules.accounts.models import AccountToken, User, UserSession
from app.modules.ai_quality.models import NLQuery, TrainingExample
from app.modules.bookings.models import Booking
from app.modules.catalog.models import City, Interest
from app.modules.chat.models import ChatMessage, TripChange
from app.modules.companies.models import Company, Review
from app.modules.hotels.models import Hotel
from app.modules.landing.models import TripTemplate, TripTemplateCity, TripTemplateInterest
from app.modules.offers.models import Offer, PriceAlert, hotel_best_price
from app.modules.payments.models import Payment
from app.modules.places.models import Place, PlaceImage, PlaceInterest, Scan
from app.modules.trips.models import Trip, TripCity, TripDay, TripInterest, TripItem

__all__ = [
    "AIUsage",
    "AuditEvent",
    "Base",
    "Booking",
    "ChatMessage",
    "City",
    "Consent",
    "Company",
    "Hotel",
    "Interest",
    "Job",
    "JobSchedule",
    "KnowledgeChunk",
    "NLQuery",
    "Offer",
    "Payment",
    "Place",
    "PlaceImage",
    "PlaceInterest",
    "PriceAlert",
    "RateLimitHit",
    "Review",
    "Scan",
    "TrainingExample",
    "Trip",
    "TripChange",
    "TripCity",
    "TripDay",
    "TripInterest",
    "TripItem",
    "TripTemplate",
    "TripTemplateCity",
    "TripTemplateInterest",
    "AccountToken",
    "User",
    "UserSession",
    "hotel_best_price",
]
