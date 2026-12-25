from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..dependencies import get_current_user, get_db, limit_user_mutation, require_csrf
from ..models import User
from ..schemas.api import MessageResponse
from ..schemas.website import (WebsiteConfigInput, WebsiteConversationSummary, WebsiteCreated,
                               WebsiteDocumentsRequest, WebsiteResponse)
from ..services import websites as service


router = APIRouter(prefix="/integrations", tags=["website integrations"])


@router.get("", response_model=list[WebsiteResponse])
def list_integrations(user: User = Depends(get_current_user), session: Session = Depends(get_db)):
    return service.list_websites(session, user.id)


@router.post("", response_model=WebsiteCreated, status_code=201,
             dependencies=[Depends(limit_user_mutation)])
def create_integration(payload: WebsiteConfigInput, user: User = Depends(require_csrf),
                       session: Session = Depends(get_db)):
    website, secret = service.create_website(session, user.id, payload)
    return WebsiteCreated(**website.model_dump(), api_key=secret)


@router.get("/{website_id}", response_model=WebsiteResponse)
def get_integration(website_id: UUID, user: User = Depends(get_current_user),
                    session: Session = Depends(get_db)):
    return service.get_website(session, user.id, str(website_id))


@router.put("/{website_id}", response_model=WebsiteResponse,
            dependencies=[Depends(limit_user_mutation)])
def update_integration(website_id: UUID, payload: WebsiteConfigInput,
                       user: User = Depends(require_csrf), session: Session = Depends(get_db)):
    return service.update_website(session, user.id, str(website_id), payload)


@router.put("/{website_id}/documents", response_model=WebsiteResponse,
            dependencies=[Depends(limit_user_mutation)])
def assign_documents(website_id: UUID, payload: WebsiteDocumentsRequest,
                     user: User = Depends(require_csrf), session: Session = Depends(get_db)):
    return service.set_website_documents(session, user.id, str(website_id),
                                         {str(value) for value in payload.document_ids})


@router.delete("/{website_id}", status_code=204, dependencies=[Depends(limit_user_mutation)])
def revoke_integration(website_id: UUID, user: User = Depends(require_csrf),
                       session: Session = Depends(get_db)):
    service.revoke_website(session, user.id, str(website_id))


@router.post("/{website_id}/rotate-key", dependencies=[Depends(limit_user_mutation)])
def rotate_key(website_id: UUID, user: User = Depends(require_csrf),
               session: Session = Depends(get_db)):
    return {"api_key": service.rotate_secret(session, user.id, str(website_id))}


@router.get("/{website_id}/conversations", response_model=list[WebsiteConversationSummary])
def list_conversations(website_id: UUID, user: User = Depends(get_current_user),
                       session: Session = Depends(get_db)):
    return service.owner_conversations(session, user.id, str(website_id))


@router.get("/{website_id}/conversations/{conversation_id}/messages", response_model=list[MessageResponse])
def get_conversation_messages(website_id: UUID, conversation_id: UUID,
                              user: User = Depends(get_current_user), session: Session = Depends(get_db)):
    return service.owner_messages(session, user.id, str(website_id), str(conversation_id))
