"""Rebuild stored document chunks and FAISS indexes after parser changes.

Run from backend/: ../.venv/bin/python -m scripts.reindex_documents [--owner USER_ID]
"""

import argparse
import logging

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Document
from app.services.documents import reindex_documents
from app.services.gemini import GeminiProvider
from app.services.vector_store import IndexRegistry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", help="Reindex only this user's documents")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = Settings()
    engine = create_engine(settings.database_url.get_secret_value())
    provider = GeminiProvider(settings)
    registry = IndexRegistry(settings.vector_store_dir, settings.embedding_fingerprint, provider)
    with Session(engine) as session:
        owners = [args.owner] if args.owner else list(session.scalars(select(Document.owner_id).distinct()))
        for owner_id in owners:
            store = registry.get(owner_id, session)
            count = reindex_documents(session, owner_id, store, settings)
            print(f"Reindexed {count} document(s) for user {owner_id}")
    engine.dispose()


if __name__ == "__main__":
    main()
