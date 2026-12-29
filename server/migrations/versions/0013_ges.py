"""seguimiento GES: catálogo versionado, casos y etapas con plazo ingresado

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-29
"""
import json
from datetime import date
from pathlib import Path
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
TS = sa.DateTime(timezone=True)
CATALOGO = Path(__file__).resolve().parents[2] / "app" / "ges" / "catalogos" / "ges-2025.json"


def _fk(table, column, target, ondelete):
    return sa.ForeignKeyConstraint([column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete)


def upgrade() -> None:
    versiones = op.create_table(
        "ges_catalog_version",
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("decree", sa.Text(), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("verified_on", sa.Date(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("loaded_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("version", name=op.f("pk_ges_catalog_version")),
    )
    problemas = op.create_table(
        "ges_problem",
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("link", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["version"], ["ges_catalog_version.version"], name=op.f("fk_ges_problem_version_ges_catalog_version"),
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("version", "number", name=op.f("pk_ges_problem")),
    )
    op.create_table(
        "ges_case",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("catalog_version", sa.Text(), nullable=False),
        sa.Column("problem_number", sa.Integer(), nullable=False),
        sa.Column("notified_on", sa.Date(), nullable=True),
        sa.Column("status", sa.Text(), server_default="activo", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", UUID, nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status IN ('activo', 'cerrado')", name=op.f("ck_ges_case_status")),
        sa.ForeignKeyConstraint(["catalog_version", "problem_number"], ["ges_problem.version", "ges_problem.number"],
                                name="fk_ges_case_problem"),
        _fk("ges_case", "member_id", "member", "CASCADE"),
        _fk("ges_case", "created_by", "account", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ges_case")),
    )
    op.create_index(op.f("ix_ges_case_member_id"), "ges_case", ["member_id"])
    op.create_index(op.f("ix_ges_case_updated_at"), "ges_case", ["updated_at"])
    op.create_table(
        "ges_stage",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("case_id", UUID, nullable=False),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("deadline", sa.Date(), nullable=True),
        sa.Column("deadline_source", sa.Text(), nullable=True),
        sa.Column("completed_on", sa.Date(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("kind IN ('confirmacion', 'diagnostico', 'tratamiento', 'seguimiento', 'otra')",
                           name=op.f("ck_ges_stage_kind")),
        sa.CheckConstraint("deadline IS NULL OR deadline_source IS NOT NULL", name=op.f("ck_ges_stage_deadline_source")),
        sa.ForeignKeyConstraint(["case_id"], ["ges_case.id"], name=op.f("fk_ges_stage_case_id_ges_case"), ondelete="CASCADE"),
        _fk("ges_stage", "member_id", "member", "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ges_stage")),
    )
    for columna in ("case_id", "member_id", "deadline"):
        op.create_index(op.f(f"ix_ges_stage_{columna}"), "ges_stage", [columna])

    datos = json.loads(CATALOGO.read_text(encoding="utf-8"))
    op.bulk_insert(versiones, [{"version": datos["version"], "decree": datos["decreto"],
                                "valid_from": date.fromisoformat(datos["vigente_desde"]), "source": datos["fuente"],
                                "verified_on": date.fromisoformat(datos["verificado"]), "active": True}])
    op.bulk_insert(problemas, [{"version": datos["version"], "number": p["numero"], "name": p["nombre"], "link": p["enlace"]}
                               for p in datos["problemas"]])


def downgrade() -> None:
    for tabla in ("ges_stage", "ges_case", "ges_problem", "ges_catalog_version"):
        op.drop_table(tabla)
