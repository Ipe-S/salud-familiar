"""historial: valores anterior y nuevo, y protección contra cambios

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 0003 aceptaba Fonasa sin tramo: NULL IN (...) no se evalúa como falso.
    op.drop_constraint(op.f("ck_health_coverage_ck_health_coverage_fonasa_tier"), "health_coverage")
    op.create_check_constraint(
        op.f("ck_health_coverage_fonasa_tier"), "health_coverage",
        "kind <> 'fonasa' OR (fonasa_tier IS NOT NULL AND fonasa_tier IN ('A', 'B', 'C', 'D'))",
    )
    op.add_column("audit_event", sa.Column("resource_id", sa.Text(), nullable=True))
    op.add_column("audit_event", sa.Column("old_values", postgresql.JSONB(), nullable=True))
    op.add_column("audit_event", sa.Column("new_values", postgresql.JSONB(), nullable=True))
    op.execute("""
        CREATE FUNCTION audit_event_inmutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'El historial no se puede modificar ni borrar';
        END $$
    """)
    op.execute("""
        CREATE TRIGGER audit_event_sin_cambios BEFORE UPDATE OR DELETE ON audit_event
        FOR EACH ROW EXECUTE FUNCTION audit_event_inmutable()
    """)
    op.execute("""
        CREATE TRIGGER audit_event_sin_vaciar BEFORE TRUNCATE ON audit_event
        FOR EACH STATEMENT EXECUTE FUNCTION audit_event_inmutable()
    """)


def downgrade() -> None:
    op.drop_constraint(op.f("ck_health_coverage_fonasa_tier"), "health_coverage")
    op.create_check_constraint(
        op.f("ck_health_coverage_ck_health_coverage_fonasa_tier"), "health_coverage", "kind <> 'fonasa' OR fonasa_tier IN ('A', 'B', 'C', 'D')"
    )
    op.execute("DROP TRIGGER audit_event_sin_vaciar ON audit_event")
    op.execute("DROP TRIGGER audit_event_sin_cambios ON audit_event")
    op.execute("DROP FUNCTION audit_event_inmutable()")
    op.drop_column("audit_event", "new_values")
    op.drop_column("audit_event", "old_values")
    op.drop_column("audit_event", "resource_id")
