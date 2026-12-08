"""support POS credit notes, return reason type, and restock flag

Revision ID: 0008_returns_and_writeoffs
Revises: 0007_customer_khata_payments
Create Date: 2026-12-08 16:45:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0008_returns_and_writeoffs"
down_revision: Union[str, Sequence[str], None] = "0007_customer_khata_payments"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("credit_notes", "invoice_id", nullable=True)
    op.add_column(
        "credit_notes",
        sa.Column(
            "sale_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sales.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column(
        "credit_notes",
        sa.Column("return_reason_type", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "credit_notes",
        sa.Column(
            "restocked",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
    )
    op.create_index("ix_credit_notes_sale_id", "credit_notes", ["sale_id"])


def downgrade() -> None:
    op.drop_index("ix_credit_notes_sale_id", table_name="credit_notes")
    op.drop_column("credit_notes", "restocked")
    op.drop_column("credit_notes", "return_reason_type")
    op.drop_column("credit_notes", "sale_id")
    op.alter_column("credit_notes", "invoice_id", nullable=False)
