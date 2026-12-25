from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.db import Base
from app.models import AuthSession, User, Document, DocumentChunk, ChatSession, ChatMessage, ChatHistory


def test_owner_relationships_and_postgresql_schema_compile():
    assert set(Base.metadata.tables) == {"users", "user_sessions", "uploaded_files", "document_chunks",
                                          "conversations", "messages", "chat_history"}
    assert next(iter(AuthSession.__table__.c.user_id.foreign_keys)).target_fullname == "users.id"
    assert next(iter(Document.__table__.c.owner_id.foreign_keys)).target_fullname == "users.id"
    assert next(iter(ChatSession.__table__.c.owner_id.foreign_keys)).target_fullname == "users.id"
    assert next(iter(DocumentChunk.__table__.c.document_id.foreign_keys)).target_fullname == "uploaded_files.id"
    assert next(iter(ChatMessage.__table__.c.session_id.foreign_keys)).target_fullname == "conversations.id"
    assert {constraint.name for constraint in ChatHistory.__table__.constraints} >= {
        "fk_history_owned_conversation", "fk_history_question", "fk_history_answer"}
    for table in Base.metadata.tables.values():
        assert "CREATE TABLE" in str(CreateTable(table).compile(dialect=postgresql.dialect()))
