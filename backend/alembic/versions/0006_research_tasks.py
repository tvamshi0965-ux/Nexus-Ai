"""add research tasks

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-03 03:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

JSON = sa.JSON()


def upgrade() -> None:
    op.create_table(
        "research_tasks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("conversation_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("request", sa.Text(), nullable=False),
        sa.Column("objective", sa.Text(), nullable=True),
        sa.Column("mode", sa.String(length=20), nullable=False, server_default="standard"),
        sa.Column("plan", JSON, nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="queued"),
        sa.Column("current_stage", sa.String(length=80), nullable=True),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("queries", JSON, nullable=True),
        sa.Column("sources", JSON, nullable=True),
        sa.Column("findings", JSON, nullable=True),
        sa.Column("report", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("ai_requests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_research_tasks_id", "research_tasks", ["id"], unique=False)
    op.create_index("ix_research_tasks_user_id", "research_tasks", ["user_id"], unique=False)
    op.create_index("ix_research_tasks_conversation_id", "research_tasks", ["conversation_id"], unique=False)
    op.create_index("ix_research_tasks_status", "research_tasks", ["status"], unique=False)
    op.create_index("ix_research_tasks_created_at", "research_tasks", ["created_at"], unique=False)

    op.create_table(
        "research_steps",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("task_id", sa.String(length=36), nullable=False),
        sa.Column("step_index", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(length=40), nullable=False, server_default="search"),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("query", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="pending"),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("sources_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["research_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_research_steps_id", "research_steps", ["id"], unique=False)
    op.create_index("ix_research_steps_task_id", "research_steps", ["task_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_research_steps_task_id", table_name="research_steps")
    op.drop_index("ix_research_steps_id", table_name="research_steps")
    op.drop_table("research_steps")
    op.drop_index("ix_research_tasks_created_at", table_name="research_tasks")
    op.drop_index("ix_research_tasks_status", table_name="research_tasks")
    op.drop_index("ix_research_tasks_conversation_id", table_name="research_tasks")
    op.drop_index("ix_research_tasks_user_id", table_name="research_tasks")
    op.drop_index("ix_research_tasks_id", table_name="research_tasks")
    op.drop_table("research_tasks")
