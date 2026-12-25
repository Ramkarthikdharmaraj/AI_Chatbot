import logging
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import Document, DocumentChunk
from .processing import chunks, extract, validate_file
from .vector_store import VectorStore


logger = logging.getLogger(__name__)


def list_documents(session: Session, owner_id: str) -> list[Document]:
    return session.scalars(select(Document).where(Document.owner_id == owner_id)
                           .order_by(Document.uploaded_at.desc())).all()


def restore_index(store: VectorStore, session: Session):
    try:
        store.reconcile(session)
    except Exception:
        logger.exception("Index reconciliation failed after a rolled-back operation")


def upload_document(session: Session, owner_id: str, store: VectorStore, settings: Settings,
                    filename: str, data: bytes) -> Document:
    original_name = Path(filename.replace("\\", "/")).name
    if not original_name or len(original_name) > 255:
        raise HTTPException(400, "A valid filename is required")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "File exceeds the upload size limit")
    try:
        file_type = validate_file(original_name, data)
        parts = chunks(extract(data, file_type), settings.chunk_size, settings.chunk_overlap)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        logger.exception("Document parsing failed owner=%s filename=%s", owner_id, original_name)
        raise HTTPException(400, "The document could not be parsed") from exc
    if not parts:
        raise HTTPException(400, "No extractable text was found in the document")
    document_id = str(uuid4())
    path = settings.upload_dir / owner_id / f"{document_id}.{file_type}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    document = Document(id=document_id, owner_id=owner_id, filename=original_name,
                        file_path=str(path), file_type=file_type, processing_status="completed")
    try:
        session.add(document)
        session.flush()
        for number, part in enumerate(parts):
            session.add(DocumentChunk(document_id=document_id, chunk_index=number, content=part.text,
                                      page_number=part.page_number, section_heading=part.section))
        session.flush()
        for chunk in document.chunks:
            chunk.vector_reference = str(chunk.id)
        try:
            store.rebuild(session)
        except Exception as exc:
            logger.exception("Document indexing failed owner=%s document=%s", owner_id, document_id)
            raise HTTPException(503, "Document indexing failed. Please try again.") from exc
        session.commit()
    except Exception:
        session.rollback()
        path.unlink(missing_ok=True)
        restore_index(store, session)
        raise
    return document


def delete_document(session: Session, owner_id: str, store: VectorStore, document_id: str):
    document = session.scalar(select(Document).where(Document.id == document_id, Document.owner_id == owner_id))
    if document is None:
        raise HTTPException(404, "Document not found")
    path = Path(document.file_path)
    try:
        session.delete(document)
        session.flush()
        try:
            store.rebuild(session)
        except Exception as exc:
            logger.exception("Document index update failed during delete owner=%s document=%s", owner_id, document_id)
            raise HTTPException(503, "Document indexing failed. Please try again.") from exc
        session.commit()
    except Exception:
        session.rollback()
        restore_index(store, session)
        raise
    path.unlink(missing_ok=True)


def reindex_documents(session: Session, owner_id: str, store: VectorStore, settings: Settings) -> int:
    """Reparse stored originals and atomically replace one user's chunks and index."""
    documents = list_documents(session, owner_id)
    try:
        for document in documents:
            data = Path(document.file_path).read_bytes()
            file_type = validate_file(document.filename, data)
            if file_type != document.file_type:
                raise ValueError(f"Stored file type changed for document {document.id}")
            parts = chunks(extract(data, file_type), settings.chunk_size, settings.chunk_overlap)
            if not parts:
                raise ValueError(f"No extractable text in document {document.id}")
            document.chunks.clear()
            session.flush()
            for number, part in enumerate(parts):
                document.chunks.append(DocumentChunk(chunk_index=number, content=part.text,
                                                     page_number=part.page_number,
                                                     section_heading=part.section))
            session.flush()
            for chunk in document.chunks:
                chunk.vector_reference = str(chunk.id)
            logger.info("Reprocessed document id=%s owner=%s chunks=%d", document.id, owner_id, len(parts))
        store.rebuild(session)
        session.commit()
    except Exception:
        session.rollback()
        restore_index(store, session)
        logger.exception("Document reindex failed owner=%s", owner_id)
        raise
    return len(documents)

