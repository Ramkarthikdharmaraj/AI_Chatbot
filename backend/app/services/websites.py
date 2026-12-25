"""Website administration and isolated visitor RAG conversations."""

import json
import threading
from collections import OrderedDict
from datetime import datetime, timezone
from time import monotonic
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import (Document, WebsiteConversation, WebsiteDocument,
                      WebsiteIntegration, WebsiteMessage)
from ..repositories import websites as repository
from ..schemas.api import MessageResponse, Source
from ..schemas.website import (WebsiteAnswer, WebsiteAskRequest, WebsiteConfigInput,
                               WebsiteConversationSummary, WebsiteResponse)
from ..security import new_website_secret
from .chat import GroundingResult, ground_question
from ..integrations.gemini import Provider
from .vector_store import VectorStore


class WebsiteAnswerCache:
    def __init__(self, limit: int = 256, ttl_seconds: int = 300):
        self.limit = limit
        self.ttl_seconds = ttl_seconds
        self.lock = threading.Lock()
        self.items: OrderedDict[tuple, tuple[float, GroundingResult]] = OrderedDict()

    def get(self, key: tuple) -> GroundingResult | None:
        with self.lock:
            item = self.items.get(key)
            if item is None:
                return None
            if monotonic() - item[0] > self.ttl_seconds:
                self.items.pop(key, None)
                return None
            self.items.move_to_end(key)
            return item[1]

    def put(self, key: tuple, value: GroundingResult):
        with self.lock:
            self.items[key] = (monotonic(), value)
            self.items.move_to_end(key)
            while len(self.items) > self.limit:
                self.items.popitem(last=False)


def website_response(session: Session, website: WebsiteIntegration) -> WebsiteResponse:
    count = session.scalar(select(func.count(WebsiteConversation.id)).where(
        WebsiteConversation.website_id == website.id)) or 0
    usage = session.execute(select(func.coalesce(func.sum(WebsiteMessage.input_tokens), 0),
                                   func.coalesce(func.sum(WebsiteMessage.output_tokens), 0))
                            .join(WebsiteConversation).where(
                                WebsiteConversation.website_id == website.id)).one()
    return WebsiteResponse(id=website.id, name=website.name, logo_url=website.logo_url,
                           primary_color=website.primary_color, welcome_message=website.welcome_message,
                           position=website.position, allowed_origins=json.loads(website.allowed_origins_json),
                           document_access_mode=website.document_access_mode,
                           active=website.active, document_ids=[item.document_id for item in website.documents],
                           accessible_document_count=len(repository.assigned_document_ids(session, website)),
                           created_at=website.created_at, updated_at=website.updated_at,
                           conversations=count, input_tokens=usage[0], output_tokens=usage[1])


def create_website(session: Session, owner_id: str, config: WebsiteConfigInput):
    secret, digest = new_website_secret()
    website = WebsiteIntegration(id=str(uuid4()), owner_id=owner_id, secret_hash=digest,
                                 token_version=1, **config.model_dump(exclude={"allowed_origins"}),
                                 allowed_origins_json=json.dumps(config.allowed_origins))
    session.add(website)
    session.commit()
    return website_response(session, website), secret


def list_websites(session: Session, owner_id: str) -> list[WebsiteResponse]:
    websites = session.scalars(select(WebsiteIntegration).where(WebsiteIntegration.owner_id == owner_id)
                               .order_by(WebsiteIntegration.created_at.desc())).all()
    return [website_response(session, website) for website in websites]


def get_website(session: Session, owner_id: str, website_id: str) -> WebsiteResponse:
    return website_response(session, repository.owned_website(session, owner_id, website_id))


def update_website(session: Session, owner_id: str, website_id: str,
                   config: WebsiteConfigInput) -> WebsiteResponse:
    website = repository.owned_website(session, owner_id, website_id)
    origins = json.dumps(config.allowed_origins)
    if (origins != website.allowed_origins_json or config.active != website.active
            or config.document_access_mode != website.document_access_mode):
        website.token_version += 1
    for field, value in config.model_dump(exclude={"allowed_origins"}).items():
        setattr(website, field, value)
    website.allowed_origins_json = origins
    website.updated_at = datetime.now(timezone.utc)
    session.commit()
    return website_response(session, website)


