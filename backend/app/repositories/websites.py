from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Document, WebsiteConversation, WebsiteDocument, WebsiteIntegration


def owned_website(session: Session, owner_id: str, website_id: str) -> WebsiteIntegration:
    website = session.scalar(select(WebsiteIntegration).where(
        WebsiteIntegration.id == website_id, WebsiteIntegration.owner_id == owner_id))
    if website is None:
        raise HTTPException(404, "Website integration not found")
    return website


def active_website(session: Session, website_id: str) -> WebsiteIntegration:
    website = session.scalar(select(WebsiteIntegration).where(
        WebsiteIntegration.id == website_id, WebsiteIntegration.active.is_(True)))
    if website is None:
        raise HTTPException(404, "Website integration not found")
    return website


def assigned_document_ids(session: Session, website: WebsiteIntegration) -> set[str]:
    """Resolve current access at query time so new owner uploads need no copied assignments."""
    if website.document_access_mode == "all_owner":
        query = select(Document.id).where(
            Document.owner_id == website.owner_id, Document.processing_status == "completed")
    else:
        query = select(Document.id).join(WebsiteDocument, WebsiteDocument.document_id == Document.id).where(
            WebsiteDocument.website_id == website.id, Document.owner_id == website.owner_id,
            Document.processing_status == "completed")
    return set(session.scalars(query))


def visitor_conversation(session: Session, website_id: str, visitor_id: str,
                         conversation_id: str) -> WebsiteConversation:
    conversation = session.scalar(select(WebsiteConversation).where(
        WebsiteConversation.id == conversation_id, WebsiteConversation.website_id == website_id,
        WebsiteConversation.visitor_id == visitor_id))
    if conversation is None:
        raise HTTPException(404, "Website conversation not found")
    return conversation
