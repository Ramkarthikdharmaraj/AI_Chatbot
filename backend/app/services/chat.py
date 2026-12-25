import json
import logging
from dataclasses import dataclass
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import ChatHistory, ChatMessage, ChatSession, ConversationShare, Document, DocumentChunk, User
from ..schemas.api import AskRequest, AskResponse, MessageResponse, SessionSummary, SharedUser, Source
from ..integrations.gemini import Provider
from .vector_store import VectorStore


UNAVAILABLE = "I couldn't find this information in the uploaded documents."
logger = logging.getLogger(__name__)


def visible_session(session: Session, user_id: str, session_id: str) -> ChatSession:
    shared = select(ConversationShare.conversation_id).where(ConversationShare.user_id == user_id)
    conversation = session.scalar(select(ChatSession).where(
        ChatSession.id == session_id,
        or_(ChatSession.owner_id == user_id, ChatSession.id.in_(shared))))
    if conversation is None:
        raise HTTPException(404, "Chat session not found")
    return conversation


def owned_session(session: Session, user_id: str, session_id: str) -> ChatSession:
    conversation = visible_session(session, user_id, session_id)
    if conversation.owner_id != user_id:
        raise HTTPException(403, "Shared conversations are view only")
    return conversation


def session_summary(session: Session, user_id: str, item: ChatSession) -> SessionSummary:
    first_question = session.scalar(select(ChatMessage.content).where(
        ChatMessage.session_id == item.id, ChatMessage.role == "user").order_by(ChatMessage.id).limit(1))
    count = session.scalar(select(func.count(ChatMessage.id)).where(ChatMessage.session_id == item.id)) or 0
    return SessionSummary(id=item.id, title=item.title or (first_question or "New conversation")[:64],
                          created_at=item.created_at, message_count=count,
                          view_only=item.owner_id != user_id,
                          owner_name=item.owner.display_name if item.owner_id != user_id else None)


def list_sessions(session: Session, user_id: str) -> list[SessionSummary]:
    shared = select(ConversationShare.conversation_id).where(ConversationShare.user_id == user_id)
    sessions = session.scalars(select(ChatSession).where(
        or_(ChatSession.owner_id == user_id, ChatSession.id.in_(shared)))
                               .order_by(ChatSession.created_at.desc()).limit(50)).all()
    return [session_summary(session, user_id, item) for item in sessions]


def get_session(session: Session, user_id: str, session_id: str) -> SessionSummary:
    return session_summary(session, user_id, visible_session(session, user_id, session_id))


def get_messages(session: Session, user_id: str, session_id: str) -> list[MessageResponse]:
    visible_session(session, user_id, session_id)
    messages = session.scalars(select(ChatMessage).where(ChatMessage.session_id == session_id)
                               .order_by(ChatMessage.id)).all()
    return [MessageResponse(role=item.role, content=item.content, created_at=item.created_at,
                            sources=[Source.model_validate(value) for value in json.loads(item.sources_json or "[]")])
            for item in messages]


def rename_session(session: Session, user_id: str, session_id: str, title: str) -> SessionSummary:
    conversation = owned_session(session, user_id, session_id)
    conversation.title = title
    session.commit()
    return session_summary(session, user_id, conversation)


def delete_session(session: Session, user_id: str, session_id: str):
    conversation = owned_session(session, user_id, session_id)
    session.execute(delete(ChatHistory).where(ChatHistory.conversation_id == session_id,
                                               ChatHistory.owner_id == user_id))
    session.execute(delete(ConversationShare).where(ConversationShare.conversation_id == session_id))
    session.delete(conversation)
    session.commit()


def list_shares(session: Session, user_id: str, session_id: str) -> list[SharedUser]:
    conversation = owned_session(session, user_id, session_id)
    return [SharedUser(id=share.viewer.id, email=share.viewer.email,
                       display_name=share.viewer.display_name) for share in conversation.shares]


def share_session(session: Session, user_id: str, session_id: str, email: str) -> SharedUser:
    owned_session(session, user_id, session_id)
    viewer = session.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if viewer is None:
        raise HTTPException(404, "No registered user has that email")
    if viewer.id == user_id:
        raise HTTPException(400, "You already own this conversation")
    existing = session.scalar(select(ConversationShare).where(
        ConversationShare.conversation_id == session_id, ConversationShare.user_id == viewer.id))
    if existing is None:
        session.add(ConversationShare(conversation_id=session_id, user_id=viewer.id))
        session.commit()
    return SharedUser(id=viewer.id, email=viewer.email, display_name=viewer.display_name)


