"""Saving uploaded files to disk, and who may open them.

The database keeps a stored URL such as "/uploads/places/12/3f9c...e1.jpg"; where the bytes live is the store's
business (AWS-003): STORAGE_BACKEND=local keeps them under settings.upload_dir (default ./uploads, ignored by Git),
STORAGE_BACKEND=s3 in a private S3 bucket (S3_BUCKET), so every API task on AWS sees the same files and a redeploy
loses nothing. The URLs, the checks below and the routers are the same for both.

Uploads are checked by their content, not the type the browser claims (SEC-011), and images are decoded and saved
again, which drops location (GPS), camera details and anything hidden in the file (PRIV-005).

Public and private files (SEC-006):
- Only the top-level folders in PUBLIC_FOLDERS (place photos) are served to anyone at /uploads/<folder>/...
  Every other folder is private by default: company licences (companies/) and travelers' scan photos (scans/).
- A private file is opened through a signed link, /api/v1/files/<path>?expires=...&signature=..., that the API
  puts in responses only for people allowed to see the file (the owner, an admin). The link works without a
  login header, so <img> and <a> can use it, and expires after 15 to 30 minutes. Response schemas use the FileUrl
  type, which signs private URLs when they are sent. Both kinds are served by the API from the store, so the bucket
  itself stays private.
"""

import hashlib
import hmac
import io
import mimetypes
import shutil
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import HTTPException, UploadFile, status
from pydantic import PlainSerializer

from app.core.config import settings

IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
DOCUMENT_TYPES = {**IMAGE_TYPES, "application/pdf": ".pdf"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024  # 10 MB
URL_PREFIX = "/uploads"
PUBLIC_FOLDERS = ("places",)  # served to anyone; everything else needs a signed link
SIGNED_PREFIX = "/api/v1/files"
LINK_STEP_SECONDS = 15 * 60  # links expire at the end of the next 15-minute step: 15 to 30 minutes from now


def upload_root() -> Path:
    root = Path(settings.upload_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


class LocalStore:
    """Files on this server's disk, under settings.upload_dir. Keys look like "places/12/3f9c.jpg"."""

    def _path(self, key: str) -> Path | None:
        root = upload_root().resolve()
        path = (root / key).resolve()
        return path if root in path.parents else None  # no "../" escapes

    def put(self, key: str, data: bytes) -> None:
        path = self._path(key)
        assert path is not None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def get(self, key: str) -> bytes | None:
        path = self._path(key)
        return path.read_bytes() if path is not None and path.is_file() else None

    def delete(self, key: str) -> None:
        path = self._path(key)
        if path is not None and path.is_file():
            path.unlink()

    def delete_folder(self, folder: str) -> None:
        path = self._path(folder)
        if path is not None:
            shutil.rmtree(path, ignore_errors=True)

    def keys(self) -> Iterator[str]:
        root = upload_root()
        for path in sorted(root.rglob("*")):
            if path.is_file():
                yield path.relative_to(root).as_posix()


class S3Store:
    """Files in a private S3 bucket (settings.s3_bucket), under the "uploads/" prefix. The API task's IAM role gives
    access, so there are no keys in the settings."""

    PREFIX = "uploads/"

    def __init__(self, bucket: str, client=None) -> None:  # noqa: ANN001 - a boto3 S3 client, or a fake in tests
        if client is None:
            import boto3

            client = boto3.client("s3")
        self.bucket, self.client = bucket, client

    def put(self, key: str, data: bytes) -> None:
        content_type = mimetypes.guess_type(key)[0] or "application/octet-stream"
        self.client.put_object(Bucket=self.bucket, Key=self.PREFIX + key, Body=data, ContentType=content_type)

    def get(self, key: str) -> bytes | None:
        try:
            return self.client.get_object(Bucket=self.bucket, Key=self.PREFIX + key)["Body"].read()
        except self.client.exceptions.NoSuchKey:
            return None

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=self.PREFIX + key)

    def keys(self, folder: str = "") -> Iterator[str]:
        pages = self.client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=self.PREFIX + folder)
        for page in pages:
            for item in page.get("Contents", []):
                yield item["Key"].removeprefix(self.PREFIX)

    def delete_folder(self, folder: str) -> None:
        batch: list[dict[str, str]] = []
        for key in self.keys(folder.rstrip("/") + "/"):
            batch.append({"Key": self.PREFIX + key})
            if len(batch) == 1000:
                self.client.delete_objects(Bucket=self.bucket, Delete={"Objects": batch})
                batch = []
        if batch:
            self.client.delete_objects(Bucket=self.bucket, Delete={"Objects": batch})


