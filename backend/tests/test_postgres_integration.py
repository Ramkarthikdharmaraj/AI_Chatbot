"""Optional live PostgreSQL check: RUN_POSTGRES_INTEGRATION=1 pytest tests/test_postgres_integration.py."""

import os
from pathlib import Path
from uuid import uuid4

import pytest
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.config import Settings
from app.main import create_app
from app.models import ChatHistory, User
from conftest import FakeGemini, PASSWORD, csrf


def test_postgres_auth_upload_chat_history_and_isolation(tmp_path):
    if os.getenv("RUN_POSTGRES_INTEGRATION") != "1":
        pytest.skip("Enable with RUN_POSTGRES_INTEGRATION=1")
    env = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
    settings = Settings(gemini_api_key="test-only", jwt_secret="t" * 48,
                        database_url=env["DATABASE_URL"], upload_dir=tmp_path / "uploads",
                        vector_store_dir=tmp_path / "vectors")
    app = create_app(settings, FakeGemini())
    alice_id = bob_id = None
    suffix = uuid4().hex[:12]
    try:
        with TestClient(app) as alice, TestClient(app) as bob:
            first = alice.post("/auth/register", json={"email": f"alice-{suffix}@example.com",
                "display_name": "Alice", "password": PASSWORD})
            second = bob.post("/auth/register", json={"email": f"bob-{suffix}@example.com",
                "display_name": "Bob", "password": PASSWORD})
            assert first.status_code == second.status_code == 201
            alice_id, bob_id = first.json()["id"], second.json()["id"]
            uploaded = alice.post("/documents/upload", files={"file": ("private.txt", b"1 Alpha\nalpha details")},
                                  headers=csrf(alice))
            assert uploaded.status_code == 201, uploaded.text
            document_id = uploaded.json()["id"]
            assert bob.get("/documents").json() == []
            assert bob.delete(f"/documents/{document_id}", headers=csrf(bob)).status_code == 404
            answer = alice.post("/ask", json={"question": "alpha?"}, headers=csrf(alice))
            assert answer.status_code == 200 and answer.json()["found_in_documents"]
            assert bob.get(f"/sessions/{answer.json()['session_id']}/messages").status_code == 404
            with app.state.session_factory() as session:
                turn = session.scalar(select(ChatHistory).where(ChatHistory.owner_id == alice_id))
                assert turn.conversation_id == answer.json()["session_id"]
            assert alice.delete(f"/documents/{document_id}", headers=csrf(alice)).status_code == 204
    finally:
        if alice_id or bob_id:
            with app.state.session_factory() as session:
                session.execute(delete(User).where(User.id.in_([value for value in (alice_id, bob_id) if value])))
                session.commit()
