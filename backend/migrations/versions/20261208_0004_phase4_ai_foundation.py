"""phase4_ai_foundation

Revision ID: 0004_phase4_ai_foundation
Revises: 0003_phase3_billing_and_finance
Create Date: 2026-12-08 10:40:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0004_phase4_ai_foundation"
down_revision: Union[str, Sequence[str], None] = "0003_phase3_billing_and_finance"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    agent_run_status = postgresql.ENUM(
        "running",
        "completed",
        "failed",
        name="agent_run_status",
        create_type=False,
    )
    agent_run_status.create(op.get_bind(), checkfirst=True)

    # agent_definitions
    op.create_table(
        "agent_definitions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "allowed_roles",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_agent_definitions_slug"),
        "agent_definitions",
        ["slug"],
        unique=True,
    )

    # agent_runs
    op.create_table(
        "agent_runs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conversation_id", sa.String(length=120), nullable=False),
        sa.Column("user_message", sa.Text(), nullable=False),
        sa.Column("status", agent_run_status, nullable=False),
        sa.Column(
            "selected_agents",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("final_response", sa.Text(), nullable=True),
        sa.Column("cards", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_agent_runs_business_id"), "agent_runs", ["business_id"], unique=False
    )
    op.create_index(
        op.f("ix_agent_runs_conversation_id"),
        "agent_runs",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_runs_started_at"), "agent_runs", ["started_at"], unique=False
    )
    op.create_index(
        op.f("ix_agent_runs_status"), "agent_runs", ["status"], unique=False
    )
    op.create_index(
        op.f("ix_agent_runs_user_id"), "agent_runs", ["user_id"], unique=False
    )

    # agent_tasks
    op.create_table(
        "agent_tasks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("agent_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_slug", sa.String(length=64), nullable=False),
        sa.Column(
            "input_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "output_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["agent_run_id"], ["agent_runs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_agent_tasks_agent_run_id"),
        "agent_tasks",
        ["agent_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_tasks_agent_slug"),
        "agent_tasks",
        ["agent_slug"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_tasks_business_id"),
        "agent_tasks",
        ["business_id"],
        unique=False,
    )

    # agent_tool_calls
    op.create_table(
        "agent_tool_calls",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("agent_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tool_name", sa.String(length=80), nullable=False),
        sa.Column(
            "input_args",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "output_summary",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["agent_run_id"], ["agent_runs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["agent_task_id"], ["agent_tasks.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_agent_tool_calls_agent_run_id"),
        "agent_tool_calls",
        ["agent_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_tool_calls_agent_task_id"),
        "agent_tool_calls",
        ["agent_task_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_tool_calls_business_id"),
        "agent_tool_calls",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_tool_calls_tool_name"),
        "agent_tool_calls",
        ["tool_name"],
        unique=False,
    )

    # agent_memory
    op.create_table(
        "agent_memory",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conversation_id", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_agent_memory_business_id"),
        "agent_memory",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_memory_conversation_id"),
        "agent_memory",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_memory_created_at"),
        "agent_memory",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_memory_user_id"), "agent_memory", ["user_id"], unique=False
    )

    # ai_usage
    op.create_table(
        "ai_usage",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("model_name", sa.String(length=80), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), nullable=False),
        sa.Column("total_tokens", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["agent_run_id"], ["agent_runs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_ai_usage_agent_run_id"),
        "ai_usage",
        ["agent_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ai_usage_business_id"), "ai_usage", ["business_id"], unique=False
    )
    op.create_index(
        op.f("ix_ai_usage_created_at"), "ai_usage", ["created_at"], unique=False
    )

    # Seed agent_definitions
    op.execute(
        """
        INSERT INTO agent_definitions (slug, name, description, allowed_roles, is_active)
        VALUES
            (
                'executive_agent',
                'Executive Agent',
                'Interprets natural-language business requests, routes tasks to specialized agents, and synthesizes clear reports.',
                '["owner", "manager", "cashier", "accountant"]'::jsonb,
                true
            ),
            (
                'inventory_agent',
                'Inventory Agent',
                'Analyzes stock balances, low-stock reorder gaps, and recent stock movements.',
                '["owner", "manager", "cashier"]'::jsonb,
                true
            ),
            (
                'finance_agent',
                'Finance Agent',
                'Retrieves P&L, outstanding receivables, GST output summary, and recent expenses from the ledger.',
                '["owner", "manager", "accountant"]'::jsonb,
                true
            ),
            (
                'sales_agent',
                'Sales Agent',
                'Analyzes sales revenue trends, payment breakdown, and top-selling products.',
                '["owner", "manager", "cashier", "accountant"]'::jsonb,
                true
            )
        ON CONFLICT (slug) DO NOTHING;
        """
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_ai_usage_created_at"), table_name="ai_usage")
    op.drop_index(op.f("ix_ai_usage_business_id"), table_name="ai_usage")
    op.drop_index(op.f("ix_ai_usage_agent_run_id"), table_name="ai_usage")
    op.drop_table("ai_usage")

    op.drop_index(op.f("ix_agent_memory_user_id"), table_name="agent_memory")
    op.drop_index(op.f("ix_agent_memory_created_at"), table_name="agent_memory")
    op.drop_index(
        op.f("ix_agent_memory_conversation_id"), table_name="agent_memory"
    )
    op.drop_index(op.f("ix_agent_memory_business_id"), table_name="agent_memory")
    op.drop_table("agent_memory")

    op.drop_index(
        op.f("ix_agent_tool_calls_tool_name"), table_name="agent_tool_calls"
    )
    op.drop_index(
        op.f("ix_agent_tool_calls_business_id"), table_name="agent_tool_calls"
    )
    op.drop_index(
        op.f("ix_agent_tool_calls_agent_task_id"), table_name="agent_tool_calls"
    )
    op.drop_index(
        op.f("ix_agent_tool_calls_agent_run_id"), table_name="agent_tool_calls"
    )
    op.drop_table("agent_tool_calls")

    op.drop_index(op.f("ix_agent_tasks_business_id"), table_name="agent_tasks")
    op.drop_index(op.f("ix_agent_tasks_agent_slug"), table_name="agent_tasks")
    op.drop_index(op.f("ix_agent_tasks_agent_run_id"), table_name="agent_tasks")
    op.drop_table("agent_tasks")

    op.drop_index(op.f("ix_agent_runs_user_id"), table_name="agent_runs")
    op.drop_index(op.f("ix_agent_runs_status"), table_name="agent_runs")
    op.drop_index(op.f("ix_agent_runs_started_at"), table_name="agent_runs")
    op.drop_index(op.f("ix_agent_runs_conversation_id"), table_name="agent_runs")
    op.drop_index(op.f("ix_agent_runs_business_id"), table_name="agent_runs")
    op.drop_table("agent_runs")

    op.drop_index(op.f("ix_agent_definitions_slug"), table_name="agent_definitions")
    op.drop_table("agent_definitions")

    sa.Enum(name="agent_run_status").drop(op.get_bind(), checkfirst=True)
