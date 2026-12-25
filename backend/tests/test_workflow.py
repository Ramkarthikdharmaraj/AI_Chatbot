import io
from datetime import datetime, timedelta, timezone

import jwt
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import ChatHistory, User
from app.models import Document
from app.services.documents import reindex_documents
from app.services.gemini import GroundedAnswer
from app.services.vector_store import IndexRegistry
from conftest import FakeGemini, PASSWORD, csrf, register


def test_auth_login_logout_jwt_and_password_hash(app_factory, tmp_path):
    with TestClient(app_factory()) as client:
        assert client.get("/documents").status_code == 401
        user = register(client)
        assert "password" not in user and "hash" not in str(user)
        assert client.get("/auth/me").json()["id"] == user["id"]
        with Session(create_engine(f"sqlite:///{tmp_path / 'test.sqlite3'}")) as session:
            stored = session.scalar(select(User).where(User.id == user["id"]))
            assert stored.password_hash != PASSWORD and stored.password_hash.startswith("$argon2")
        original_token = client.cookies.get("lumio_access")
        assert client.post("/auth/logout", headers=csrf(client)).status_code == 204
        assert client.get("/auth/me").status_code == 401
        client.cookies.set("lumio_access", original_token)
        assert client.get("/auth/me").status_code == 401
        assert client.post("/auth/login", json={"email": "alice@example.com", "password": "wrong"}).status_code == 401
        assert client.post("/auth/login", json={"email": "alice@example.com", "password": PASSWORD}).status_code == 200
        client.cookies.set("lumio_access", "tampered.token.value")
        assert client.get("/auth/me").status_code == 401
        expired = jwt.encode({"sub": user["id"], "iss": "lumio-docs", "aud": "lumio-users",
                              "iat": datetime.now(timezone.utc) - timedelta(hours=2),
                              "exp": datetime.now(timezone.utc) - timedelta(hours=1),
                              "jti": "expired", "csrf": "expired"}, "t" * 48, algorithm="HS256")
        client.cookies.set("lumio_access", expired)
        assert client.get("/auth/me").status_code == 401


def test_validation_csrf_and_error_contract(app_factory):
    with TestClient(app_factory()) as client:
        assert client.get("/health").json() == {"status": "ok"}
        invalid = client.post("/auth/register", json={"email": "bad", "display_name": "!", "password": "short"})
        assert invalid.status_code == 422
        assert invalid.json()["error"]["code"] == "validation_error"
        assert "request_id" in invalid.json()["error"]
        register(client)
        assert client.post("/ask", json={"question": "alpha?"}).status_code == 403
        assert client.post("/ask", json={"question": "alpha?"}, headers={"X-CSRF-Token": "wrong"}).status_code == 403
        assert client.post("/ask", json={"question": "  "}, headers=csrf(client)).status_code == 422
        bad = client.post("/documents/upload", files={"file": ("bad.exe", b"abc")}, headers=csrf(client))
        assert bad.status_code == 400
        assert bad.json()["error"]["code"] == "bad_request"
        assert client.get("/sessions/not-a-uuid/messages").status_code == 422


