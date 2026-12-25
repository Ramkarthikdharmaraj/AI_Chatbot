import json
import logging
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import ChatHistory, ChatMessage, ChatSession, Document, DocumentChunk
from ..schemas.api import AskRequest, AskResponse, MessageResponse, SessionSummary, Source
from .gemini import Provider
from .vector_store import VectorStore


UNAVAILABLE = "I couldn't find this information in the uploaded documents."
logger = logging.getLogger(__name__)


def list_sessions(session: Session, owner_id: str) -> list[SessionSummary]:
    sessions = session.scalars(select(ChatSession).where(ChatSession.owner_id == owner_id)
                               .order_by(ChatSession.created_at.desc()).limit(30)).all()
    result = []
    for item in sessions:
        messages = session.scalars(select(ChatMessage).where(ChatMessage.session_id == item.id)
                                   .order_by(ChatMessage.id)).all()
        first_question = next((message.content for message in messages if message.role == "user"), "New conversation")
        result.append(SessionSummary(id=item.id, title=first_question[:64],
                                     created_at=item.created_at, message_count=len(messages)))
    return result


def get_messages(session: Session, owner_id: str, session_id: str) -> list[MessageResponse]:
    conversation = session.scalar(select(ChatSession).where(ChatSession.id == session_id,
                                                           ChatSession.owner_id == owner_id))
    if conversation is None:
        raise HTTPException(404, "Chat session not found")
    messages = session.scalars(select(ChatMessage).where(ChatMessage.session_id == session_id)
                               .order_by(ChatMessage.id)).all()
    return [MessageResponse(role=item.role, content=item.content, created_at=item.created_at,
                            sources=[Source.model_validate(value) for value in json.loads(item.sources_json or "[]")])
            for item in messages]


def ask(session: Session, owner_id: str, store: VectorStore, provider: Provider,
        settings: Settings, request: AskRequest) -> AskResponse:
    session_id = str(request.session_id or uuid4())
    if request.session_id:
        conversation = session.scalar(select(ChatSession).where(ChatSession.id == session_id,
                                                               ChatSession.owner_id == owner_id))
        if conversation is None:
            raise HTTPException(404, "Chat session not found")
    else:
        session.add(ChatSession(id=session_id, owner_id=owner_id))
    try:
        candidates = store.search(request.question, settings.top_k)
    except Exception as exc:
        logger.exception("Document search failed owner=%s", owner_id)
        raise HTTPException(503, "AI service is temporarily unavailable") from exc
    if not candidates and session.scalar(select(Document.id).where(Document.owner_id == owner_id).limit(1)):
        logger.error("No vectors returned for owner with documents owner=%s", owner_id)
        raise HTTPException(503, "Document search index is unavailable")
    logger.info("Document search owner=%s hits=%d best_score=%.3f cutoff=%.3f",
                owner_id, len(candidates), candidates[0][1] if candidates else 0, settings.min_relevance)
    relevant = [(chunk_id, score) for chunk_id, score in candidates if score >= settings.min_relevance]
    rows = {row.id: row for row in session.scalars(
        select(DocumentChunk).join(Document).where(Document.owner_id == owner_id,
                                                   DocumentChunk.id.in_([chunk_id for chunk_id, _ in relevant]))
    ).all()}
    if relevant and len(rows) != len(relevant):
        logger.error("Vector metadata mismatch owner=%s hits=%d rows=%d", owner_id, len(relevant), len(rows))
        raise HTTPException(503, "Document search index is out of sync")
    answer = UNAVAILABLE
    sources = []
    if relevant:
        context = "\n\n".join(f"[{chunk_id}] {rows[chunk_id].content}" for chunk_id, _ in relevant if chunk_id in rows)
        if context:
            try:
                result = provider.answer(request.question, context)
            except Exception as exc:
                logger.exception("Gemini answer generation failed owner=%s", owner_id)
                raise HTTPException(503, "AI service is temporarily unavailable") from exc
            cited_ids = list(dict.fromkeys(result.chunk_ids))
            if result.supported and (not result.answer.strip() or not cited_ids or
                                     any(chunk_id not in rows for chunk_id in cited_ids)):
                logger.error("Gemini returned unverified citations owner=%s", owner_id)
                raise HTTPException(502, "AI answer could not be verified against retrieved sources")
            if result.supported and result.answer.strip() and cited_ids and all(chunk_id in rows for chunk_id in cited_ids):
                answer = result.answer.strip()
                for chunk_id in cited_ids:
                    row = rows[chunk_id]
                    sources.append(Source(document_id=row.document_id, filename=row.document.filename,
                                          page_number=row.page_number, section=row.section_heading or "Section not identified",
                                          chunk_id=chunk_id, excerpt=row.content))
            elif not result.supported:
                logger.info("Retrieved excerpts did not support answer owner=%s", owner_id)
    question_message = ChatMessage(session_id=session_id, role="user", content=request.question)
    answer_message = ChatMessage(session_id=session_id, role="assistant", content=answer,
                                 sources_json=json.dumps([source.model_dump() for source in sources]))
    session.add_all([question_message, answer_message])
    session.flush()
    session.add(ChatHistory(owner_id=owner_id, conversation_id=session_id,
                            question_message_id=question_message.id, answer_message_id=answer_message.id))
    session.commit()
    return AskResponse(answer=answer, found_in_documents=bool(sources), sources=sources, session_id=session_id)

