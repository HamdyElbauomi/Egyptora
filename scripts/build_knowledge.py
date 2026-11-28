"""Prepare the AI's retrieval index: cut every place's verified info into passages and embed them.

    python -m scripts.build_knowledge

Optional: passages also refresh on their own when a place changes. Embedding needs USE_LLM=true and a key.
"""

import app.models  # noqa: F401
from app.ai.rag.index import rebuild
from app.core.database import SessionLocal


def main() -> None:
    with SessionLocal() as db:
        print(rebuild(db))


if __name__ == "__main__":
    main()
