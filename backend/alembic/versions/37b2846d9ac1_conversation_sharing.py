"""Conversation titles and read-only shares.

Revision ID: 37b2846d9ac1
Revises: ae37f2785467
"""
from alembic import op
import sqlalchemy as sa

revision = "37b2846d9ac1"
down_revision = "ae37f2785467"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("conversations", sa.Column("title", sa.String(120), nullable=True))
    op.create_table(
        "conversation_shares",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("conversation_id", sa.String(36), nullable=False),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("conversation_id", "user_id", name="uq_conversation_shares_viewer"),
    )
    op.create_index("ix_conversation_shares_conversation_id", "conversation_shares", ["conversation_id"])
    op.create_index("ix_conversation_shares_user_id", "conversation_shares", ["user_id"])


def downgrade():
    op.drop_index("ix_conversation_shares_user_id", table_name="conversation_shares")
    op.drop_index("ix_conversation_shares_conversation_id", table_name="conversation_shares")
    op.drop_table("conversation_shares")
    op.drop_column("conversations", "title")
