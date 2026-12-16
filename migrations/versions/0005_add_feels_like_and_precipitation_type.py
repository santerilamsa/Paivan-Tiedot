"""add feels-like temperature and precipitation type to weather_forecasts

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("weather_forecasts", sa.Column("feels_like_c", sa.Numeric(5, 2), nullable=True))
    op.add_column("weather_forecasts", sa.Column("precipitation_type", sa.String(8), nullable=True))


def downgrade() -> None:
    op.drop_column("weather_forecasts", "precipitation_type")
    op.drop_column("weather_forecasts", "feels_like_c")
