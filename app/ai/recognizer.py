"""AI piece: monument recognition. Owner: Person 4.

Why: turns a photo into a place label and a confidence.
Then: POST /scans finds the place whose recognition_label matches and returns its verified_info.
Below settings.scan_confidence_threshold the app says "not sure" and the admin reviews the scan.

How it decides, in order:
1. USE_LLM=true with a key: a vision language model (settings.llm_vision_model, or llm_model) looks at the photo
   and picks one of the monuments we know (places with a recognition_label), or none. Labels it invents are
   refused. Its confidence is its own estimate, not a calibrated probability, which is why low answers still
   go to the admin review queue. If the model can't be reached, the answer is "not sure" (never a guess).
2. AI_MOCK=true (development and tests only, refused in production): every photo is "karnak_temple" with
   confidence 0.91, unless the file contains the text `egyptora-mock:<label>:<confidence>` (tests use this to try
   other labels and the "not sure" path). This is a fixed sample answer, not a recognition.
3. Otherwise: "not sure", and the scan goes to the admin's review queue. There is no rule-based recognizer:
   guessing a monument without a model would be made up.

A model trained on our own photos (place_images where used_for_training is true) can replace step 1 later:
it only has to return the same RecognizeOut.
"""

import base64
import json
import logging
import re

from fastapi import APIRouter, Depends, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.fallback import record_fallback
from app.core.config import settings
from app.core.database import get_db

router = APIRouter(prefix="/ai", tags=["AI (internal)"])
log = logging.getLogger("egyptora.recognizer")

MOCK_MARKER = re.compile(rb"egyptora-mock:([a-z0-9_]*):([0-9.]+)")


class RecognizeOut(BaseModel):
    label: str | None  # a places.recognition_label, or None when the model sees no known monument
    confidence: float  # 0..1


class Candidate(BaseModel):
    label: str
    name: str
    city: str | None = None
    looks_like: str | None = None


# What sets each recognizable monument apart, for the vision model (a name alone is not enough for a small
# model: in the evaluation it confused Philae, Karnak and the Colossi of Memnon). Keyed by recognition_label.
LOOKS_LIKE = {
    "giza_pyramids": "three huge smooth-sided stone pyramids on the desert edge, sometimes with Cairo or camels",
    "great_sphinx": "a giant limestone statue with a lion's body and a human head in a royal headdress, lying "
    "in front of the pyramids",
    "cairo_citadel": "a hilltop fortress crowned by the Ottoman Mosque of Muhammad Ali: one big dome, smaller "
    "domes and two very tall pencil-thin minarets",
    "karnak_temple": "vast ruins with a forest of giant papyrus columns (the Hypostyle Hall), huge mud-brown "
    "pylons, obelisks and an avenue of ram-headed sphinxes",
    "luxor_temple": "a temple inside Luxor city: a pylon with ONE obelisk and seated colossal statues of "
    "Ramesses II in front, colonnades of papyrus columns, often lit at night",
    "valley_of_the_kings": "a barren rocky desert valley with tomb doors cut into the hillsides, or narrow "
    "painted tomb corridors full of colourful hieroglyphs",
    "hatshepsut_temple": "three long terraces of square-pillared colonnades joined by ramps, set against a sheer cliff",
    "colossi_of_memnon": "two enormous weathered seated statues standing alone in open fields, no temple around them",
    "philae_temple": "a temple on a small island surrounded by water: a large pylon with carved reliefs, "
    "colonnades, and the open kiosk of Trajan at the water's edge",
    "abu_simbel": "four colossal seated statues of Ramesses II carved into a sandstone cliff front (or the "
    "smaller temple with six standing statues), beside Lake Nasser",
    "unfinished_obelisk": "a giant obelisk lying in a granite quarry pit, still attached to the bedrock",
}


NOT_SURE = RecognizeOut(label=None, confidence=0.0)

