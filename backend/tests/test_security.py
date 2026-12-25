import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.config import Settings
from app.dependencies import get_db
from conftest import csrf, register


def test_cors_config_rejects_wildcards_paths_and_insecure_remote_origins():
    base = {"gemini_api_key": "test-only", "jwt_secret": "t" * 48,
            "database_url": "sqlite://"}
    for origin in ("*", "http://localhost:3000/path", "http://localhost:3000@evil.example",
                   "http://remote.example", "https://remote.example"):
        with pytest.raises(ValidationError):
            Settings(**base, cors_origins=origin)
    assert Settings(**base, cors_origins="https://remote.example", auth_cookie_secure=True)


def test_database_configuration_accepts_postgres_and_masks_password():
    base = {"gemini_api_key": "test-only", "jwt_secret": "t" * 48}
    settings = Settings(**base, database_url="postgresql+psycopg://user:private-password@127.0.0.1/ai_chatbot")
    assert "private-password" not in repr(settings)
    with pytest.raises(ValidationError):
        Settings(**base, database_url="mysql+pymysql://user:private-password@localhost/old")


def test_mutations_require_login_and_csrf_before_rate_limiting(app_factory):
    app = app_factory()
    with TestClient(app) as client:
        for _ in range(65):
            assert client.post("/ask", json={"question": "alpha?"}).status_code == 401
        register(client)
        assert client.post("/auth/logout").status_code == 403
        assert client.post("/documents/upload", files={"file": ("a.txt", b"alpha")}).status_code == 403
        assert client.post("/ask", json={"question": "alpha?"}, headers=csrf(client)).status_code == 200


def test_cross_user_analytics_and_document_delete_are_not_exposed(app_factory):
    app = app_factory()
    with TestClient(app) as first, TestClient(app) as second:
        register(first)
        register(second, "other@example.com", "Other")
        document = first.post("/documents/upload", files={"file": ("private.txt", b"alpha private")},
                              headers=csrf(first)).json()
        assert second.get("/analytics").json()["summary"]["documents"] == 0
        response = second.delete(f"/documents/{document['id']}", headers=csrf(second))
        assert response.status_code == 404
        assert [item["id"] for item in first.get("/documents").json()] == [document["id"]]


def test_login_attempts_are_rate_limited(app_factory):
    with TestClient(app_factory()) as client:
        for _ in range(10):
            assert client.post("/auth/login", json={"email": "nobody@example.com", "password": "wrong"}).status_code == 401
        limited = client.post("/auth/login", json={"email": "nobody@example.com", "password": "wrong"})
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "rate_limited"


def test_database_failure_returns_safe_503_with_cors(app_factory):
    app = app_factory()
    def broken_db():
        raise OperationalError("SELECT 1", {}, Exception("private database detail"))
    app.dependency_overrides[get_db] = broken_db
    with TestClient(app) as client:
        response = client.get("/health", headers={"Origin": "http://localhost:3000"})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "service_unavailable"
        assert "private database detail" not in response.text
        assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
