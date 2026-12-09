"""create price_slots

Revision ID: 0001
Revises:
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "price_slots",
        sa.Column("area", sa.String(8), primary_key=True),
        sa.Column("start_ts", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("duration_minutes", sa.SmallInteger(), nullable=False),
        sa.Column("price_no_tax", sa.Numeric(10, 5), nullable=False),
        sa.Column("price_with_tax", sa.Numeric(10, 5), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("price_slots")
