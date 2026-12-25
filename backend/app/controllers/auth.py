from uuid import uuid4
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..dependencies import get_current_user, get_db, limit_auth, require_csrf
from ..models import AuthSession, User
from ..schemas.api import LoginRequest, RegisterRequest, UserResponse
from ..security import clear_auth_cookies, hash_password, issue_token, set_auth_cookies, verify_password


router = APIRouter(prefix="/auth", tags=["auth"])


def start_session(session: Session, user: User, response: Response, request: Request):
    settings = request.app.state.settings
    token, csrf, jti, expires_at = issue_token(user.id, settings)
    session.add(AuthSession(id=jti, user_id=user.id, expires_at=expires_at))
    session.commit()
    set_auth_cookies(response, token, csrf, settings)


@router.post("/register", response_model=UserResponse, status_code=201, dependencies=[Depends(limit_auth)])
def register(payload: RegisterRequest, request: Request, response: Response, session: Session = Depends(get_db)):
    if not request.app.state.settings.allow_registration:
        raise HTTPException(403, "Registration is disabled")
    if session.scalar(select(User.id).where(func.lower(User.email) == payload.email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(id=str(uuid4()), email=payload.email, display_name=payload.display_name,
                password_hash=hash_password(payload.password))
    session.add(user)
    try:
        session.flush()
        start_session(session, user, response, request)
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, "An account with this email already exists") from exc
    return user


@router.post("/login", response_model=UserResponse, dependencies=[Depends(limit_auth)])
def login(payload: LoginRequest, request: Request, response: Response, session: Session = Depends(get_db)):
    user = session.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if not verify_password(payload.password, user.password_hash if user else None) or user is None:
        raise HTTPException(401, "Invalid email or password")
    start_session(session, user, response, request)
    return user


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, user: User = Depends(require_csrf),
           session: Session = Depends(get_db)):
    active_session = session.get(AuthSession, request.state.claims["jti"])
    active_session.revoked_at = datetime.now(timezone.utc)
    session.commit()
    clear_auth_cookies(response)

