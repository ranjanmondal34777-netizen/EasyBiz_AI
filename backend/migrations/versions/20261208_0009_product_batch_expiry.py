"""add batch_number and expiry_date to products

Revision ID: 0009_product_batch_expiry
Revises: 0008_returns_and_writeoffs
Create Date: 2026-12-08 17:10:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009_product_batch_expiry"
down_revision: Union[str, Sequence[str], None] = "0008_returns_and_writeoffs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("batch_number", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "products",
        sa.Column("expiry_date", sa.Date(), nullable=True),
    )
    op.create_index("ix_products_expiry_date", "products", ["expiry_date"])


def downgrade() -> None:
    op.drop_index("ix_products_expiry_date", table_name="products")
    op.drop_column("products", "expiry_date")
    op.drop_column("products", "batch_number")
