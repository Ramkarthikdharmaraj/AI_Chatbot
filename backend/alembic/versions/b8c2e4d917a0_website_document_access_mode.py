"""Allow an integration to follow all completed documents owned by its account.

Revision ID: b8c2e4d917a0
Revises: 7f91cde65a04
"""

from alembic import op
import sqlalchemy as sa


revision = "b8c2e4d917a0"
down_revision = "7f91cde65a04"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("website_integrations", sa.Column(
        "document_access_mode", sa.String(16), nullable=False,
        server_default="selected"))
    op.create_check_constraint("ck_websites_document_access_mode", "website_integrations",
                               "document_access_mode IN ('selected', 'all_owner')")


def downgrade():
    op.drop_constraint("ck_websites_document_access_mode", "website_integrations", type_="check")
    op.drop_column("website_integrations", "document_access_mode")
