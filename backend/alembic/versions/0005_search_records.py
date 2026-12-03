"""add search records

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-03 02:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

JSON = sa.JSON()


def upgrade() -> None:
    op.create_table(
        "search_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("conversation_id", sa.String(length=36), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False, server_default="web"),
        sa.Column("queries", JSON, nullable=True),
        sa.Column("sources", JSON, nullable=True),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="completed"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_search_records_id", "search_records", ["id"], unique=False)
    op.create_index("ix_search_records_user_id", "search_records", ["user_id"], unique=False)
    op.create_index("ix_search_records_conversation_id", "search_records", ["conversation_id"], unique=False)
    op.create_index("ix_search_records_created_at", "search_records", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_search_records_created_at", table_name="search_records")
    op.drop_index("ix_search_records_conversation_id", table_name="search_records")
    op.drop_index("ix_search_records_user_id", table_name="search_records")
    op.drop_index("ix_search_records_id", table_name="search_records")
    op.drop_table("search_records")
