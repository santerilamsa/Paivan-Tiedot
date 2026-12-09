"""create weather_daily and climate_normals

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _fetched_at() -> sa.Column:
    return sa.Column(
        "fetched_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def upgrade() -> None:
    op.create_table(
        "weather_daily",
        sa.Column("station", sa.Integer, primary_key=True),
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column("mean_c", sa.Numeric(4, 1), nullable=True),
        sa.Column("min_c", sa.Numeric(4, 1), nullable=True),
        sa.Column("max_c", sa.Numeric(4, 1), nullable=True),
        sa.Column("precipitation_mm", sa.Numeric(5, 1), nullable=True),
        sa.Column("snow_depth_cm", sa.Numeric(5, 1), nullable=True),
        _fetched_at(),
    )
    op.create_table(
        "climate_normals",
        sa.Column("station", sa.Integer, primary_key=True),
        sa.Column("month", sa.SmallInteger, primary_key=True),
        sa.Column("mean_c", sa.Numeric(4, 1), nullable=False),
        _fetched_at(),
    )


def downgrade() -> None:
    op.drop_table("climate_normals")
    op.drop_table("weather_daily")
