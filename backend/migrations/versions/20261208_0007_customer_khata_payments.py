"""add customer outstanding_balance and customer_payments table

Revision ID: 0007_customer_khata_payments
Revises: 0006_business_upi_id
Create Date: 2026-12-08 16:30:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0007_customer_khata_payments"
down_revision: Union[str, Sequence[str], None] = "0006_business_upi_id"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "customers",
        sa.Column(
            "outstanding_balance",
            sa.Numeric(12, 2),
            nullable=False,
            server_default="0.00",
        ),
    )

    invoice_payment_method = postgresql.ENUM(
        "cash",
        "upi",
        "bank_transfer",
        "card",
        "cheque",
        name="invoice_payment_method",
        create_type=False,
    )

    op.create_table(
        "customer_payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "business_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("businesses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "customer_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("payment_method", invoice_payment_method, nullable=False),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "journal_entry_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("journal_entries.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_customer_payments_business_id",
        "customer_payments",
        ["business_id"],
    )
    op.create_index(
        "ix_customer_payments_customer_id",
        "customer_payments",
        ["customer_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_customer_payments_customer_id", table_name="customer_payments")
    op.drop_index("ix_customer_payments_business_id", table_name="customer_payments")
    op.drop_table("customer_payments")
    op.drop_column("customers", "outstanding_balance")
