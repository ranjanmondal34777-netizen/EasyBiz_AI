"""add business upi_id column

Revision ID: 0006_business_upi_id
Revises: 0005_phase5_approvals
Create Date: 2026-12-08 16:15:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0006_business_upi_id"
down_revision: Union[str, Sequence[str], None] = "0005_phase5_approvals"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "businesses",
        sa.Column("upi_id", sa.String(length=120), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("businesses", "upi_id")
