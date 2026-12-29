"""atenciones: series de terapia, atenciones, privacidad y avisos por registro

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
TS = sa.DateTime(timezone=True)
EVENT_KINDS = ("control", "consulta", "terapia", "examen", "procedimiento", "dental", "vacuna", "urgencia")
EVENT_STATUSES = (
    "por_agendar", "lista_espera", "agendada", "confirmada",
    "realizada", "inasistencia", "cancelada", "reprogramada",
)
SERIES_KINDS = ("kinesiologia", "fonoaudiologia", "terapia_ocupacional", "psicologia", "otra")


def _fk(table: str, column: str, target: str, ondelete: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete)


def upgrade() -> None:
    op.add_column("notice", sa.Column("resource_id", sa.Text(), nullable=True))
    op.drop_constraint("uq_notice_account_id", "notice", type_="unique")
    op.create_index("uq_notice_integrante", "notice", ["account_id", "member_id", "kind"], unique=True,
                    postgresql_where=sa.text("resource_id IS NULL AND member_id IS NOT NULL"))
    op.create_index("uq_notice_recurso", "notice", ["account_id", "kind", "resource_id"], unique=True,
                    postgresql_where=sa.text("resource_id IS NOT NULL"))

    op.create_table(
        "therapy_series",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("sessions_prescribed", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(f"kind IN {SERIES_KINDS}", name=op.f("ck_therapy_series_kind")),
        sa.CheckConstraint("sessions_prescribed > 0", name=op.f("ck_therapy_series_sessions_prescribed")),
        _fk("therapy_series", "member_id", "member", "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_therapy_series")),
    )
    op.create_index(op.f("ix_therapy_series_member_id"), "therapy_series", ["member_id"])

    op.create_table(
        "care_event",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("specialty", sa.Text(), nullable=True),
        sa.Column("center_id", UUID, nullable=True),
        sa.Column("starts_at", TS, nullable=True),
        sa.Column("duration_minutes", sa.Integer(), server_default=sa.text("60"), nullable=False),
        sa.Column("timezone", sa.Text(), server_default="America/Santiago", nullable=False),
        sa.Column("modality", sa.Text(), server_default="presencial", nullable=False),
        sa.Column("professional", sa.Text(), nullable=True),
        sa.Column("requires_companion", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("companion_account_id", UUID, nullable=True),
        sa.Column("preparation", sa.Text(), nullable=True),
        sa.Column("preparation_starts_at", TS, nullable=True),
        sa.Column("items_to_bring", sa.Text(), nullable=True),
        sa.Column("issued_on", sa.Date(), nullable=True),
        sa.Column("due_on", sa.Date(), nullable=True),
        sa.Column("reminder_minutes", postgresql.ARRAY(sa.Integer()), nullable=True),
        sa.Column("series_id", UUID, nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("result_expected_on", sa.Date(), nullable=True),
        sa.Column("result_received_at", TS, nullable=True),
        sa.Column("private", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_by", UUID, nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(f"kind IN {EVENT_KINDS}", name=op.f("ck_care_event_kind")),
        sa.CheckConstraint(f"status IN {EVENT_STATUSES}", name=op.f("ck_care_event_status")),
        sa.CheckConstraint("modality IN ('presencial', 'telemedicina')", name=op.f("ck_care_event_modality")),
        sa.CheckConstraint(
            "status NOT IN ('agendada', 'confirmada', 'reprogramada', 'realizada') OR starts_at IS NOT NULL",
            name=op.f("ck_care_event_starts_at"),
        ),
        sa.CheckConstraint("duration_minutes > 0", name=op.f("ck_care_event_duration_minutes")),
        _fk("care_event", "member_id", "member", "CASCADE"),
        _fk("care_event", "center_id", "health_center", "SET NULL"),
        _fk("care_event", "companion_account_id", "account", "SET NULL"),
        _fk("care_event", "series_id", "therapy_series", "SET NULL"),
        _fk("care_event", "created_by", "account", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_care_event")),
    )
    for columna in ("member_id", "starts_at", "companion_account_id", "series_id", "updated_at"):
        op.create_index(op.f(f"ix_care_event_{columna}"), "care_event", [columna])

    op.create_table(
        "care_event_share",
        sa.Column("event_id", UUID, nullable=False),
        sa.Column("account_id", UUID, nullable=False),
        sa.ForeignKeyConstraint(["event_id"], ["care_event.id"], name=op.f("fk_care_event_share_event_id_care_event"),
                                ondelete="CASCADE"),
        _fk("care_event_share", "account_id", "account", "CASCADE"),
        sa.PrimaryKeyConstraint("event_id", "account_id", name=op.f("pk_care_event_share")),
    )


def downgrade() -> None:
    op.drop_table("care_event_share")
    op.drop_table("care_event")
    op.drop_table("therapy_series")
    op.drop_index("uq_notice_recurso", table_name="notice")
    op.drop_index("uq_notice_integrante", table_name="notice")
    op.execute("DELETE FROM notice a USING notice b WHERE a.ctid > b.ctid AND a.account_id = b.account_id "
               "AND a.member_id IS NOT DISTINCT FROM b.member_id AND a.kind = b.kind")
    op.create_unique_constraint("uq_notice_account_id", "notice", ["account_id", "member_id", "kind"])
    op.drop_column("notice", "resource_id")
