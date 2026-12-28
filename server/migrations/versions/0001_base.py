"""base: integrantes, cuentas, permisos, dispositivos e historial

Revision ID: 0001
Revises:
Create Date: 2026-12-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
NOW = sa.text("now()")


def _id() -> sa.Column:
    return sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False)


def _created_at() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False)


def upgrade() -> None:
    op.create_table(
        "member",
        _id(),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("birth_date", sa.Date(), nullable=False),
        sa.Column("run", sa.Text(), nullable=True),
        sa.Column("timezone", sa.Text(), server_default="America/Santiago", nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        _created_at(),
        sa.PrimaryKeyConstraint("id", name="pk_member"),
        sa.UniqueConstraint("run", name="uq_member_run"),
    )
    op.create_table(
        "account",
        _id(),
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("is_admin", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("status", sa.Text(), server_default="activa", nullable=False),
        _created_at(),
        sa.CheckConstraint("status IN ('activa', 'desactivada')", name="ck_account_status"),
        sa.ForeignKeyConstraint(["member_id"], ["member.id"], name="fk_account_member_id_member"),
        sa.PrimaryKeyConstraint("id", name="pk_account"),
        sa.UniqueConstraint("member_id", name="uq_account_member_id"),
        sa.UniqueConstraint("username", name="uq_account_username"),
    )
    op.create_table(
        "access_grant",
        _id(),
        sa.Column("account_id", UUID, nullable=False),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("level", sa.Text(), nullable=False),
        _created_at(),
        sa.CheckConstraint("level IN ('ver', 'gestionar')", name="ck_access_grant_level"),
        sa.ForeignKeyConstraint(
            ["account_id"], ["account.id"], name="fk_access_grant_account_id_account", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["member_id"], ["member.id"], name="fk_access_grant_member_id_member", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_access_grant"),
        sa.UniqueConstraint("account_id", "member_id", name="uq_access_grant_account_id"),
    )
    op.create_index("ix_access_grant_member_id", "access_grant", ["member_id"])
    op.create_table(
        "device",
        _id(),
        sa.Column("account_id", UUID, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("push_token", sa.Text(), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        _created_at(),
        sa.ForeignKeyConstraint(
            ["account_id"], ["account.id"], name="fk_device_account_id_account", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_device"),
    )
    op.create_index("ix_device_account_id", "device", ["account_id"])
    op.create_table(
        "audit_event",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("account_id", UUID, nullable=True),
        sa.Column("member_id", UUID, nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("resource", sa.Text(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_audit_event"),
    )
    op.create_index("ix_audit_event_member_id", "audit_event", ["member_id"])


def downgrade() -> None:
    op.drop_table("audit_event")
    op.drop_table("device")
    op.drop_table("access_grant")
    op.drop_table("account")
    op.drop_table("member")
