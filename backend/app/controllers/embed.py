"""Public bootstrap and signed, website-scoped visitor chat endpoints."""

import json
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from ..dependencies import get_db, get_user_store
from ..models import WebsiteIntegration
from ..repositories import websites as repository
from ..schemas.api import MessageResponse
from ..schemas.website import (WebsiteAnswer, WebsiteAskRequest, WebsiteBootstrap,
                               WebsitePublicConfig, normalize_origin)
from ..security import (decode_widget_token, issue_widget_token, verify_website_secret)
from ..services import websites as service


router = APIRouter(prefix="/public", tags=["embedded chat"])


def public_config(website: WebsiteIntegration) -> WebsitePublicConfig:
    return WebsitePublicConfig(id=website.id, name=website.name, logo_url=website.logo_url,
                               primary_color=website.primary_color,
                               welcome_message=website.welcome_message, position=website.position)


def visitor_identity(request: Request, session: Session = Depends(get_db),
                     authorization: str | None = Header(default=None)) -> tuple[WebsiteIntegration, str]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Website session token required")
    try:
        claims = decode_widget_token(authorization[7:], request.app.state.settings)
    except InvalidTokenError as exc:
        raise HTTPException(401, "Website session expired or invalid") from exc
    website = repository.active_website(session, claims["website_id"])
    if website.token_version != claims["version"]:
        raise HTTPException(401, "Website session expired or invalid")
    return website, claims["sub"]


@router.get("/integrations/{website_id}/bootstrap", response_model=WebsiteBootstrap)
def bootstrap(website_id: UUID, request: Request, response: Response,
              origin: str | None = Header(default=None), session: Session = Depends(get_db)):
    website = repository.active_website(session, str(website_id))
    try:
        authorized = origin is not None and normalize_origin(origin) in json.loads(website.allowed_origins_json)
    except ValueError:
        authorized = False
    if not authorized:
        raise HTTPException(403, "Website origin is not authorized")
    ip = request.client.host if request.client else "local"
    request.app.state.rate_limiter.check(f"embed-bootstrap:{website.id}:{ip}", 30)
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Vary"] = "Origin"
    visitor_id = str(uuid4())
    token = issue_widget_token(website.id, visitor_id, website.token_version, request.app.state.settings)
    return WebsiteBootstrap(token=token, website=public_config(website))


@router.post("/integrations/{website_id}/server-token", response_model=WebsiteBootstrap)
def server_token(website_id: UUID, request: Request, session: Session = Depends(get_db),
                 authorization: str | None = Header(default=None)):
    website = repository.active_website(session, str(website_id))
    if not authorization or not authorization.startswith("Bearer ") or not verify_website_secret(
            authorization[7:], website.secret_hash):
        raise HTTPException(401, "Invalid website API key")
    ip = request.client.host if request.client else "local"
    request.app.state.rate_limiter.check(f"embed-server:{website.id}:{ip}", 30)
    token = issue_widget_token(website.id, str(uuid4()), website.token_version, request.app.state.settings)
    return WebsiteBootstrap(token=token, website=public_config(website))


@router.post("/chat/ask", response_model=WebsiteAnswer)
def ask(payload: WebsiteAskRequest, request: Request,
        identity: tuple[WebsiteIntegration, str] = Depends(visitor_identity),
        session: Session = Depends(get_db)):
    website, visitor_id = identity
    ip = request.client.host if request.client else "local"
    request.app.state.rate_limiter.check(f"embed-ask:{website.id}:{visitor_id}", 20)
    request.app.state.rate_limiter.check(f"embed-ask-ip:{website.id}:{ip}", 60)
    request.app.state.rate_limiter.check(f"embed-ask-site:{website.id}", 120)
    store = get_user_store(request, website.owner_id, session)
    return service.ask_widget(session, website, visitor_id, payload, store,
                              request.app.state.provider, request.app.state.settings,
                              request.app.state.website_answer_cache)


@router.get("/chat/conversations/{conversation_id}/messages", response_model=list[MessageResponse])
def messages(conversation_id: UUID, identity: tuple[WebsiteIntegration, str] = Depends(visitor_identity),
             session: Session = Depends(get_db)):
    website, visitor_id = identity
    return service.widget_messages(session, website.id, visitor_id, str(conversation_id))
