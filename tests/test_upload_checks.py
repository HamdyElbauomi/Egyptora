"""SEC-011 / PRIV-005: uploads are checked by content, images are saved again without location or camera details,
and scan photos are used for training only when the traveler allowed it."""

import io
from urllib.parse import urlsplit

from PIL import Image

from app.core import storage
from tests.conftest import API, image_bytes
from tests.test_scans import admin, monument, photo, scan, traveler  # noqa: F401  (fixtures and helpers)


def stored(url: str) -> bytes:
    return storage._path_of(url).read_bytes()


def test_the_content_decides_not_the_header(client, traveler):  # noqa: F811
    for name, content, kind in (
        ("x.jpg", b"<script>alert(1)</script>", "image/jpeg"),  # not an image at all
        ("x.jpg", image_bytes("PNG"), "image/jpeg"),  # a PNG sent as a JPEG
        ("x.jpg", b"\xff\xd8\xff not really a jpeg", "image/jpeg"),  # the right first bytes, nothing behind them
    ):
        res = client.post(f"{API}/scans", files={"photo": (name, content, kind)}, headers=traveler)
        assert res.status_code == 400, (content[:20], res.text)


def test_stored_photos_have_no_location_or_camera_details(client, traveler):  # noqa: F811
    original = image_bytes(exif_gps=True, after=b" hidden payload")
    with Image.open(io.BytesIO(original)) as im:
        assert im.getexif().get_ifd(0x8825)  # the upload carries a GPS position
    res = client.post(f"{API}/scans", files={"photo": ("p.jpg", original, "image/jpeg")}, headers=traveler)
    assert res.status_code == 201, res.text
    url = client.get(f"{API}/scans", headers=traveler).json()["data"][0]["image_url"]
    saved = stored("/uploads/" + urlsplit(url).path.removeprefix("/api/v1/files/"))
    with Image.open(io.BytesIO(saved)) as im:
        assert not im.getexif() and im.size == (8, 6)
    assert b"CameraMaker" not in saved and b"hidden payload" not in saved


def test_huge_images_are_refused(monkeypatch):
    monkeypatch.setattr(storage, "MAX_IMAGE_PIXELS", 40)
    try:
        storage.clean_image(image_bytes(), "image/jpeg", "big.jpg")
    except Exception as exc:  # noqa: BLE001
        assert getattr(exc, "status_code", None) == 400
    else:
        raise AssertionError("not refused")


def test_training_only_with_the_travelers_consent(client, admin, traveler, monument):  # noqa: F811
    without = scan(client, traveler, monument["recognition_label"], 0.3)
    forced = client.post(
        f"{API}/admin/ai/scans/{without['scan_id']}/label",
        json={"place_id": monument["id"], "add_to_training": True},
        headers=admin,
    )
    assert forced.status_code == 409
    labeled = client.post(f"{API}/admin/ai/scans/{without['scan_id']}/label", json={"place_id": monument["id"]},
                          headers=admin).json()  # fmt: skip
    assert labeled["scan"]["labeled"] and labeled["training_image"] is None and not labeled["scan"]["training_ok"]

    allowed = scan(client, traveler, monument["recognition_label"], 0.3, allow_training=True)
    out = client.post(f"{API}/admin/ai/scans/{allowed['scan_id']}/label", json={"place_id": monument["id"]},
                      headers=admin).json()  # fmt: skip
    assert out["scan"]["training_ok"] and out["training_image"]["used_for_training"]


def test_the_mock_marker_still_works_after_cleaning(client, traveler, monument):  # noqa: F811
    assert scan(client, traveler, monument["recognition_label"], 0.95)["status"] == "recognized"
    assert photo()[1][:3] == b"\xff\xd8\xff"


def test_old_uploads_are_cleaned_by_the_script(capsys):
    from scripts import clean_uploads

    folder = storage.upload_root() / "scans" / "old"
    folder.mkdir(parents=True, exist_ok=True)
    old = folder / "before-the-fix.jpg"
    old.write_bytes(image_bytes(exif_gps=True))
    (folder / "not-an-image.jpg").write_bytes(b"\xff\xd8\xff broken")
    clean_uploads.main()
    with Image.open(old) as im:
        assert not im.getexif()
    assert "skipped (not a readable image): scans/old/not-an-image.jpg" in capsys.readouterr().out