def set_website_documents(session: Session, owner_id: str, website_id: str,
                          document_ids: set[str]) -> WebsiteResponse:
    website = repository.owned_website(session, owner_id, website_id)
    if website.document_access_mode == "all_owner":
        raise HTTPException(409, "Switch to selected documents before editing website document access")
    owned = set(session.scalars(select(Document.id).where(
        Document.id.in_(document_ids), Document.owner_id == owner_id,
        Document.processing_status == "completed")))
    if owned != document_ids:
        raise HTTPException(404, "One or more documents are unavailable in your workspace")
    current = {item.document_id for item in website.documents}
    if current != document_ids:
        website.documents.clear()
        session.flush()
        website.documents.extend(WebsiteDocument(document_id=document_id) for document_id in sorted(document_ids))
        website.token_version += 1
        website.updated_at = datetime.now(timezone.utc)
        session.commit()
    return website_response(session, website)


def revoke_website(session: Session, owner_id: str, website_id: str):
    website = repository.owned_website(session, owner_id, website_id)
    website.active = False
    website.token_version += 1
    website.updated_at = datetime.now(timezone.utc)
    session.commit()


def rotate_secret(session: Session, owner_id: str, website_id: str) -> str:
    website = repository.owned_website(session, owner_id, website_id)
    secret, digest = new_website_secret()
    website.secret_hash = digest
    website.token_version += 1
    website.updated_at = datetime.now(timezone.utc)
    session.commit()
    return secret


def ask_widget(session: Session, website: WebsiteIntegration, visitor_id: str,
               request: WebsiteAskRequest, store: VectorStore, provider: Provider,
               settings: Settings, cache: WebsiteAnswerCache) -> WebsiteAnswer:
    conversation_id = str(request.conversation_id or uuid4())
    if request.conversation_id:
        repository.visitor_conversation(session, website.id, visitor_id, conversation_id)
    else:
        session.add(WebsiteConversation(id=conversation_id, website_id=website.id, visitor_id=visitor_id))
    document_ids = repository.assigned_document_ids(session, website)
    key = (website.id, website.token_version, store.meta_mtime_ns, tuple(sorted(document_ids)),
           request.question.casefold().strip())
    grounded = cache.get(key)
    cache_hit = grounded is not None
    if grounded is None:
        grounded = ground_question(session, website.owner_id, store, provider, settings,
                                   request.question, document_ids)
        cache.put(key, grounded)
    input_tokens = 0 if cache_hit else grounded.input_tokens
    output_tokens = 0 if cache_hit else grounded.output_tokens
    session.add_all([
        WebsiteMessage(conversation_id=conversation_id, role="user", content=request.question),
        WebsiteMessage(conversation_id=conversation_id, role="assistant", content=grounded.answer,
                       sources_json=json.dumps([source.model_dump() for source in grounded.sources]),
                       input_tokens=input_tokens, output_tokens=output_tokens),
    ])
    session.commit()
    return WebsiteAnswer(answer=grounded.answer, found_in_documents=bool(grounded.sources),
                         sources=grounded.sources, conversation_id=conversation_id,
                         input_tokens=input_tokens, output_tokens=output_tokens, cache_hit=cache_hit)


def widget_messages(session: Session, website_id: str, visitor_id: str,
                    conversation_id: str) -> list[MessageResponse]:
    repository.visitor_conversation(session, website_id, visitor_id, conversation_id)
    messages = session.scalars(select(WebsiteMessage).where(WebsiteMessage.conversation_id == conversation_id)
                               .order_by(WebsiteMessage.id)).all()
    return [MessageResponse(role=item.role, content=item.content, created_at=item.created_at,
                            sources=[Source.model_validate(value) for value in json.loads(item.sources_json or "[]")])
            for item in messages]


def owner_conversations(session: Session, owner_id: str, website_id: str) -> list[WebsiteConversationSummary]:
    repository.owned_website(session, owner_id, website_id)
    rows = session.scalars(select(WebsiteConversation).where(WebsiteConversation.website_id == website_id)
                           .order_by(WebsiteConversation.created_at.desc()).limit(50)).all()
    return [WebsiteConversationSummary(id=row.id, created_at=row.created_at,
            message_count=session.scalar(select(func.count(WebsiteMessage.id)).where(
                WebsiteMessage.conversation_id == row.id)) or 0) for row in rows]


def owner_messages(session: Session, owner_id: str, website_id: str,
                   conversation_id: str) -> list[MessageResponse]:
    repository.owned_website(session, owner_id, website_id)
    conversation = session.scalar(select(WebsiteConversation).where(
        WebsiteConversation.id == conversation_id, WebsiteConversation.website_id == website_id))
    if conversation is None:
        raise HTTPException(404, "Website conversation not found")
    return widget_messages(session, website_id, conversation.visitor_id, conversation_id)
