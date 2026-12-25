"""Website integrations, visitor chats, token usage, and Markdown uploads.

Revision ID: 7f91cde65a04
Revises: 37b2846d9ac1
"""
from alembic import op
import sqlalchemy as sa

revision = "7f91cde65a04"
down_revision = "37b2846d9ac1"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_uploaded_files_type", "uploaded_files", type_="check")
    op.create_check_constraint("ck_uploaded_files_type", "uploaded_files",
                               "file_type IN ('pdf', 'docx', 'txt', 'md')")
    op.add_column("messages", sa.Column("input_tokens", sa.Integer(), server_default="0", nullable=False))
    op.add_column("messages", sa.Column("output_tokens", sa.Integer(), server_default="0", nullable=False))
    op.create_check_constraint("ck_messages_tokens", "messages", "input_tokens >= 0 AND output_tokens >= 0")

    op.create_table(
        "website_integrations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("logo_url", sa.String(500)),
        sa.Column("primary_color", sa.String(7), nullable=False),
        sa.Column("welcome_message", sa.String(500), nullable=False),
        sa.Column("position", sa.String(16), nullable=False),
        sa.Column("allowed_origins_json", sa.Text(), nullable=False),
        sa.Column("secret_hash", sa.String(64), nullable=False),
        sa.Column("token_version", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("position IN ('bottom-right', 'bottom-left')", name="ck_websites_position"),
        sa.CheckConstraint("token_version >= 1", name="ck_websites_token_version"),
    )
    op.create_index("ix_website_integrations_owner_id", "website_integrations", ["owner_id"])
    op.create_table(
        "website_documents",
        sa.Column("website_id", sa.String(36), sa.ForeignKey("website_integrations.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("document_id", sa.String(36), sa.ForeignKey("uploaded_files.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_index("ix_website_documents_document_id", "website_documents", ["document_id"])
    op.create_table(
        "website_conversations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("website_id", sa.String(36), sa.ForeignKey("website_integrations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("visitor_id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_website_conversations_website_id", "website_conversations", ["website_id"])
    op.create_index("ix_website_conversations_visitor", "website_conversations", ["website_id", "visitor_id"])
    op.create_table(
        "website_messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("website_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sources_json", sa.Text()),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="ck_website_messages_role"),
        sa.CheckConstraint("input_tokens >= 0 AND output_tokens >= 0", name="ck_website_messages_tokens"),
    )
    op.create_index("ix_website_messages_conversation_id", "website_messages", ["conversation_id"])


def downgrade():
    op.drop_index("ix_website_messages_conversation_id", table_name="website_messages")
    op.drop_table("website_messages")
    op.drop_index("ix_website_conversations_visitor", table_name="website_conversations")
    op.drop_index("ix_website_conversations_website_id", table_name="website_conversations")
    op.drop_table("website_conversations")
    op.drop_index("ix_website_documents_document_id", table_name="website_documents")
    op.drop_table("website_documents")
    op.drop_index("ix_website_integrations_owner_id", table_name="website_integrations")
    op.drop_table("website_integrations")
    op.drop_constraint("ck_messages_tokens", "messages", type_="check")
    op.drop_column("messages", "output_tokens")
    op.drop_column("messages", "input_tokens")
    op.drop_constraint("ck_uploaded_files_type", "uploaded_files", type_="check")
    op.create_check_constraint("ck_uploaded_files_type", "uploaded_files", "file_type IN ('pdf', 'docx', 'txt')")
