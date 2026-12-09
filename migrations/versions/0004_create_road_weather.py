"""create road_observations and road_forecasts

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "road_observations",
        sa.Column("station", sa.Integer, primary_key=True),
        sa.Column("measured_at", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("air_c", sa.Numeric(4, 1), nullable=True),
        sa.Column("road_c", sa.Numeric(4, 1), nullable=True),
        sa.Column("frost_margin_c", sa.Numeric(4, 1), nullable=True),
        sa.Column("friction", sa.Numeric(3, 2), nullable=True),
        sa.Column("surface", sa.String(16), nullable=True),
        sa.Column("warning", sa.String(16), nullable=True),
    )
    op.create_table(
        "road_forecasts",
        sa.Column("section", sa.String(32), primary_key=True),
        sa.Column("valid_at", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("condition", sa.String(40), nullable=False),
        sa.Column("road_c", sa.Numeric(4, 1), nullable=True),
        sa.Column("air_c", sa.Numeric(4, 1), nullable=True),
        sa.Column("road_surface", sa.String(16), nullable=True),
        sa.Column("slippery", sa.Boolean, nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("road_forecasts")
    op.drop_table("road_observations")
