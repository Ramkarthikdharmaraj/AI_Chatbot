from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.db import Base
from app.models import (AuthSession, User, Document, DocumentChunk, ChatSession, ConversationShare,
                        ChatMessage, ChatHistory, WebsiteIntegration, WebsiteDocument,
                        WebsiteConversation, WebsiteMessage)


def test_owner_relationships_and_postgresql_schema_compile():
    assert set(Base.metadata.tables) == {"users", "user_sessions", "uploaded_files", "document_chunks",
                                          "conversations", "conversation_shares", "messages", "chat_history",
                                          "website_integrations", "website_documents", "website_conversations", "website_messages"}
    assert next(iter(AuthSession.__table__.c.user_id.foreign_keys)).target_fullname == "users.id"
    assert next(iter(Document.__table__.c.owner_id.foreign_keys)).target_fullname == "users.id"
    assert next(iter(ChatSession.__table__.c.owner_id.foreign_keys)).target_fullname == "users.id"
    assert next(iter(ConversationShare.__table__.c.user_id.foreign_keys)).target_fullname == "users.id"
    assert next(iter(ConversationShare.__table__.c.conversation_id.foreign_keys)).target_fullname == "conversations.id"
    assert next(iter(WebsiteIntegration.__table__.c.owner_id.foreign_keys)).target_fullname == "users.id"
    assert next(iter(WebsiteDocument.__table__.c.website_id.foreign_keys)).target_fullname == "website_integrations.id"
    assert next(iter(WebsiteConversation.__table__.c.website_id.foreign_keys)).target_fullname == "website_integrations.id"
    assert next(iter(WebsiteMessage.__table__.c.conversation_id.foreign_keys)).target_fullname == "website_conversations.id"
    assert next(iter(DocumentChunk.__table__.c.document_id.foreign_keys)).target_fullname == "uploaded_files.id"
    assert next(iter(ChatMessage.__table__.c.session_id.foreign_keys)).target_fullname == "conversations.id"
    assert {constraint.name for constraint in ChatHistory.__table__.constraints} >= {
        "fk_history_owned_conversation", "fk_history_question", "fk_history_answer"}
    for table in Base.metadata.tables.values():
        assert "CREATE TABLE" in str(CreateTable(table).compile(dialect=postgresql.dialect()))
