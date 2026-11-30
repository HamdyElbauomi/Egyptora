"""Private files through signed links (SEC-006). Owner: Person 1.

Why: company licences and travelers' scan photos must not be open to anyone who has (or guesses) a URL.
The API only hands out a signed, expiring link to people allowed to see the file (see app/core/storage.py),
and this route checks the link before sending the file. No login header is needed, so <img> and <a> work.
"""

import mimetypes

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from app.core.storage import SIGNED_PREFIX, private_file

router = APIRouter(prefix=SIGNED_PREFIX.removeprefix("/api/v1"), tags=["Files"])


@router.get(
    "/{path:path}",
    summary="Open a private file with a signed link",
    responses={403: {"description": "Wrong or expired link"}, 404: {"description": "No such file"}},
)
def open_private_file(
    path: str,
    expires: int = Query(..., description="Unix time the link stops working"),
    signature: str = Query(..., max_length=128),
) -> FileResponse:
    """Then: the browser shows the licence or the photo. Links come from API responses and expire in 15-30 minutes."""
    file = private_file(path, expires, signature)
    media_type = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
    return FileResponse(
        file,
        media_type=media_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=900",
            "Referrer-Policy": "no-referrer",
        },
    )
