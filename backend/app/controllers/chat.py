from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..dependencies import get_current_user, get_db, get_user_store, limit_user_mutation, require_csrf
from ..models import User
from ..schemas.api import AskRequest, AskResponse, MessageResponse, SessionSummary
from ..services import chat as service


router = APIRouter(tags=["chat"])


@router.get("/sessions", response_model=list[SessionSummary])
def list_sessions(user: User = Depends(get_current_user), session: Session = Depends(get_db)):
    return service.list_sessions(session, user.id)


@router.get("/sessions/{session_id}/messages", response_model=list[MessageResponse])
def get_messages(session_id: UUID, user: User = Depends(get_current_user), session: Session = Depends(get_db)):
    return service.get_messages(session, user.id, str(session_id))


@router.post("/ask", response_model=AskResponse, dependencies=[Depends(limit_user_mutation)])
def ask(payload: AskRequest, request: Request, user: User = Depends(require_csrf),
        session: Session = Depends(get_db)):
    store = get_user_store(request, user.id, session)
    return service.ask(session, user.id, store, request.app.state.provider,
                       request.app.state.settings, payload)