def revoke_share(session: Session, user_id: str, session_id: str, viewer_id: str):
    owned_session(session, user_id, session_id)
    result = session.execute(delete(ConversationShare).where(
        ConversationShare.conversation_id == session_id, ConversationShare.user_id == viewer_id))
    if result.rowcount == 0:
        raise HTTPException(404, "Shared user not found")
    session.commit()


@dataclass(frozen=True)
class GroundingResult:
    answer: str
    sources: list[Source]
    input_tokens: int = 0
    output_tokens: int = 0


def ground_question(session: Session, owner_id: str, store: VectorStore, provider: Provider,
                    settings: Settings, question: str,
                    allowed_document_ids: set[str] | None = None) -> GroundingResult:
    allowed_chunks: set[int] | None = None
    if allowed_document_ids is not None:
        if not allowed_document_ids:
            return GroundingResult(UNAVAILABLE, [])
        allowed_chunks = set(session.scalars(select(DocumentChunk.id).join(Document).where(
            Document.owner_id == owner_id, Document.id.in_(allowed_document_ids))))
        if not allowed_chunks:
            raise HTTPException(503, "Assigned documents are not indexed")
    try:
        candidates = store.search(question, settings.top_k, allowed_chunks)
    except Exception as exc:
        logger.exception("Document search failed owner=%s", owner_id)
        raise HTTPException(503, "AI service is temporarily unavailable") from exc
    has_documents = bool(allowed_chunks) if allowed_chunks is not None else bool(
        session.scalar(select(Document.id).where(Document.owner_id == owner_id).limit(1)))
    if not candidates and has_documents:
        logger.error("No vectors returned for owner with documents owner=%s", owner_id)
        raise HTTPException(503, "Document search index is unavailable")
    logger.info("Document search owner=%s hits=%d best_score=%.3f cutoff=%.3f",
                owner_id, len(candidates), candidates[0][1] if candidates else 0, settings.min_relevance)
    relevant = [(chunk_id, score) for chunk_id, score in candidates if score >= settings.min_relevance]
    query = select(DocumentChunk).join(Document).where(
        Document.owner_id == owner_id, DocumentChunk.id.in_([chunk_id for chunk_id, _ in relevant]))
    if allowed_document_ids is not None:
        query = query.where(Document.id.in_(allowed_document_ids))
    rows = {row.id: row for row in session.scalars(query).all()}
    if relevant and len(rows) != len(relevant):
        logger.error("Vector metadata mismatch owner=%s hits=%d rows=%d", owner_id, len(relevant), len(rows))
        raise HTTPException(503, "Document search index is out of sync")
    answer = UNAVAILABLE
    sources: list[Source] = []
    input_tokens = output_tokens = 0
    if relevant:
        context = "\n\n".join(f"[{chunk_id}] {rows[chunk_id].content}" for chunk_id, _ in relevant if chunk_id in rows)
        if context:
            try:
                result = provider.answer(question, context)
            except Exception as exc:
                logger.exception("Gemini answer generation failed owner=%s", owner_id)
                raise HTTPException(503, "AI service is temporarily unavailable") from exc
            cited_ids = list(dict.fromkeys(result.chunk_ids))
            input_tokens, output_tokens = result.input_tokens, result.output_tokens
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
    return GroundingResult(answer, sources, input_tokens, output_tokens)


def ask(session: Session, owner_id: str, store: VectorStore, provider: Provider,
        settings: Settings, request: AskRequest) -> AskResponse:
    session_id = str(request.session_id or uuid4())
    if request.session_id:
        owned_session(session, owner_id, session_id)
    else:
        session.add(ChatSession(id=session_id, owner_id=owner_id))
    grounded = ground_question(session, owner_id, store, provider, settings, request.question)
    question_message = ChatMessage(session_id=session_id, role="user", content=request.question)
    answer_message = ChatMessage(session_id=session_id, role="assistant", content=grounded.answer,
                                 sources_json=json.dumps([source.model_dump() for source in grounded.sources]),
                                 input_tokens=grounded.input_tokens, output_tokens=grounded.output_tokens)
    session.add_all([question_message, answer_message])
    session.flush()
    session.add(ChatHistory(owner_id=owner_id, conversation_id=session_id,
                            question_message_id=question_message.id, answer_message_id=answer_message.id))
    session.commit()
    return AskResponse(answer=grounded.answer, found_in_documents=bool(grounded.sources),
                       sources=grounded.sources, session_id=session_id)

