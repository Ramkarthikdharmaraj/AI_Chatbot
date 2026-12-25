import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash

from .config import Settings


ACCESS_COOKIE = "lumio_access"
CSRF_COOKIE = "lumio_csrf"
_password_hash = PasswordHash.recommended()
_dummy_hash = _password_hash.hash("not-a-real-account-password")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, stored_hash: str | None) -> bool:
    return _password_hash.verify(password, stored_hash or _dummy_hash)


def issue_token(user_id: str, settings: Settings) -> tuple[str, str, str, datetime]:
    now = datetime.now(timezone.utc)
    csrf = secrets.token_urlsafe(32)
    jti = secrets.token_hex(16)
    expires_at = now + timedelta(minutes=settings.jwt_minutes)
    payload = {
        "sub": user_id, "iss": settings.jwt_issuer, "aud": settings.jwt_audience,
        "iat": now, "exp": expires_at,
        "jti": jti, "csrf": csrf,
    }
    return jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256"), csrf, jti, expires_at


def decode_token(token: str, settings: Settings) -> dict:
    claims = jwt.decode(
        token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"],
        issuer=settings.jwt_issuer, audience=settings.jwt_audience,
        options={"require": ["sub", "exp", "iat", "iss", "aud", "jti", "csrf"]},
    )
    if (not isinstance(claims.get("sub"), str) or not isinstance(claims.get("csrf"), str)
            or not isinstance(claims.get("jti"), str) or len(claims["jti"]) != 32):
        raise InvalidTokenError("Invalid claims")
    return claims


def valid_csrf(claims: dict, cookie: str | None, header: str | None) -> bool:
    return bool(cookie and header and hmac.compare_digest(cookie, header)
                and hmac.compare_digest(cookie, claims["csrf"]))


def set_auth_cookies(response, token: str, csrf: str, settings: Settings):
    lifetime = settings.jwt_minutes * 60
    response.set_cookie(ACCESS_COOKIE, token, max_age=lifetime, httponly=True,
                        secure=settings.auth_cookie_secure, samesite="lax", path="/")
    response.set_cookie(CSRF_COOKIE, csrf, max_age=lifetime, httponly=False,
                        secure=settings.auth_cookie_secure, samesite="lax", path="/")


def clear_auth_cookies(response):
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")