def test_cors_allows_only_configured_origins(app_factory):
    with TestClient(app_factory()) as client:
        allowed = client.options("/ask", headers={"Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "X-CSRF-Token"})
        assert allowed.status_code == 200
        assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
        assert allowed.headers["access-control-allow-credentials"] == "true"
        blocked = client.options("/ask", headers={"Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST"})
        assert "access-control-allow-origin" not in blocked.headers


def test_user_isolation_across_documents_chat_analytics_and_vectors(app_factory):
    app = app_factory()
    with TestClient(app) as alice, TestClient(app) as bob:
        register(alice)
        register(bob, "bob@example.com", "Bob")
        first = alice.post("/documents/upload", files={"file": ("alpha.txt", b"1 Overview\nalpha protocol details")},
                           headers=csrf(alice)).json()
        second = bob.post("/documents/upload", files={"file": ("beta.txt", b"2 Details\nbeta service details")},
                          headers=csrf(bob)).json()
        assert [item["filename"] for item in alice.get("/documents").json()] == ["alpha.txt"]
        assert [item["filename"] for item in bob.get("/documents").json()] == ["beta.txt"]
        assert bob.delete(f"/documents/{first['id']}", headers=csrf(bob)).status_code == 404
        alice_reply = alice.post("/ask", json={"question": "alpha?"}, headers=csrf(alice)).json()
        assert [source["filename"] for source in alice_reply["sources"]] == ["alpha.txt"]
        assert bob.post("/ask", json={"question": "alpha?"}, headers=csrf(bob)).json()["sources"] == []
        assert bob.get(f"/sessions/{alice_reply['session_id']}/messages").status_code == 404
        assert bob.post("/ask", json={"question": "beta?", "session_id": alice_reply["session_id"]},
                        headers=csrf(bob)).status_code == 404
        assert alice.get("/analytics").json()["summary"]["documents"] == 1
        assert bob.get("/analytics").json()["documents"][0]["id"] == second["id"]
        assert alice.get("/sessions").json()[0]["id"] == alice_reply["session_id"]
        assert bob.get("/sessions").json()[0]["id"] != alice_reply["session_id"]
        history = alice.get(f"/sessions/{alice_reply['session_id']}/messages").json()
        assert "alpha protocol details" in history[1]["sources"][0]["excerpt"]
        with app.state.session_factory() as session:
            turn = session.scalar(select(ChatHistory).where(ChatHistory.owner_id ==
                         alice.get("/auth/me").json()["id"]))
            assert turn.conversation_id == alice_reply["session_id"]
            assert turn.question_message_id != turn.answer_message_id
        assert alice.delete(f"/documents/{first['id']}", headers=csrf(alice)).status_code == 204
        assert alice.get("/documents").json() == []
        assert alice.post("/ask", json={"question": "alpha?"}, headers=csrf(alice)).json()["sources"] == []
        assert bob.post("/ask", json={"question": "beta?"}, headers=csrf(bob)).json()["sources"][0]["filename"] == "beta.txt"


def test_pdf_and_docx_citations_and_restart(app_factory):
    app = app_factory()
    writer = PdfWriter()
    for heading, body in [("1. Overview", "alpha protocol starts here"),
                          ("2. Lifecycle", "beta requests are validated here")]:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        bold = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica-Bold")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):
            DictionaryObject({NameObject("/F1"): writer._add_object(font),
                              NameObject("/F2"): writer._add_object(bold)})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F2 12 Tf 72 720 Td ({heading}) Tj 0 -20 Td /F1 12 Tf ({body}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    pdf = io.BytesIO(); writer.write(pdf)
    doc = DocxDocument(); doc.add_heading("3 Architecture", level=1); doc.add_paragraph("gamma components connect")
    docx = io.BytesIO(); doc.save(docx)
    with TestClient(app) as client:
        register(client)
        client.post("/documents/upload", files={"file": ("guide.pdf", pdf.getvalue())}, headers=csrf(client))
        client.post("/documents/upload", files={"file": ("architecture.docx", docx.getvalue())}, headers=csrf(client))
        result = client.post("/ask", json={"question": "beta?"}, headers=csrf(client)).json()
        assert result["sources"][0]["page_number"] == 2
        assert result["sources"][0]["section"] == "2. Lifecycle"
        result = client.post("/ask", json={"question": "gamma?"}, headers=csrf(client)).json()
        assert result["sources"][0]["filename"] == "architecture.docx"
        combined = client.post("/ask", json={"question": "beta gamma?"}, headers=csrf(client)).json()
        assert {source["filename"] for source in combined["sources"]} == {"guide.pdf", "architecture.docx"}
    with TestClient(app) as client:
        client.post("/auth/login", json={"email": "alice@example.com", "password": PASSWORD})
        assert client.post("/ask", json={"question": "gamma?"}, headers=csrf(client)).json()["found_in_documents"]


def test_gemini_failure_rolls_back_upload_and_hides_details(app_factory):
    class FailingGemini(FakeGemini):
        def embed(self, texts):
            raise RuntimeError("secret provider failure")
    with TestClient(app_factory(FailingGemini())) as client:
        register(client)
        response = client.post("/documents/upload", files={"file": ("alpha.txt", b"alpha content")},
                               headers={**csrf(client), "Origin": "http://localhost:3000"})
        assert response.status_code == 503
        assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
        assert "secret provider failure" not in response.text
        assert client.get("/documents").json() == []


def test_reindex_replaces_persisted_chunks_and_refreshes_cached_store(app_factory):
    app = app_factory()
    with TestClient(app) as client:
        user = register(client)
        uploaded = client.post("/documents/upload", files={"file": ("guide.txt", b"alpha protocol")},
                               headers=csrf(client)).json()
        with app.state.session_factory() as session:
            document = session.get(Document, uploaded["id"])
            from pathlib import Path
            Path(document.file_path).write_bytes(b"beta procedure")
            stale_registry = IndexRegistry(app.state.settings.vector_store_dir,
                                           app.state.settings.embedding_fingerprint, app.state.provider)
            stale_registry.get(user["id"], session)
            reindex_documents(session, user["id"], app.state.indexes.get(user["id"], session),
                              app.state.settings)
            assert stale_registry.get(user["id"], session).search("beta", 1)
        reply = client.post("/ask", json={"question": "beta?"}, headers=csrf(client)).json()
        assert reply["found_in_documents"]
        assert "beta procedure" in reply["sources"][0]["excerpt"]


def test_invalid_gemini_citations_are_provider_error_not_unavailable(app_factory):
    class InvalidCitationGemini(FakeGemini):
        def answer(self, question, context):
            return GroundedAnswer(answer="Unverified", supported=True, chunk_ids=[999999])

    with TestClient(app_factory(InvalidCitationGemini())) as client:
        register(client)
        client.post("/documents/upload", files={"file": ("guide.txt", b"alpha protocol")},
                    headers=csrf(client))
        response = client.post("/ask", json={"question": "alpha?"}, headers=csrf(client))
        assert response.status_code == 502
        assert response.json()["error"]["message"] == "AI answer could not be verified against retrieved sources"


def test_failed_index_recovery_returns_service_error(app_factory):
    app = app_factory()
    with TestClient(app) as client:
        user = register(client)
        client.post("/documents/upload", files={"file": ("guide.txt", b"alpha protocol")},
                    headers=csrf(client))
    from pathlib import Path
    (app.state.settings.vector_store_dir / user["id"] / "chunks.faiss").unlink()

    class FailingGemini(FakeGemini):
        def embed(self, texts):
            raise RuntimeError("provider unavailable")

    with TestClient(app_factory(FailingGemini())) as client:
        assert client.post("/auth/login", json={"email": "alice@example.com", "password": PASSWORD}).status_code == 200
        response = client.post("/ask", json={"question": "alpha?"}, headers=csrf(client))
        assert response.status_code == 503
        assert response.json()["error"]["message"] == "Document search index is unavailable"
