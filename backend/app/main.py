"""Application composition: controllers, services, models, validation, and security."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import Settings
from .controllers import analytics, auth, chat, documents, embed, health, integrations
from .db import Base, make_session_factory
from .dependencies import RateLimiter
from . import models  # noqa: F401 - registers SQLAlchemy metadata
from .integrations.gemini import GeminiProvider, Provider
from .services.vector_store import IndexRegistry
from .services.websites import WebsiteAnswerCache


logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, provider: Provider | None = None) -> FastAPI:
    settings = settings or Settings()
    provider = provider or GeminiProvider(settings)
    engine, session_factory = make_session_factory(settings.database_url.get_secret_value())
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.vector_store_dir.mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if engine.dialect.name == "sqlite":
            Base.metadata.create_all(engine)
        else:
            inspector = inspect(engine)
            required = set(Base.metadata.tables) | {"alembic_version"}
            missing = required - set(inspector.get_table_names())
            if missing:
                raise RuntimeError("Database migration required. Run: cd backend && ../.venv/bin/alembic upgrade head")
            scripts = ScriptDirectory(str(Path(__file__).resolve().parents[1] / "alembic"))
            with engine.connect() as connection:
                revision = MigrationContext.configure(connection).get_current_revision()
            if revision != scripts.get_current_head():
                raise RuntimeError("Database migration is behind. Run: cd backend && ../.venv/bin/alembic upgrade head")
        yield
        engine.dispose()

    app = FastAPI(title="Lumio document assistant", lifespan=lifespan)
    app.state.settings = settings
    app.state.provider = provider
    app.state.session_factory = session_factory
    app.state.indexes = IndexRegistry(settings.vector_store_dir, settings.embedding_fingerprint, provider)
    app.state.website_answer_cache = WebsiteAnswerCache()
    app.state.rate_limiter = RateLimiter()

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        request_id = str(uuid4())
        request.state.request_id = request_id
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled request failure id=%s method=%s path=%s",
                             request_id, request.method, request.url.path)
            response = JSONResponse(status_code=500, content={"error": {
                "code": "internal_error", "message": "An internal error occurred", "request_id": request_id}})
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response

    # Keep CORS outermost so handled server failures also carry the allowed origin.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[value.strip() for value in settings.cors_origins.split(",")],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token", "Authorization"],
    )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        code = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found",
                409: "conflict", 413: "file_too_large", 429: "rate_limited",
                502: "bad_gateway", 503: "service_unavailable"}.get(
                    exc.status_code, "request_failed")
        return JSONResponse(status_code=exc.status_code, content={"error": {
            "code": code, "message": str(exc.detail), "request_id": request.state.request_id}})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        fields = [{"field": ".".join(str(part) for part in item["loc"]), "message": item["msg"]}
                  for item in exc.errors()]
        return JSONResponse(status_code=422, content={"error": {
            "code": "validation_error", "message": "Please correct the highlighted fields",
            "fields": fields, "request_id": request.state.request_id}})

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.exception("Database request failure id=%s", request.state.request_id, exc_info=exc)
        return JSONResponse(status_code=503, content={"error": {
            "code": "service_unavailable", "message": "Database is temporarily unavailable",
            "request_id": request.state.request_id}})

    for router in (health.router, auth.router, documents.router, chat.router,
                   analytics.router, integrations.router, embed.router):
        app.include_router(router)
    return app


app = create_app()
