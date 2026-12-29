"""ges: asegurador, prestador, fecha de inicio y etapa de sospecha

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("ges_case", sa.Column("insurer", sa.Text(), nullable=True))
    op.add_column("ges_case", sa.Column("provider", sa.Text(), nullable=True))
    op.add_column("ges_case", sa.Column("started_on", sa.Date(), nullable=True))
    op.drop_constraint(op.f("ck_ges_stage_kind"), "ges_stage", type_="check")
    op.create_check_constraint(op.f("ck_ges_stage_kind"), "ges_stage",
                               "kind IN ('sospecha', 'confirmacion', 'diagnostico', 'tratamiento', 'seguimiento', 'otra')")


def downgrade() -> None:
    op.execute("UPDATE ges_stage SET kind = 'otra' WHERE kind = 'sospecha'")
    op.drop_constraint(op.f("ck_ges_stage_kind"), "ges_stage", type_="check")
    op.create_check_constraint(op.f("ck_ges_stage_kind"), "ges_stage",
                               "kind IN ('confirmacion', 'diagnostico', 'tratamiento', 'seguimiento', 'otra')")
    op.drop_column("ges_case", "started_on")
    op.drop_column("ges_case", "provider")
    op.drop_column("ges_case", "insurer")