_store: LocalStore | S3Store | None = None


def store() -> LocalStore | S3Store:
    """The store chosen by STORAGE_BACKEND, created once."""
    global _store
    if _store is None:
        _store = S3Store(settings.s3_bucket) if settings.storage_backend == "s3" else LocalStore()
    return _store


def use_store(new: LocalStore | S3Store | None) -> None:
    """Replaces the store (tests); None goes back to the one the settings choose."""
    global _store
    _store = new


def _key(url: str | None) -> str | None:
    """The store key of a URL saved by this module, or None for anything else (outside links, "../" tricks)."""
    if not url or not url.startswith(URL_PREFIX + "/"):
        return None
    key = url.removeprefix(URL_PREFIX + "/")
    if not key or any(part in ("", ".", "..") for part in key.split("/")):
        return None
    return key


MAX_IMAGE_PIXELS = 40_000_000  # 40 megapixels: bigger than any phone photo, small enough to decode safely


def detect_type(content: bytes) -> str | None:
    """The file's real type from its first bytes (SEC-011), whatever the browser said it was."""
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    if content.startswith(b"%PDF"):
        return "application/pdf"
    return None


def clean_image(content: bytes, kind: str, name: str | None = "") -> bytes:
    """Decodes the image and saves it again (SEC-011, PRIV-005): only the pixels survive, so location (GPS),
    camera details and anything hidden after the image data are gone. The photo keeps its orientation.
    400 when it isn't a real image or is absurdly large."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        with Image.open(io.BytesIO(content)) as probe:
            if probe.width * probe.height > MAX_IMAGE_PIXELS:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{name}: image is too large")
            probe.verify()
        with Image.open(io.BytesIO(content)) as image:
            image = ImageOps.exif_transpose(image)
            fmt = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}[kind]
            if fmt == "JPEG" and image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            out = io.BytesIO()
            options = {"quality": 90} if fmt in ("JPEG", "WEBP") else {}
            image.save(out, format=fmt, **options)  # no exif, no icc or comments carried over
            return out.getvalue()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{name}: the file is not a readable image") from exc


def _save(file: UploadFile, folder: str, allowed: dict[str, str], max_bytes: int, kinds: str) -> str:
    ext = allowed.get(file.content_type or "")
    if ext is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{file.filename}: only {kinds} files are allowed")
    content = file.file.read()  # sync on purpose: routes that save files are plain def (BE-002)
    if len(content) > max_bytes:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"{file.filename}: file is larger than {max_bytes // (1024 * 1024)} MB"
        )
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{file.filename}: file is empty")
    if detect_type(content) != file.content_type:  # SEC-011: the content decides, not the header
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{file.filename}: the file's content is not {kinds}")
    if file.content_type in IMAGE_TYPES:
        content = clean_image(content, file.content_type, file.filename)

    name = f"{uuid.uuid4().hex}{ext}"  # random name: nobody can guess another file's URL
    store().put(f"{folder}/{name}", content)
    return f"{URL_PREFIX}/{folder}/{name}"


def save_image(file: UploadFile, folder: str) -> str:
    """Validates and saves one image (JPEG, PNG, WebP, max 5 MB). Returns its public URL. Raises 400 otherwise."""
    return _save(file, folder, IMAGE_TYPES, MAX_IMAGE_BYTES, "JPEG, PNG or WebP")


def save_document(file: UploadFile, folder: str) -> str:
    """Validates and saves a document such as a license (PDF or image, max 10 MB). Returns its public URL."""
    return _save(file, folder, DOCUMENT_TYPES, MAX_DOCUMENT_BYTES, "PDF, JPEG, PNG or WebP")


def _path_of(url: str) -> Path | None:
    """Where a URL's file is on disk with the local store (tests and local runs); None for other URLs."""
    key = _key(url)
    return LocalStore()._path(key) if key else None


