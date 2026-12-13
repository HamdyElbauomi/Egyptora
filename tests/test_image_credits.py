"""PRIV-006: every image shipped with the frontend is listed, with its source and licence, in CREDITS.md."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend" / "src" / "assets" / "photos"


def test_every_bundled_photo_has_a_credits_entry():
    credits = (ROOT / "CREDITS.md").read_text()
    missing = [
        p.name
        for p in ROOT.iterdir()
        if p.suffix in (".webp", ".jpg", ".jpeg", ".png") and f"`{p.name}`" not in credits
    ]
    assert missing == [], f"add these to frontend/src/assets/photos/CREDITS.md: {missing}"
