"""AWS-003: uploads stored in S3. The same features work when files live in a bucket instead of on disk.
A small in-memory stand-in for the S3 client keeps the tests offline."""

import io
from urllib.parse import urlsplit

import pytest

from app.core import storage
from app.core.config import Settings, UnsafeSettingsError, check_settings
from tests.conftest import API, image_bytes
from tests.test_private_files import stored_path
from tests.test_scans import admin, monument, scan, traveler  # noqa: F401  (fixtures)


class NoSuchKey(Exception):
    pass


class FakeS3:
    """Just the calls S3Store makes, with the same shapes as boto3's answers."""

    class exceptions:  # noqa: N801 - mirrors boto3's client.exceptions
        NoSuchKey = NoSuchKey

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    def put_object(self, Bucket, Key, Body, ContentType):  # noqa: N803
        assert Bucket == "egyptora-uploads"
        self.objects[Key] = (Body, ContentType)

    def get_object(self, Bucket, Key):  # noqa: N803
        if Key not in self.objects:
            raise NoSuchKey(Key)
        return {"Body": io.BytesIO(self.objects[Key][0])}

    def delete_object(self, Bucket, Key):  # noqa: N803
        self.objects.pop(Key, None)

    def delete_objects(self, Bucket, Delete):  # noqa: N803
        for item in Delete["Objects"]:
            self.objects.pop(item["Key"], None)

    def get_paginator(self, name):
        assert name == "list_objects_v2"
        fake = self

        class Paginator:
            def paginate(self, Bucket, Prefix):  # noqa: N803
                keys = sorted(k for k in fake.objects if k.startswith(Prefix))
                yield {"Contents": [{"Key": k} for k in keys]} if keys else {}

        return Paginator()


@pytest.fixture
def s3():
    fake = FakeS3()
    storage.use_store(storage.S3Store("egyptora-uploads", client=fake))
    yield fake
    storage.use_store(None)


def test_scan_photos_go_to_the_bucket_and_open_with_a_signed_link(client, traveler, monument, s3):  # noqa: F811
    result = scan(client, traveler, monument["recognition_label"], 0.95)
    assert result["status"] == "recognized"
    keys = [k for k in s3.objects if k.startswith("uploads/scans/")]
    assert len(keys) == 1 and s3.objects[keys[0]][1] == "image/jpeg"  # cleaned photo, with its type
    link = result["image_url"]
    res = client.get(link)
    assert res.status_code == 200 and res.content == s3.objects[keys[0]][0]
    assert client.get(urlsplit(link).path).status_code == 422  # still needs the signature
    assert client.get("/uploads/" + stored_path(link).removeprefix("/uploads/")).status_code == 404  # never public


def test_place_photos_are_public_and_leave_with_the_place(client, admin, monument, s3):  # noqa: F811
    files = [("files", ("a.jpg", image_bytes(), "image/jpeg")), ("files", ("b.png", image_bytes("PNG"), "image/png"))]
    images = client.post(f"{API}/admin/places/{monument['id']}/images", files=files, headers=admin).json()
    url = images[0]["image_url"]
    assert url.startswith(f"/uploads/places/{monument['id']}/")
    res = client.get(url)
    assert res.status_code == 200 and res.headers["content-type"] == "image/jpeg"
    assert "public" in res.headers["cache-control"]
    assert client.delete(f"{API}/admin/places/{monument['id']}", headers=admin).status_code == 204
    assert not [k for k in s3.objects if k.startswith(f"uploads/places/{monument['id']}/")]
    assert client.get(url).status_code == 404


def test_cleaning_script_and_copies_work_in_the_bucket(s3, capsys):
    from scripts import clean_uploads

    s3.objects["uploads/scans/old/gps.jpg"] = (image_bytes(exif_gps=True), "image/jpeg")
    s3.objects["uploads/scans/old/broken.jpg"] = (b"\xff\xd8\xff broken", "image/jpeg")
    clean_uploads.main()
    from PIL import Image

    with Image.open(io.BytesIO(s3.objects["uploads/scans/old/gps.jpg"][0])) as im:
        assert not im.getexif()
    assert "skipped (not a readable image): scans/old/broken.jpg" in capsys.readouterr().out

    copy = storage.copy_file("/uploads/scans/old/gps.jpg", "places/99")
    assert storage.read_file(copy) == s3.objects["uploads/scans/old/gps.jpg"][0]
    storage.delete_file(copy)
    assert not storage.exists(copy)


def test_paths_that_leave_the_uploads_folder_are_refused(s3):
    for url in ("/uploads/../secret.txt", "/uploads/places/../companies/1/x.pdf", "/elsewhere/x.jpg", "/uploads/"):
        assert not storage.exists(url)
        storage.delete_file(url)  # ignored, no error
    assert s3.objects == {}


def test_s3_needs_a_bucket_name():
    with pytest.raises(UnsafeSettingsError, match="S3_BUCKET"):
        check_settings(Settings(_env_file=None, storage_backend="s3", s3_bucket=""))
    check_settings(Settings(_env_file=None, storage_backend="s3", s3_bucket="egyptora-uploads"))
