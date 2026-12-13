"""Saving uploaded files to disk, and who may open them.

Files are stored in settings.upload_dir (default: ./uploads, ignored by Git) and the database keeps a stored URL,
e.g. "/uploads/places/12/3f9c...e1.jpg". Swap this module for S3 later (AWS-001) without touching the routers.

Uploads are checked by their content, not the type the browser claims (SEC-011), and images are decoded and saved
again, which drops location (GPS), camera details and anything hidden in the file (PRIV-005).

Public and private files (SEC-006):
- Only the top-level folders in PUBLIC_FOLDERS (place photos) are served to anyone at /uploads/<folder>/...
  Every other folder is private by default: company licences (companies/) and travelers' scan photos (scans/).
- A private file is opened through a signed link, /api/v1/files/<path>?expires=...&signature=..., that the API
  puts in responses only for people allowed to see the file (the owner, an admin). The link works without a
  login header, so <img> and <a> can use it, and expires after 15 to 30 minutes. This is how S3 presigned
  URLs will work too. Response schemas use the FileUrl type, which signs private URLs when they are sent.
"""

import hashlib
import hmac
import io
import time
import uuid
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

    target_dir = upload_root() / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"  # random name: nobody can guess another file's URL
    (target_dir / name).write_bytes(content)
    return f"{URL_PREFIX}/{folder}/{name}"


def save_image(file: UploadFile, folder: str) -> str:
    """Validates and saves one image (JPEG, PNG, WebP, max 5 MB). Returns its public URL. Raises 400 otherwise."""
    return _save(file, folder, IMAGE_TYPES, MAX_IMAGE_BYTES, "JPEG, PNG or WebP")


def save_document(file: UploadFile, folder: str) -> str:
    """Validates and saves a document such as a license (PDF or image, max 10 MB). Returns its public URL."""
    return _save(file, folder, DOCUMENT_TYPES, MAX_DOCUMENT_BYTES, "PDF, JPEG, PNG or WebP")


def _path_of(url: str) -> Path | None:
    if not url.startswith(URL_PREFIX + "/"):
        return None
    path = (upload_root() / url.removeprefix(URL_PREFIX + "/")).resolve()
    return path if upload_root().resolve() in path.parents else None


def read_file(url: str) -> bytes:
    """The stored bytes of a file saved by this module (e.g. a cleaned scan photo for the recognizer)."""
    path = _path_of(url)
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The file is missing")
    return path.read_bytes()


def copy_file(url: str, folder: str) -> str:
    """Copies a saved file into another folder (e.g. a scan photo into a place's training images).
    Returns the new URL. Raises 404 when the original file is missing."""
    source = _path_of(url)
    if source is None or not source.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The original file is missing")
    target_dir = upload_root() / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{source.suffix}"
    (target_dir / name).write_bytes(source.read_bytes())
    return f"{URL_PREFIX}/{folder}/{name}"


def delete_file(url: str | None) -> None:
    """Deletes a file previously saved by this module. Ignores URLs that point elsewhere."""
    if not url or not url.startswith(URL_PREFIX + "/"):
        return
    relative = url.removeprefix(URL_PREFIX + "/")
    path = (upload_root() / relative).resolve()
    if upload_root().resolve() in path.parents and path.is_file():
        path.unlink()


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


def private_file(relative: str, expires: int, signature: str) -> Path:
    """The file a signed link points to. Raises 403 for a wrong or expired link, 404 for a missing file."""
    if expires < time.time() or not hmac.compare_digest(signature, _signature(relative, expires)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This link is not valid or has expired")
    path = _path_of(f"{URL_PREFIX}/{relative}")
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    return path


# Use for any response field that holds a stored file URL that may be private.
FileUrl = Annotated[str, PlainSerializer(link_for, return_type=str)]
