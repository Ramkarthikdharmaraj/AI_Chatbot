"""FAISS index persisted beside a model fingerprint and reconciled with PostgreSQL."""

import json
import os
import threading
from pathlib import Path

import faiss
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Document, DocumentChunk
from ..integrations.gemini import Provider


class VectorStore:
    def __init__(self, directory: Path, fingerprint: str, provider: Provider, owner_id: str):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)
        self.fingerprint = fingerprint
        self.provider = provider
        self.owner_id = owner_id
        self.lock = threading.RLock()
        self.index = None
        self.index_path = self.directory / "chunks.faiss"
        self.meta_path = self.directory / "index.json"
        self.meta_mtime_ns: int | None = None

    def reconcile(self, session: Session):
        with self.lock:
            rows = self._rows(session)
            ids = [row.id for row in rows]
            try:
                meta = json.loads(self.meta_path.read_text())
                if meta == {"fingerprint": self.fingerprint, "ids": ids}:
                    self.index = faiss.read_index(str(self.index_path))
                    if self.index.ntotal == len(ids):
                        self.meta_mtime_ns = self.meta_path.stat().st_mtime_ns
                        return
            except (OSError, ValueError, RuntimeError):
                pass
            self.rebuild(session, rows)

    def rebuild(self, session: Session, rows: list[DocumentChunk] | None = None):
        with self.lock:
            rows = rows if rows is not None else self._rows(session)
            ids = [row.id for row in rows]
            if rows:
                # Provider batch limits vary; keep requests bounded even for large collections.
                batches = []
                for start in range(0, len(rows), 32):
                    batch = rows[start:start + 32]
                    embedded = self.provider.embed([row.content for row in batch])
                    if len(embedded) != len(batch):
                        raise ValueError("Embedding provider returned an unexpected vector count")
                    batches.extend(embedded)
                vectors = np.asarray(batches, dtype="float32")
                if len(vectors) != len(rows) or vectors.ndim != 2:
                    raise ValueError("Embedding provider returned an unexpected vector count")
                faiss.normalize_L2(vectors)
                index = faiss.IndexIDMap2(faiss.IndexFlatIP(vectors.shape[1]))
                index.add_with_ids(vectors, np.asarray(ids, dtype="int64"))
            else:
                index = None
            meta = {"fingerprint": self.fingerprint, "ids": ids}
            if index is not None:
                temp = self.index_path.with_suffix(".tmp")
                faiss.write_index(index, str(temp))
                os.replace(temp, self.index_path)
            elif self.index_path.exists():
                self.index_path.unlink()
            temp_meta = self.meta_path.with_suffix(".tmp")
            temp_meta.write_text(json.dumps(meta))
            os.replace(temp_meta, self.meta_path)
            self.index = index
            self.meta_mtime_ns = self.meta_path.stat().st_mtime_ns

    def _rows(self, session: Session) -> list[DocumentChunk]:
        return session.scalars(select(DocumentChunk).join(Document).where(Document.owner_id == self.owner_id)
                               .order_by(DocumentChunk.id)).all()

    def search(self, query: str, k: int, allowed_ids: set[int] | None = None) -> list[tuple[int, float]]:
        with self.lock:
            if self.index is None or allowed_ids is not None and not allowed_ids:
                return []
            vector = np.asarray(self.provider.embed([query]), dtype="float32")
            if vector.shape != (1, self.index.d):
                raise ValueError("Query embedding dimension does not match the stored index")
            faiss.normalize_L2(vector)
            limit = min(self.index.ntotal, k if allowed_ids is None else max(k * 4, 20))
            while True:
                scores, ids = self.index.search(vector, limit)
                hits = [(int(row_id), float(score)) for row_id, score in zip(ids[0], scores[0])
                        if row_id >= 0 and (allowed_ids is None or int(row_id) in allowed_ids)]
                if len(hits) >= k or limit == self.index.ntotal:
                    return hits[:k]
                limit = min(self.index.ntotal, limit * 2)


class IndexRegistry:
    def __init__(self, directory: Path, fingerprint: str, provider: Provider):
        self.directory = directory
        self.fingerprint = fingerprint
        self.provider = provider
        self.lock = threading.RLock()
        self.stores: dict[str, VectorStore] = {}

    def get(self, owner_id: str, session: Session) -> VectorStore:
        with self.lock:
            if owner_id not in self.stores:
                store = VectorStore(self.directory / owner_id, self.fingerprint, self.provider, owner_id)
                store.reconcile(session)
                self.stores[owner_id] = store
            store = self.stores[owner_id]
            current_mtime = store.meta_path.stat().st_mtime_ns if store.meta_path.exists() else None
            if current_mtime != store.meta_mtime_ns:
                store.reconcile(session)
            return store
