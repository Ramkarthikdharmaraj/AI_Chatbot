from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from ..dependencies import get_current_user, get_db, get_user_store, limit_user_mutation, require_csrf
from ..models import User
from ..schemas.api import DocumentResponse
from ..services import documents as service


router = APIRouter(tags=["documents"])


@router.get("/documents", response_model=list[DocumentResponse])
def list_documents(user: User = Depends(get_current_user), session: Session = Depends(get_db)):
    return service.list_documents(session, user.id)


@router.post("/documents/upload", response_model=DocumentResponse, status_code=201,
             dependencies=[Depends(limit_user_mutation)])
async def upload_document(request: Request, file: UploadFile = File(...),
                          user: User = Depends(require_csrf), session: Session = Depends(get_db)):
    settings = request.app.state.settings
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "File exceeds the upload size limit")
    store = get_user_store(request, user.id, session)
    return service.upload_document(session, user.id, store, settings, file.filename or "", data)


@router.delete("/documents/{document_id}", status_code=204, dependencies=[Depends(limit_user_mutation)])
def delete_document(document_id: UUID, request: Request, user: User = Depends(require_csrf),
                    session: Session = Depends(get_db)):
    store = get_user_store(request, user.id, session)
    service.delete_document(session, user.id, store, str(document_id))

