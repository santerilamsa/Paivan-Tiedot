"""create weather_forecasts

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "weather_forecasts",
        sa.Column("place", sa.String(64), primary_key=True),
        sa.Column("valid_at", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("temperature_c", sa.Numeric(5, 2), nullable=True),
        sa.Column("wind_speed_ms", sa.Numeric(5, 2), nullable=True),
        sa.Column("precipitation_mm", sa.Numeric(6, 2), nullable=True),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("weather_forecasts")
