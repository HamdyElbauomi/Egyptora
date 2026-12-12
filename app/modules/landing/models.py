"""Tables: trip_templates and their cities and interests (the landing page's ready-made trips)."""

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, CreatedAtMixin, IdMixin
from app.modules.trips.models import BUDGET_LEVELS


class TripTemplate(IdMixin, CreatedAtMixin, Base):
    """A starting point the admin curates ("Classic Egypt, 9 days"). "Use this plan" fills the planner with it."""

    __tablename__ = "trip_templates"

    title: Mapped[str] = mapped_column(String(120))
    summary: Mapped[str] = mapped_column(Text)
    days: Mapped[int] = mapped_column(Integer)
    budget_level: Mapped[str] = mapped_column(
        Enum(*BUDGET_LEVELS, name="budget_level", create_type=False), default="mid", server_default="mid"
    )
    image_url: Mapped[str | None] = mapped_column(Text)
    # lower comes first on the landing page
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class TripTemplateCity(Base):
    __tablename__ = "trip_template_cities"

    template_id: Mapped[int] = mapped_column(ForeignKey("trip_templates.id", ondelete="CASCADE"), primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id", ondelete="CASCADE"), primary_key=True, index=True)
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class TripTemplateInterest(Base):
    __tablename__ = "trip_template_interests"

    template_id: Mapped[int] = mapped_column(ForeignKey("trip_templates.id", ondelete="CASCADE"), primary_key=True)
    interest_id: Mapped[int] = mapped_column(
        ForeignKey("interests.id", ondelete="CASCADE"), primary_key=True, index=True
    )