def exists(url: str | None) -> bool:
    key = _key(url)
    return key is not None and store().get(key) is not None


def read_file(url: str) -> bytes:
    """The stored bytes of a file saved by this module (e.g. a cleaned scan photo for the recognizer)."""
    key = _key(url)
    data = store().get(key) if key else None
    if data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The file is missing")
    return data


def copy_file(url: str, folder: str) -> str:
    """Copies a saved file into another folder (e.g. a scan photo into a place's training images).
    Returns the new URL. Raises 404 when the original file is missing."""
    key = _key(url)
    data = store().get(key) if key else None
    if data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The original file is missing")
    name = f"{uuid.uuid4().hex}{Path(key).suffix}"
    store().put(f"{folder}/{name}", data)
    return f"{URL_PREFIX}/{folder}/{name}"


def delete_file(url: str | None) -> None:
    """Deletes a file previously saved by this module. Ignores URLs that point elsewhere."""
    key = _key(url)
    if key:
        store().delete(key)


def delete_folder(folder: str) -> None:
    """Deletes every file under a folder, e.g. "places/12" when the place is deleted."""
    store().delete_folder(folder)


def public_file(folder: str, rest: str) -> bytes:
    """A file in a public folder (place photos), for /uploads/<folder>/... 404 for private folders and missing files."""
    key = _key(f"{URL_PREFIX}/{folder}/{rest}")
    data = store().get(key) if key and folder in PUBLIC_FOLDERS else None
    if data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    return data


# ---------- private files: signed links ----------


def _signing_key() -> bytes:
    # derived from the JWT secret, so production gets a strong key from the same startup check (SEC-002)
    return hmac.new(settings.jwt_secret.encode(), b"egyptora signed file links", hashlib.sha256).digest()


def _signature(relative: str, expires: int) -> str:
    return hmac.new(_signing_key(), f"{relative}\n{expires}".encode(), hashlib.sha256).hexdigest()


def is_public(url: str) -> bool:
    relative = url.removeprefix(URL_PREFIX + "/")
    return relative.split("/", 1)[0] in PUBLIC_FOLDERS


def link_for(url: str | None, now: float | None = None) -> str | None:
    """The URL to send to a client: public and outside files unchanged, private files as a signed link."""
    if not url or not url.startswith(URL_PREFIX + "/") or is_public(url):
        return url
    relative = url.removeprefix(URL_PREFIX + "/")
    expires = (int(now if now is not None else time.time()) // LINK_STEP_SECONDS + 2) * LINK_STEP_SECONDS
    return f"{SIGNED_PREFIX}/{relative}?expires={expires}&signature={_signature(relative, expires)}"


def private_file(relative: str, expires: int, signature: str) -> bytes:
    """The file a signed link points to. Raises 403 for a wrong or expired link, 404 for a missing file."""
    if expires < time.time() or not hmac.compare_digest(signature, _signature(relative, expires)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This link is not valid or has expired")
    key = _key(f"{URL_PREFIX}/{relative}")
    data = store().get(key) if key else None
    if data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    return data


# Use for any response field that holds a stored file URL that may be private.
FileUrl = Annotated[str, PlainSerializer(link_for, return_type=str)]
