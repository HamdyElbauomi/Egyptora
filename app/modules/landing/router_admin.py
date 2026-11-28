"""Feature A7 · Ready-made trips on the landing page (admin)."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.modules.accounts.models import User
from app.modules.landing.models import TripTemplate
from app.modules.landing.schemas import TemplateIn, TemplateOut, TemplateUpdateIn
from app.modules.landing.service import get_template_or_404, list_templates, set_links, to_template_out

router = APIRouter(prefix="/admin/trip-templates", tags=["A7 · Admin ready-made trips"])
admin = require_role("admin")


@router.get("", response_model=list[TemplateOut])
def all_templates(user: User = Depends(admin), db: Session = Depends(get_db)) -> list[TemplateOut]:
    """Why: the admin sees every ready-made trip, hidden ones too, in landing page order."""
    return list_templates(db, active_only=False)


@router.post("", response_model=TemplateOut, status_code=201)
def add_template(body: TemplateIn, user: User = Depends(admin), db: Session = Depends(get_db)) -> TemplateOut:
    """Why: add a trip to the landing page's "Start from a trip" row. 400 for unknown city or interest ids.
    Then: it shows on GET /landing while is_active is true."""
    data = body.model_dump(exclude={"city_ids", "interest_ids"})
    template = TripTemplate(**data)
    db.add(template)
    db.flush()
    set_links(db, template, body.city_ids, body.interest_ids)
    db.commit()
    db.refresh(template)
    return to_template_out(db, template)


@router.patch("/{template_id}", response_model=TemplateOut)
def update_template(
    template_id: int, body: TemplateUpdateIn, user: User = Depends(admin), db: Session = Depends(get_db)
) -> TemplateOut:
    """Why: edit, reorder (position) or hide (is_active=false) a ready-made trip. Only the fields you send change."""
    template = get_template_or_404(db, template_id)
    changes = body.model_dump(exclude_unset=True)
    city_ids, interest_ids = changes.pop("city_ids", None), changes.pop("interest_ids", None)
    for field, value in changes.items():
        if value is None and field != "image_url":
            continue  # a required field sent as null is ignored, not cleared
        setattr(template, field, value)
    set_links(db, template, city_ids, interest_ids)
    db.commit()
    db.refresh(template)
    return to_template_out(db, template)


@router.delete("/{template_id}", status_code=204)
def delete_template(template_id: int, user: User = Depends(admin), db: Session = Depends(get_db)) -> Response:
    """Why: remove a ready-made trip for good. To take it off the page for a while, set is_active=false instead."""
    db.delete(get_template_or_404(db, template_id))
    db.commit()
    return Response(status_code=204)
