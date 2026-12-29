"""medicamentos: tratamientos versionados, tomas y movimientos de stock

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
TS = sa.DateTime(timezone=True)
MEDICATION_STATUSES = ("activo", "suspendido", "terminado")
DOSE_STATUSES = ("tomada", "pospuesta", "omitida")
STOCK_KINDS = ("retiro", "compra", "toma", "ajuste", "perdida")


def _fk(table, column, target, ondelete, target_col="id"):
    return sa.ForeignKeyConstraint([column], [f"{target}.{target_col}"], name=op.f(f"fk_{table}_{column}_{target}"),
                                   ondelete=ondelete)


def upgrade() -> None:
    op.create_table(
        "medication",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("active_ingredient", sa.Text(), nullable=True),
        sa.Column("presentation", sa.Text(), nullable=True),
        sa.Column("dose_text", sa.Text(), nullable=False),
        sa.Column("units_per_dose", sa.Numeric(8, 2), server_default=sa.text("1"), nullable=False),
        sa.Column("route", sa.Text(), nullable=True),
        sa.Column("critical", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("schedule", postgresql.JSONB(), nullable=False),
        sa.Column("timezone", sa.Text(), server_default="America/Santiago", nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=True),
        sa.Column("permanent", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("low_stock_days", sa.Integer(), server_default=sa.text("7"), nullable=False),
        sa.Column("status", sa.Text(), server_default="activo", nullable=False),
        sa.Column("status_reason", sa.Text(), nullable=True),
        sa.Column("status_changed_at", TS, nullable=True),
        sa.Column("created_by", UUID, nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(f"status IN {MEDICATION_STATUSES}", name=op.f("ck_medication_status")),
        sa.CheckConstraint("units_per_dose > 0", name=op.f("ck_medication_units_per_dose")),
        _fk("medication", "member_id", "member", "CASCADE"),
        _fk("medication", "created_by", "account", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_medication")),
    )
    op.create_index(op.f("ix_medication_member_id"), "medication", ["member_id"])
    op.create_index(op.f("ix_medication_updated_at"), "medication", ["updated_at"])

    op.create_table(
        "medication_version",
        sa.Column("medication_id", UUID, nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("changed_by", UUID, nullable=True),
        sa.Column("changed_at", TS, nullable=False),
        _fk("medication_version", "medication_id", "medication", "CASCADE"),
        _fk("medication_version", "changed_by", "account", "SET NULL"),
        sa.PrimaryKeyConstraint("medication_id", "version", name=op.f("pk_medication_version")),
    )

    op.create_table(
        "dose",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("medication_id", UUID, nullable=False),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("scheduled_at", TS, nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("postponed_until", TS, nullable=True),
        sa.Column("registered_by", UUID, nullable=True),
        sa.Column("registered_at", TS, nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.CheckConstraint(f"status IN {DOSE_STATUSES}", name=op.f("ck_dose_status")),
        _fk("dose", "medication_id", "medication", "CASCADE"),
        _fk("dose", "member_id", "member", "CASCADE"),
        _fk("dose", "registered_by", "account", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dose")),
    )
    for columna in ("medication_id", "member_id", "scheduled_at", "updated_at"):
        op.create_index(op.f(f"ix_dose_{columna}"), "dose", [columna])

    op.create_table(
        "stock_movement",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("medication_id", UUID, nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("quantity", sa.Numeric(10, 2), nullable=False),
        sa.Column("dose_id", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("occurred_at", TS, nullable=False),
        sa.Column("created_by", UUID, nullable=True),
        sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(f"kind IN {STOCK_KINDS}", name=op.f("ck_stock_movement_kind")),
        sa.CheckConstraint("kind = 'ajuste' OR quantity >= 0", name=op.f("ck_stock_movement_quantity")),
        _fk("stock_movement", "medication_id", "medication", "CASCADE"),
        _fk("stock_movement", "dose_id", "dose", "SET NULL"),
        _fk("stock_movement", "created_by", "account", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_movement")),
        sa.UniqueConstraint("dose_id", name=op.f("uq_stock_movement_dose_id")),
    )
    op.create_index(op.f("ix_stock_movement_medication_id"), "stock_movement", ["medication_id"])


def downgrade() -> None:
    for tabla in ("stock_movement", "dose", "medication_version", "medication"):
        op.drop_table(tabla)
