"""Choose MIN_RELEVANCE using labeled questions from the actual document set.

CSV columns: question,present (1 if answer exists in uploaded documents, else 0).
Run from backend/: ../.venv/bin/python calibrate.py owner@example.com questions.csv
"""

import csv
import sys

from app.config import Settings
from app.db import make_session_factory
from app.models import User
from app.services.gemini import GeminiProvider
from app.services.vector_store import IndexRegistry
from sqlalchemy import select


def best_threshold(samples: list[tuple[float, bool]]) -> tuple[float, float]:
    if {label for _, label in samples} != {False, True}:
        raise ValueError("Include both present and absent questions")
    scores = sorted({score for score, _ in samples})
    candidates = [0.0, 1.0] + [(a + b) / 2 for a, b in zip(scores, scores[1:])]
    candidates += scores
    best = (0.0, -1.0)
    for threshold in candidates:
        positive = [score >= threshold for score, label in samples if label]
        negative = [score < threshold for score, label in samples if not label]
        balanced_accuracy = (sum(positive) / len(positive) + sum(negative) / len(negative)) / 2
        if balanced_accuracy > best[1]:
            best = (threshold, balanced_accuracy)
    return best


def main(email: str, path: str):
    settings = Settings()
    provider = GeminiProvider(settings)
    engine, session_factory = make_session_factory(settings.database_url.get_secret_value())
    indexes = IndexRegistry(settings.vector_store_dir, settings.embedding_fingerprint, provider)
    with session_factory() as session:
        user = session.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            raise ValueError("The specified user does not exist")
        store = indexes.get(user.id, session)
    with open(path, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    samples = []
    for row in rows:
        if row["present"] not in {"0", "1"}:
            raise ValueError("present must be 0 or 1")
        matches = store.search(row["question"], 1)
        samples.append((matches[0][1] if matches else 0.0, row["present"] == "1"))
    threshold, balanced_accuracy = best_threshold(samples)
    print(f"Suggested MIN_RELEVANCE={threshold:.4f}; retrieval balanced accuracy={balanced_accuracy:.3f}")
    print("Review false positives and answer quality manually before using this value.")
    engine.dispose()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python calibrate.py owner@example.com questions.csv")
    main(sys.argv[1], sys.argv[2])
