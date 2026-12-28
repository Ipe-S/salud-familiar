"""familia: parentesco, previsión, seguros, centros, invitaciones, eliminación y avisos

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
TS = sa.DateTime(timezone=True)
CENTER_KINDS = (
    "cesfam", "cecosf", "posta", "sapu_sar", "cosam", "hospital",
    "crs_cdt", "clinica", "centro_privado", "laboratorio", "farmacia",
)


def _id() -> sa.Column:
    return sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False)


def _created_at() -> sa.Column:
    return sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False)


def _fk(table: str, column: str, target: str, ondelete: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([column], [f"{target}.id"], name=f"fk_{table}_{column}_{target}", ondelete=ondelete)


def upgrade() -> None:
    op.add_column("member", sa.Column("relationship", sa.Text(), server_default="sin indicar", nullable=False))
    op.alter_column("member", "relationship", server_default=None)

    op.create_table(
        "health_coverage",
        _id(),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("fonasa_tier", sa.Text(), nullable=True),
        sa.Column("isapre_name", sa.Text(), nullable=True),
        sa.Column("plan", sa.Text(), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        _created_at(),
        sa.CheckConstraint("kind IN ('fonasa', 'isapre', 'ffaa', 'particular', 'otra')", name="ck_health_coverage_kind"),
        sa.CheckConstraint("kind <> 'fonasa' OR fonasa_tier IN ('A', 'B', 'C', 'D')", name="ck_health_coverage_fonasa_tier"),
        sa.CheckConstraint("kind <> 'isapre' OR isapre_name IS NOT NULL", name="ck_health_coverage_isapre_name"),
        _fk("health_coverage", "member_id", "member", "CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_health_coverage"),
    )
    op.create_index("ix_health_coverage_member_id", "health_coverage", ["member_id"])

    op.create_table(
        "supplementary_insurance",
        _id(),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("insurer", sa.Text(), nullable=False),
        sa.Column("plan", sa.Text(), nullable=True),
        _created_at(),
        _fk("supplementary_insurance", "member_id", "member", "CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_supplementary_insurance"),
    )
    op.create_index("ix_supplementary_insurance_member_id", "supplementary_insurance", ["member_id"])

    op.create_table(
        "health_center",
        _id(),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("phone", sa.Text(), nullable=True),
        _created_at(),
        sa.CheckConstraint(f"kind IN {CENTER_KINDS}", name="ck_health_center_kind"),
        sa.PrimaryKeyConstraint("id", name="pk_health_center"),
    )
    op.create_table(
        "member_health_center",
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("center_id", UUID, nullable=False),
        _fk("member_health_center", "member_id", "member", "CASCADE"),
        sa.ForeignKeyConstraint(
            ["center_id"], ["health_center.id"], name="fk_member_health_center_center_id_health_center", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("member_id", "center_id", name="pk_member_health_center"),
    )
    op.create_index("ix_member_health_center_center_id", "member_health_center", ["center_id"])

    op.create_table(
        "invitation",
        _id(),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("code_hash", sa.Text(), nullable=False),
        sa.Column("created_by", UUID, nullable=True),
        sa.Column("expires_at", TS, nullable=False),
        sa.Column("used_at", TS, nullable=True),
        _created_at(),
        _fk("invitation", "member_id", "member", "CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["account.id"], name="fk_invitation_created_by_account", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_invitation"),
        sa.UniqueConstraint("code_hash", name="uq_invitation_code_hash"),
    )
    op.create_index("ix_invitation_member_id", "invitation", ["member_id"])

    op.create_table(
        "deletion_request",
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("code_hash", sa.Text(), nullable=False),
        sa.Column("requested_by", UUID, nullable=True),
        sa.Column("expires_at", TS, nullable=False),
        _fk("deletion_request", "member_id", "member", "CASCADE"),
        sa.ForeignKeyConstraint(
            ["requested_by"], ["account.id"], name="fk_deletion_request_requested_by_account", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("member_id", name="pk_deletion_request"),
    )

    op.create_table(
        "notice",
        _id(),
        sa.Column("account_id", UUID, nullable=False),
        sa.Column("member_id", UUID, nullable=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("read_at", TS, nullable=True),
        _created_at(),
        _fk("notice", "account_id", "account", "CASCADE"),
        _fk("notice", "member_id", "member", "CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_notice"),
        sa.UniqueConstraint("account_id", "member_id", "kind", name="uq_notice_account_id"),
    )
    op.create_index("ix_notice_member_id", "notice", ["member_id"])


def downgrade() -> None:
    for table in (
        "notice", "deletion_request", "invitation", "member_health_center",
        "health_center", "supplementary_insurance", "health_coverage",
    ):
        op.drop_table(table)
    op.drop_column("member", "relationship")
