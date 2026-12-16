"""Saves every stored image again without location (GPS) or camera details (PRIV-005). Run once after deploying
SEC-011/PRIV-005, for photos uploaded before; new uploads are cleaned when they arrive. Safe to run again.

    python -m scripts.clean_uploads
"""

from fastapi import HTTPException

from app.core.storage import IMAGE_TYPES, clean_image, detect_type, store


def main() -> None:
    cleaned = skipped = 0
    files = store()
    for key in list(files.keys()):
        content = files.get(key)
        kind = detect_type(content or b"")
        if kind not in IMAGE_TYPES:
            continue
        try:
            files.put(key, clean_image(content, kind, key.rsplit("/", 1)[-1]))
            cleaned += 1
        except HTTPException:
            skipped += 1  # not a readable image: left as it is, reported
            print(f"skipped (not a readable image): {key}")
    print(f"cleaned {cleaned} image(s), skipped {skipped}")


if __name__ == "__main__":
    main()
