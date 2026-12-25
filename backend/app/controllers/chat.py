from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..dependencies import get_current_user, get_db, get_user_store, limit_user_mutation, require_csrf
from ..models import User
from ..schemas.api import (AskRequest, AskResponse, MessageResponse, RenameSessionRequest,
                           SessionSummary, SharedUser, ShareSessionRequest)
from ..services import chat as service


router = APIRouter(tags=["chat"])


@router.get("/sessions", response_model=list[SessionSummary])
def list_sessions(user: User = Depends(get_current_user), session: Session = Depends(get_db)):
    return service.list_sessions(session, user.id)


@router.get("/sessions/{session_id}/messages", response_model=list[MessageResponse])
def get_messages(session_id: UUID, user: User = Depends(get_current_user), session: Session = Depends(get_db)):
    return service.get_messages(session, user.id, str(session_id))


@router.get("/sessions/{session_id}", response_model=SessionSummary)
def get_session(session_id: UUID, user: User = Depends(get_current_user), session: Session = Depends(get_db)):
    return service.get_session(session, user.id, str(session_id))


@router.patch("/sessions/{session_id}", response_model=SessionSummary,
              dependencies=[Depends(limit_user_mutation)])
def rename_session(session_id: UUID, payload: RenameSessionRequest,
                   user: User = Depends(require_csrf), session: Session = Depends(get_db)):
    return service.rename_session(session, user.id, str(session_id), payload.title)


@router.delete("/sessions/{session_id}", status_code=204,
               dependencies=[Depends(limit_user_mutation)])
def delete_session(session_id: UUID, user: User = Depends(require_csrf), session: Session = Depends(get_db)):
    service.delete_session(session, user.id, str(session_id))


@router.get("/sessions/{session_id}/shares", response_model=list[SharedUser])
def list_shares(session_id: UUID, user: User = Depends(get_current_user), session: Session = Depends(get_db)):
    return service.list_shares(session, user.id, str(session_id))


@router.post("/sessions/{session_id}/shares", response_model=SharedUser, status_code=201,
             dependencies=[Depends(limit_user_mutation)])
def share_session(session_id: UUID, payload: ShareSessionRequest,
                  user: User = Depends(require_csrf), session: Session = Depends(get_db)):
    return service.share_session(session, user.id, str(session_id), payload.email)


@router.delete("/sessions/{session_id}/shares/{viewer_id}", status_code=204,
               dependencies=[Depends(limit_user_mutation)])
def revoke_share(session_id: UUID, viewer_id: UUID, user: User = Depends(require_csrf),
                 session: Session = Depends(get_db)):
    service.revoke_share(session, user.id, str(session_id), str(viewer_id))


@router.post("/ask", response_model=AskResponse, dependencies=[Depends(limit_user_mutation)])
def ask(payload: AskRequest, request: Request, user: User = Depends(require_csrf),
        session: Session = Depends(get_db)):
    if payload.session_id:
        service.owned_session(session, user.id, str(payload.session_id))
    store = get_user_store(request, user.id, session)
    return service.ask(session, user.id, store, request.app.state.provider,
                       request.app.state.settings, payload)

