"""Read-only verification of the local PostgreSQL schema and migration state."""

import os
from pathlib import Path

from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from dotenv import dotenv_values
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url


BACKEND = Path(__file__).resolve().parents[1]
EXPECTED = {"users", "conversations", "messages", "chat_history", "uploaded_files",
            "user_sessions", "document_chunks", "conversation_shares", "website_integrations",
            "website_documents", "website_conversations", "website_messages"}
FOREIGN_KEYS = {
    ("user_sessions", "user_id", "users"),
    ("conversations", "owner_id", "users"),
    ("conversation_shares", "conversation_id", "conversations"),
    ("conversation_shares", "user_id", "users"),
    ("messages", "session_id", "conversations"),
    ("uploaded_files", "owner_id", "users"),
    ("document_chunks", "document_id", "uploaded_files"),
    ("chat_history", "owner_id", "users"),
    ("chat_history", "conversation_id", "conversations"),
    ("chat_history", "question_message_id", "messages"),
    ("chat_history", "answer_message_id", "messages"),
    ("website_integrations", "owner_id", "users"),
    ("website_documents", "website_id", "website_integrations"),
    ("website_documents", "document_id", "uploaded_files"),
    ("website_conversations", "website_id", "website_integrations"),
    ("website_messages", "conversation_id", "website_conversations"),
}
INDEXES = {
    "users": {"uq_users_email_lower"},
    "user_sessions": {"ix_user_sessions_user_id"},
    "conversations": {"ix_conversations_owner_id"},
    "conversation_shares": {"ix_conversation_shares_conversation_id", "ix_conversation_shares_user_id"},
    "messages": {"ix_messages_session_id"},
    "uploaded_files": {"ix_uploaded_files_owner_id"},
    "chat_history": {"ix_history_owner_conversation"},
    "website_integrations": {"ix_website_integrations_owner_id"},
    "website_documents": {"ix_website_documents_document_id"},
    "website_conversations": {"ix_website_conversations_visitor"},
    "website_messages": {"ix_website_messages_conversation_id"},
}
CHECKS = {
    "uploaded_files": {"ck_uploaded_files_type", "ck_uploaded_files_status"},
    "document_chunks": {"ck_chunks_index", "ck_chunks_page"},
    "messages": {"ck_messages_role", "ck_messages_tokens"},
    "chat_history": {"ck_history_distinct_messages"},
    "website_integrations": {"ck_websites_position", "ck_websites_token_version",
                             "ck_websites_document_access_mode"},
    "website_messages": {"ck_website_messages_role", "ck_website_messages_tokens"},
}
UNIQUES = {
    "conversations": {"uq_conversations_id_owner"},
    "conversation_shares": {"uq_conversation_shares_viewer"},
    "messages": {"uq_messages_id_conversation"},
    "document_chunks": {"uq_chunks_document_order"},
    "chat_history": {"uq_history_question", "uq_history_answer"},
}


def main():
    url = os.environ.get("DATABASE_URL") or dotenv_values(BACKEND / ".env").get("DATABASE_URL")
    if not url or make_url(url).drivername != "postgresql+psycopg":
        raise RuntimeError("Set a PostgreSQL DATABASE_URL in backend/.env")
    engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
    try:
        with engine.connect() as connection:
            inspector = inspect(connection)
            tables = set(inspector.get_table_names())
            missing = EXPECTED - tables
            assert not missing, f"Missing tables: {sorted(missing)}"
            foreign_keys = set()
            for table in EXPECTED:
                for key in inspector.get_foreign_keys(table):
                    assert key.get("options", {}).get("ondelete") == "CASCADE", f"{table} FK must cascade"
                    for column in key["constrained_columns"]:
                        foreign_keys.add((table, column, key["referred_table"]))
                required_indexes = INDEXES.get(table, set())
                names = {index["name"] for index in inspector.get_indexes(table)}
                assert required_indexes <= names, f"Missing indexes on {table}: {required_indexes - names}"
                checks = {item["name"] for item in inspector.get_check_constraints(table)}
                assert CHECKS.get(table, set()) <= checks, f"Missing check constraints on {table}"
                uniques = {item["name"] for item in inspector.get_unique_constraints(table)}
                assert UNIQUES.get(table, set()) <= uniques, f"Missing unique constraints on {table}"
            assert FOREIGN_KEYS <= foreign_keys, f"Missing foreign keys: {FOREIGN_KEYS - foreign_keys}"
            for table, column in (("uploaded_files", "owner_id"), ("conversations", "owner_id"),
                                  ("chat_history", "owner_id"), ("conversation_shares", "user_id"),
                                  ("conversation_shares", "conversation_id"),
                                  ("website_integrations", "owner_id"),
                                  ("website_documents", "website_id"),
                                  ("website_documents", "document_id"),
                                  ("website_conversations", "website_id"),
                                  ("website_messages", "conversation_id")):
                metadata = {item["name"]: item for item in inspector.get_columns(table)}
                assert metadata[column]["nullable"] is False, f"{table}.{column} must be non-null"
            revision = MigrationContext.configure(connection).get_current_revision()
            head = ScriptDirectory(str(BACKEND / "alembic")).get_current_head()
            assert revision == head, f"Migration is behind: {revision} != {head}"
            name, role = connection.execute(text("SELECT current_database(), current_user")).one()
            assert name == "ai_chatbot", f"Connected to unexpected database: {name}"
            print(f"Database: {name} (role: {role}; migration: {revision})")
            for table in sorted(EXPECTED):
                count = connection.execute(text(f'SELECT count(*) FROM "{table}"')).scalar_one()
                print(f"  {table}: {count} rows")
            print(f"Verified {len(EXPECTED)} tables, {len(FOREIGN_KEYS)} foreign-key column relationships, "
                  "cascade rules, owner constraints, indexes, checks, and uniqueness.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
