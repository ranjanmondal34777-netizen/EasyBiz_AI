"""phase5_approvals_procurement

Revision ID: 0005_phase5_approvals_procurement
Revises: 0004_phase4_ai_foundation
Create Date: 2026-12-08 11:25:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0005_phase5_approvals"
down_revision: Union[str, Sequence[str], None] = "0004_phase4_ai_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    po_status = postgresql.ENUM(
        "draft",
        "pending_approval",
        "approved",
        "received",
        "cancelled",
        name="po_status",
        create_type=False,
    )
    po_status.create(op.get_bind(), checkfirst=True)

    approval_action_type = postgresql.ENUM(
        "create_purchase_order",
        "send_marketing_campaign",
        "adjust_stock",
        name="approval_action_type",
        create_type=False,
    )
    approval_action_type.create(op.get_bind(), checkfirst=True)

    approval_status = postgresql.ENUM(
        "pending",
        "approved",
        "rejected",
        "executed",
        name="approval_status",
        create_type=False,
    )
    approval_status.create(op.get_bind(), checkfirst=True)

    # Extend agent_memory for scoped KV storage while preserving Phase 4 conversation memory
    op.alter_column("agent_memory", "user_id", nullable=True)
    op.alter_column("agent_memory", "conversation_id", nullable=True)
    op.alter_column("agent_memory", "role", nullable=True)
    op.alter_column("agent_memory", "content", nullable=True)
    op.add_column("agent_memory", sa.Column("scope", sa.String(length=64), nullable=True))
    op.add_column("agent_memory", sa.Column("key", sa.String(length=120), nullable=True))
    op.add_column(
        "agent_memory",
        sa.Column("value", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "agent_memory",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )
    op.create_index(op.f("ix_agent_memory_key"), "agent_memory", ["key"], unique=False)
    op.create_index(op.f("ix_agent_memory_scope"), "agent_memory", ["scope"], unique=False)

    # supplier_products
    op.create_table(
        "supplier_products",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("supplier_sku", sa.String(length=64), nullable=True),
        sa.Column("unit_cost", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "lead_time_days",
            sa.Integer(),
            server_default=sa.text("3"),
            nullable=False,
        ),
        sa.Column(
            "is_preferred",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id",
            "supplier_id",
            "product_id",
            name="uq_supplier_products_biz_sup_prod",
        ),
    )
    op.create_index(
        op.f("ix_supplier_products_business_id"),
        "supplier_products",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_supplier_products_product_id"),
        "supplier_products",
        ["product_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_supplier_products_supplier_id"),
        "supplier_products",
        ["supplier_id"],
        unique=False,
    )

    # supplier_quotations
    op.create_table(
        "supplier_quotations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quoted_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_supplier_quotations_business_id"),
        "supplier_quotations",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_supplier_quotations_created_at"),
        "supplier_quotations",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_supplier_quotations_product_id"),
        "supplier_quotations",
        ["product_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_supplier_quotations_supplier_id"),
        "supplier_quotations",
        ["supplier_id"],
        unique=False,
    )

    # purchase_orders
    op.create_table(
        "purchase_orders",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("po_number", sa.String(length=40), nullable=False),
        sa.Column("status", po_status, nullable=False),
        sa.Column("subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id", "po_number", name="uq_purchase_orders_business_number"
        ),
    )
    op.create_index(
        op.f("ix_purchase_orders_branch_id"),
        "purchase_orders",
        ["branch_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_purchase_orders_business_id"),
        "purchase_orders",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_purchase_orders_po_number"),
        "purchase_orders",
        ["po_number"],
        unique=False,
    )
    op.create_index(
        op.f("ix_purchase_orders_status"), "purchase_orders", ["status"], unique=False
    )
    op.create_index(
        op.f("ix_purchase_orders_supplier_id"),
        "purchase_orders",
        ["supplier_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_purchase_orders_warehouse_id"),
        "purchase_orders",
        ["warehouse_id"],
        unique=False,
    )

    # purchase_order_items
    op.create_table(
        "purchase_order_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("purchase_order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit_cost", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_rate", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("line_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"], ["purchase_orders.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_purchase_order_items_product_id"),
        "purchase_order_items",
        ["product_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_purchase_order_items_purchase_order_id"),
        "purchase_order_items",
        ["purchase_order_id"],
        unique=False,
    )

    # agent_approvals
    op.create_table(
        "agent_approvals",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("requested_by_agent", sa.String(length=64), nullable=False),
        sa.Column("action_type", approval_action_type, nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column(
            "proposed_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("status", approval_status, nullable=False),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("executed_entity_type", sa.String(length=64), nullable=True),
        sa.Column("executed_entity_id", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["agent_run_id"], ["agent_runs.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_agent_approvals_action_type"),
        "agent_approvals",
        ["action_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_approvals_agent_run_id"),
        "agent_approvals",
        ["agent_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_approvals_business_id"),
        "agent_approvals",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_approvals_created_at"),
        "agent_approvals",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_approvals_status"),
        "agent_approvals",
        ["status"],
        unique=False,
    )

    # idempotency_records
    op.create_table(
        "idempotency_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("endpoint_or_action", sa.String(length=120), nullable=False),
        sa.Column(
            "response_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id", "idempotency_key", name="uq_idempotency_business_key"
        ),
    )
    op.create_index(
        op.f("ix_idempotency_records_business_id"),
        "idempotency_records",
        ["business_id"],
        unique=False,
    )

    # notification_events
    op.create_table(
        "notification_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("recipient_count", sa.Integer(), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("message_body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reference_type", sa.String(length=64), nullable=True),
        sa.Column("reference_id", sa.String(length=64), nullable=True),
        sa.Column(
            "payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_notification_events_business_id"),
        "notification_events",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notification_events_created_at"),
        "notification_events",
        ["created_at"],
        unique=False,
    )

    # Seed the 4 Phase 5 specialized agents
    op.execute(
        """
        INSERT INTO agent_definitions (slug, name, description, allowed_roles, is_active)
        VALUES
            (
                'supplier_agent',
                'Supplier Agent',
                'Compares supplier pricing, lead times, and prepares purchase order proposals for approval.',
                '["owner", "manager"]'::jsonb,
                true
            ),
            (
                'customer_agent',
                'Customer Agent',
                'Identifies inactive customers and analyzes purchase behavior.',
                '["owner", "manager", "cashier", "accountant"]'::jsonb,
                true
            ),
            (
                'marketing_agent',
                'Marketing Agent',
                'Drafts localized customer retention campaigns for human approval.',
                '["owner", "manager"]'::jsonb,
                true
            ),
            (
                'bi_agent',
                'Business Intelligence Agent',
                'Compares period performance and analyzes profit decline drivers.',
                '["owner", "manager", "accountant"]'::jsonb,
                true
            )
        ON CONFLICT (slug) DO NOTHING;
        """
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_notification_events_created_at"), table_name="notification_events")
    op.drop_index(op.f("ix_notification_events_business_id"), table_name="notification_events")
    op.drop_table("notification_events")

    op.drop_index(op.f("ix_idempotency_records_business_id"), table_name="idempotency_records")
    op.drop_table("idempotency_records")

    op.drop_index(op.f("ix_agent_approvals_status"), table_name="agent_approvals")
    op.drop_index(op.f("ix_agent_approvals_created_at"), table_name="agent_approvals")
    op.drop_index(op.f("ix_agent_approvals_business_id"), table_name="agent_approvals")
    op.drop_index(op.f("ix_agent_approvals_agent_run_id"), table_name="agent_approvals")
    op.drop_index(op.f("ix_agent_approvals_action_type"), table_name="agent_approvals")
    op.drop_table("agent_approvals")

    op.drop_index(op.f("ix_purchase_order_items_purchase_order_id"), table_name="purchase_order_items")
    op.drop_index(op.f("ix_purchase_order_items_product_id"), table_name="purchase_order_items")
    op.drop_table("purchase_order_items")

    op.drop_index(op.f("ix_purchase_orders_warehouse_id"), table_name="purchase_orders")
    op.drop_index(op.f("ix_purchase_orders_supplier_id"), table_name="purchase_orders")
    op.drop_index(op.f("ix_purchase_orders_status"), table_name="purchase_orders")
    op.drop_index(op.f("ix_purchase_orders_po_number"), table_name="purchase_orders")
    op.drop_index(op.f("ix_purchase_orders_business_id"), table_name="purchase_orders")
    op.drop_index(op.f("ix_purchase_orders_branch_id"), table_name="purchase_orders")
    op.drop_table("purchase_orders")

    op.drop_index(op.f("ix_supplier_quotations_supplier_id"), table_name="supplier_quotations")
    op.drop_index(op.f("ix_supplier_quotations_product_id"), table_name="supplier_quotations")
    op.drop_index(op.f("ix_supplier_quotations_created_at"), table_name="supplier_quotations")
    op.drop_index(op.f("ix_supplier_quotations_business_id"), table_name="supplier_quotations")
    op.drop_table("supplier_quotations")

    op.drop_index(op.f("ix_supplier_products_supplier_id"), table_name="supplier_products")
    op.drop_index(op.f("ix_supplier_products_product_id"), table_name="supplier_products")
    op.drop_index(op.f("ix_supplier_products_business_id"), table_name="supplier_products")
    op.drop_table("supplier_products")

    op.drop_index(op.f("ix_agent_memory_scope"), table_name="agent_memory")
    op.drop_index(op.f("ix_agent_memory_key"), table_name="agent_memory")
    op.drop_column("agent_memory", "updated_at")
    op.drop_column("agent_memory", "value")
    op.drop_column("agent_memory", "key")
    op.drop_column("agent_memory", "scope")

    sa.Enum(name="approval_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="approval_action_type").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="po_status").drop(op.get_bind(), checkfirst=True)