SYSTEM = """You identify Egyptian monuments in travelers' photos.

You get a photo and a list of monuments, each with a label and what it looks like. Pick the ONE monument
the photo shows, using only labels from the list: compare the photo with "looks_like", not only the name.
Egypt has many other temples, tombs and pyramids (Edfu, Kom Ombo, Dendera, Saqqara, Abydos, ...) that are NOT
in the list: for those, and for photos that show none of the monuments, something else, or that you can't
tell, answer label null.

confidence is how sure you are, from 0 to 1:
- 0.9 or more: the monument is clearly visible and a feature from its "looks_like" is unmistakable.
- 0.6 to 0.9: very likely, but the view is partial, far or could be a similar site.
- under 0.6: a guess.

Reply with a JSON object only: {"label": "<label from the list>" or null, "confidence": <0..1>}"""


def mime_type(image: bytes) -> str | None:
    if image.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if image.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image[:4] == b"RIFF" and image[8:12] == b"WEBP":
        return "image/webp"
    return None


def mock_recognize(image_bytes: bytes) -> RecognizeOut:
    match = MOCK_MARKER.search(image_bytes)
    if match:
        return RecognizeOut(label=match.group(1).decode() or None, confidence=float(match.group(2)))
    return RecognizeOut(label="karnak_temple", confidence=0.91)


def llm_recognize(image_bytes: bytes, candidates: list[Candidate]) -> RecognizeOut:
    from app.ai.llm import LLMError, complete_json

    mime = mime_type(image_bytes)
    if mime is None:
        raise LLMError("not a JPEG, PNG or WebP image")
    data_url = f"data:{mime};base64,{base64.b64encode(image_bytes).decode()}"
    listing = json.dumps([c.model_dump() for c in candidates], ensure_ascii=False)
    out = complete_json(
        SYSTEM,
        [
            {"type": "text", "text": f"Monuments you can choose from:\n{listing}"},
            {"type": "image_url", "image_url": {"url": data_url}},
        ],
        feature="scan",
        max_tokens=120,
        model=settings.llm_vision_model or settings.llm_model,
    )
    label, confidence = out.get("label"), out.get("confidence")
    if not isinstance(confidence, int | float) or isinstance(confidence, bool):
        raise LLMError("the confidence is missing")
    confidence = max(0.0, min(1.0, float(confidence)))
    if label in (None, "", "null"):
        return RecognizeOut(label=None, confidence=confidence)
    if label not in {c.label for c in candidates}:
        log.info("vision model answered an unknown label: %r", label)
        return NOT_SURE
    return RecognizeOut(label=label, confidence=round(confidence, 3))


def recognize(
    image_bytes: bytes, candidates: list[Candidate] | None = None, *, mock_source: bytes | None = None
) -> RecognizeOut:
    """`candidates` are the monuments the app knows (see known_monuments). Only the vision model needs them.
    image_bytes is what the model sees: the cleaned photo (no location or camera details, PRIV-005). mock_source:
    the bytes as uploaded, where AI_MOCK looks for its test marker (cleaning removes it)."""
    if settings.llm_ready and candidates:
        from app.ai.llm import LLMError

        try:
            return llm_recognize(image_bytes, candidates)
        except LLMError as exc:
            log.warning("vision model failed, answering not sure: %s", exc)
            return NOT_SURE
    if settings.ai_mock:
        return mock_recognize(mock_source if mock_source is not None else image_bytes)
    reason = "no vision model configured" if not settings.llm_ready else "no known monuments to choose from"
    record_fallback("monument recognition", "'not sure' answer", reason, candidates=len(candidates or []))
    return NOT_SURE


def known_monuments(db: Session) -> list[Candidate]:
    """Every place with a recognition_label, as the list the vision model chooses from."""
    from app.modules.catalog.models import City
    from app.modules.places.models import Place

    rows = db.execute(
        select(Place.recognition_label, Place.name, City.name)
        .join(City, City.id == Place.city_id)
        .where(Place.recognition_label.is_not(None))
        .order_by(Place.recognition_label)
    ).all()
    return [
        Candidate(label=label, name=name, city=city, looks_like=LOOKS_LIKE.get(label)) for label, name, city in rows
    ]


@router.post("/recognize", response_model=RecognizeOut, summary="Monument recognition (AI)")
def recognize_route(photo: UploadFile, db: Session = Depends(get_db)) -> RecognizeOut:
    return recognize(photo.file.read(), known_monuments(db))
