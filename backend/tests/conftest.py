import os
import re

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("GEMINI_API_KEY", "test-only")
os.environ.setdefault("JWT_SECRET", "t" * 48)
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.config import Settings
from app.main import create_app
from app.services.gemini import GroundedAnswer


PASSWORD = "StrongPassword42!"


class FakeGemini:
    def embed(self, texts):
        def one(value):
            lower = value.lower()
            return [float("alpha" in lower), float("beta" in lower), float("gamma" in lower)]
        return [one(value) for value in texts]

    def answer(self, question, context):
        ids = [int(value) for value in re.findall(r"\[(\d+)\]", context)]
        return GroundedAnswer(answer="According to the cited excerpt.", supported=True, chunk_ids=ids)


@pytest.fixture
def app_factory(tmp_path):
    def make(provider=None):
        settings = Settings(gemini_api_key="test-only", jwt_secret="t" * 48,
                            database_url=f"sqlite:///{tmp_path / 'test.sqlite3'}",
                            upload_dir=tmp_path / "uploads", vector_store_dir=tmp_path / "vectors")
        return create_app(settings, provider or FakeGemini())
    return make


def register(client: TestClient, email="alice@example.com", name="Alice"):
    response = client.post("/auth/register", json={"email": email, "display_name": name, "password": PASSWORD})
    assert response.status_code == 201, response.text
    return response.json()


def csrf(client: TestClient):
    return {"X-CSRF-Token": client.cookies.get("lumio_csrf") or ""}
