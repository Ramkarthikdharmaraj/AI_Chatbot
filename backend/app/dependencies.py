from collections import defaultdict
import logging
from threading import Lock
from time import monotonic

from fastapi import Depends, Header, HTTPException, Request
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from .models import AuthSession, User
from .security import ACCESS_COOKIE, CSRF_COOKIE, decode_token, valid_csrf


logger = logging.getLogger(__name__)


class RateLimiter:
    def __init__(self):
        self.events = defaultdict(list)
        self.lock = Lock()

    def check(self, key: str, max_requests: int):
        now = monotonic()
        with self.lock:
            active = [item for item in self.events[key] if now - item < 60]
            if len(active) >= max_requests:
                raise HTTPException(429, "Too many requests. Please try again shortly.")
            active.append(now)
            self.events[key] = active


def get_db(request: Request):
    with request.app.state.session_factory() as session:
        yield session


def get_user_store(request: Request, owner_id: str, session: Session):
    try:
        return request.app.state.indexes.get(owner_id, session)
    except Exception as exc:
        logger.exception("Document index initialization failed owner=%s", owner_id)
        raise HTTPException(503, "Document search index is unavailable") from exc


def get_current_user(request: Request, session: Session = Depends(get_db)) -> User:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise HTTPException(401, "Authentication required")
    try:
        claims = decode_token(token, request.app.state.settings)
    except InvalidTokenError as exc:
        raise HTTPException(401, "Session expired or invalid") from exc
    user = session.get(User, claims["sub"])
    if user is None:
        raise HTTPException(401, "Session expired or invalid")
    active_session = session.get(AuthSession, claims["jti"])
    if active_session is None or active_session.user_id != user.id or active_session.revoked_at is not None:
        raise HTTPException(401, "Session expired or invalid")
    request.state.claims = claims
    return user


def require_csrf(request: Request, user: User = Depends(get_current_user),
                 csrf_header: str | None = Header(default=None, alias="X-CSRF-Token")) -> User:
    if not valid_csrf(request.state.claims, request.cookies.get(CSRF_COOKIE), csrf_header):
        raise HTTPException(403, "CSRF validation failed")
    return user


def limit_auth(request: Request):
    ip = request.client.host if request.client else "local"
    request.app.state.rate_limiter.check(f"auth:{ip}", 10)


def limit_user_mutation(request: Request, user: User = Depends(require_csrf)):
    request.app.state.rate_limiter.check(f"write:{user.id}", 60)

