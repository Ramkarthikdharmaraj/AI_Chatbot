from datetime import datetime, timezone

from sqlalchemy import (Boolean, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
                        Index, Integer, String, Text, UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(60), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    documents: Mapped[list["Document"]] = relationship(back_populates="owner")
    sessions: Mapped[list["ChatSession"]] = relationship(back_populates="owner")
    shared_sessions: Mapped[list["ConversationShare"]] = relationship(back_populates="viewer")
    websites: Mapped[list["WebsiteIntegration"]] = relationship(back_populates="owner")
    auth_sessions: Mapped[list["AuthSession"]] = relationship(back_populates="user")
    __table_args__ = (Index("uq_users_email_lower", func.lower(email), unique=True),)


class AuthSession(Base):
    __tablename__ = "user_sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user: Mapped[User] = relationship(back_populates="auth_sessions")


class Document(Base):
    __tablename__ = "uploaded_files"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[str] = mapped_column(String(12), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    processing_status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    owner: Mapped[User] = relationship(back_populates="documents")
    chunks: Mapped[list["DocumentChunk"]] = relationship(cascade="all, delete-orphan", back_populates="document")
    __table_args__ = (
        CheckConstraint("file_type IN ('pdf', 'docx', 'txt', 'md')", name="ck_uploaded_files_type"),
        CheckConstraint("processing_status IN ('pending', 'processing', 'completed', 'failed')",
                        name="ck_uploaded_files_status"),
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("uploaded_files.id", ondelete="CASCADE"), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer)
    section_heading: Mapped[str | None] = mapped_column(String(255))
    vector_reference: Mapped[str | None] = mapped_column(String(64))
    document: Mapped[Document] = relationship(back_populates="chunks")
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_chunks_document_order"),
        CheckConstraint("chunk_index >= 0", name="ck_chunks_index"),
        CheckConstraint("page_number IS NULL OR page_number >= 1", name="ck_chunks_page"),
    )


class ChatSession(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    owner: Mapped[User] = relationship(back_populates="sessions")
    messages: Mapped[list["ChatMessage"]] = relationship(cascade="all, delete-orphan", back_populates="session")
    shares: Mapped[list["ConversationShare"]] = relationship(cascade="all, delete-orphan", back_populates="conversation")
    __table_args__ = (UniqueConstraint("id", "owner_id", name="uq_conversations_id_owner"),)


class ConversationShare(Base):
    __tablename__ = "conversation_shares"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    conversation: Mapped[ChatSession] = relationship(back_populates="shares")
    viewer: Mapped[User] = relationship(back_populates="shared_sessions")
    __table_args__ = (UniqueConstraint("conversation_id", "user_id", name="uq_conversation_shares_viewer"),)


class ChatMessage(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources_json: Mapped[str | None] = mapped_column(Text)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    session: Mapped[ChatSession] = relationship(back_populates="messages")
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_messages_role"),
        UniqueConstraint("id", "session_id", name="uq_messages_id_conversation"),
        CheckConstraint("input_tokens >= 0 AND output_tokens >= 0", name="ck_messages_tokens"),
    )


class ChatHistory(Base):
    """One indexed question/answer turn, linked to the canonical message rows."""

    __tablename__ = "chat_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    conversation_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    question_message_id: Mapped[int] = mapped_column(Integer, nullable=False)
    answer_message_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(["conversation_id", "owner_id"], ["conversations.id", "conversations.owner_id"],
                             ondelete="CASCADE", name="fk_history_owned_conversation"),
        ForeignKeyConstraint(["question_message_id", "conversation_id"], ["messages.id", "messages.session_id"],
                             ondelete="CASCADE", name="fk_history_question"),
        ForeignKeyConstraint(["answer_message_id", "conversation_id"], ["messages.id", "messages.session_id"],
                             ondelete="CASCADE", name="fk_history_answer"),
        UniqueConstraint("question_message_id", name="uq_history_question"),
        UniqueConstraint("answer_message_id", name="uq_history_answer"),
        CheckConstraint("question_message_id <> answer_message_id", name="ck_history_distinct_messages"),
        Index("ix_history_owner_conversation", "owner_id", "conversation_id"),
    )


class WebsiteIntegration(Base):
    __tablename__ = "website_integrations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    logo_url: Mapped[str | None] = mapped_column(String(500))
    primary_color: Mapped[str] = mapped_column(String(7), nullable=False)
    welcome_message: Mapped[str] = mapped_column(String(500), nullable=False)
    position: Mapped[str] = mapped_column(String(16), nullable=False)
    allowed_origins_json: Mapped[str] = mapped_column(Text, nullable=False)
    document_access_mode: Mapped[str] = mapped_column(String(16), default="selected",
                                                       server_default="selected", nullable=False)
    secret_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    owner: Mapped[User] = relationship(back_populates="websites")
    documents: Mapped[list["WebsiteDocument"]] = relationship(cascade="all, delete-orphan", back_populates="website")
    conversations: Mapped[list["WebsiteConversation"]] = relationship(cascade="all, delete-orphan", back_populates="website")
    __table_args__ = (
        CheckConstraint("position IN ('bottom-right', 'bottom-left')", name="ck_websites_position"),
        CheckConstraint("document_access_mode IN ('selected', 'all_owner')", name="ck_websites_document_access_mode"),
        CheckConstraint("token_version >= 1", name="ck_websites_token_version"),
    )


class WebsiteDocument(Base):
    __tablename__ = "website_documents"
    website_id: Mapped[str] = mapped_column(ForeignKey("website_integrations.id", ondelete="CASCADE"), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("uploaded_files.id", ondelete="CASCADE"), primary_key=True)
    website: Mapped[WebsiteIntegration] = relationship(back_populates="documents")
    document: Mapped[Document] = relationship()
    __table_args__ = (Index("ix_website_documents_document_id", "document_id"),)


class WebsiteConversation(Base):
    __tablename__ = "website_conversations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    website_id: Mapped[str] = mapped_column(ForeignKey("website_integrations.id", ondelete="CASCADE"), index=True, nullable=False)
    visitor_id: Mapped[str] = mapped_column(String(36), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    website: Mapped[WebsiteIntegration] = relationship(back_populates="conversations")
    messages: Mapped[list["WebsiteMessage"]] = relationship(cascade="all, delete-orphan", back_populates="conversation")
    __table_args__ = (Index("ix_website_conversations_visitor", "website_id", "visitor_id"),)


class WebsiteMessage(Base):
    __tablename__ = "website_messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("website_conversations.id", ondelete="CASCADE"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources_json: Mapped[str | None] = mapped_column(Text)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    conversation: Mapped[WebsiteConversation] = relationship(back_populates="messages")
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_website_messages_role"),
        CheckConstraint("input_tokens >= 0 AND output_tokens >= 0", name="ck_website_messages_tokens"),
    )

