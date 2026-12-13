"""Saves every stored image again without location (GPS) or camera details (PRIV-005). Run once after deploying
SEC-011/PRIV-005, for photos uploaded before; new uploads are cleaned when they arrive. Safe to run again.

    python -m scripts.clean_uploads
"""

from fastapi import HTTPException

from app.core.storage import IMAGE_TYPES, clean_image, detect_type, upload_root


def main() -> None:
    cleaned = skipped = 0
    for path in sorted(upload_root().rglob("*")):
        if not path.is_file():
            continue
        content = path.read_bytes()
        kind = detect_type(content)
        if kind not in IMAGE_TYPES:
            continue
        try:
            path.write_bytes(clean_image(content, kind, path.name))
            cleaned += 1
        except HTTPException:
            skipped += 1  # not a readable image: left as it is, reported
            print(f"skipped (not a readable image): {path.relative_to(upload_root())}")
    print(f"cleaned {cleaned} image(s), skipped {skipped}")


if __name__ == "__main__":
    main()
