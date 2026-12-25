from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    jwt_secret: SecretStr = SecretStr("")
    jwt_issuer: str = "lumio-docs"
    jwt_audience: str = "lumio-users"
    jwt_minutes: int = Field(default=60, ge=5, le=1440)
    auth_cookie_secure: bool = False
    allow_registration: bool = True
    database_url: SecretStr
    cors_origins: str = "http://localhost:3000,http://localhost:3001"
    upload_dir: Path = Path("./uploads")
    vector_store_dir: Path = Path("./vector_store")
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    chunk_size: int = Field(default=1200, ge=200)
    chunk_overlap: int = Field(default=150, ge=0)
    top_k: int = Field(default=5, ge=1, le=20)
    min_relevance: float = Field(default=0.35, ge=0, le=1)

    @model_validator(mode="after")
    def check(self):
        if not self.gemini_api_key.get_secret_value().strip():
            raise ValueError("GEMINI_API_KEY is required")
        if len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters")
        if not self.gemini_model.strip() or not self.gemini_embedding_model.strip():
            raise ValueError("Gemini chat and embedding models are required")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be less than CHUNK_SIZE")
        database_scheme = urlsplit(self.database_url.get_secret_value()).scheme
        if database_scheme not in {"postgresql+psycopg", "sqlite"}:
            raise ValueError("DATABASE_URL must use postgresql+psycopg (SQLite is supported for tests)")
        origins = [value.strip() for value in self.cors_origins.split(",")]
        if not origins:
            raise ValueError("CORS_ORIGINS must list explicit HTTP origins")
        for origin in origins:
            parsed = urlsplit(origin)
            if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                    or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment
                    or not parsed.port and origin.endswith(":")):
                raise ValueError("CORS_ORIGINS must contain origins without paths or credentials")
            if parsed.hostname not in {"localhost", "127.0.0.1"}:
                if parsed.scheme != "https" or not self.auth_cookie_secure:
                    raise ValueError("Non-local origins require HTTPS and AUTH_COOKIE_SECURE=true")
        return self

    @property
    def embedding_fingerprint(self) -> str:
        return f"gemini:{self.gemini_embedding_model}"

