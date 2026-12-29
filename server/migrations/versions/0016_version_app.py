"""versión de la app en cada dispositivo

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: Union[str, None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("device", sa.Column("app_version", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("device", "app_version")
