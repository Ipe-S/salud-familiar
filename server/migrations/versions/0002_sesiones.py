"""sesiones: límite de intentos, tokens por dispositivo y códigos de recuperación

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
TS = sa.DateTime(timezone=True)


def _device_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["device_id"], ["device.id"], name=f"fk_{table}_device_id_device", ondelete="CASCADE"
    )


def upgrade() -> None:
    op.create_table(
        "login_throttle",
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("failed_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("locked_until", TS, nullable=True),
        sa.Column("updated_at", TS, nullable=False),
        sa.PrimaryKeyConstraint("key", name="pk_login_throttle"),
    )
    for table in ("access_token", "refresh_token"):
        extra = [sa.Column("used_at", TS, nullable=True)] if table == "refresh_token" else []
        op.create_table(
            table,
            sa.Column("token_hash", sa.Text(), nullable=False),
            sa.Column("device_id", UUID, nullable=False),
            sa.Column("expires_at", TS, nullable=False),
            *extra,
            _device_fk(table),
            sa.PrimaryKeyConstraint("token_hash", name=f"pk_{table}"),
        )
        op.create_index(f"ix_{table}_device_id", table, ["device_id"])
    op.create_table(
        "recovery_code",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("account_id", UUID, nullable=False),
        sa.Column("code_hash", sa.Text(), nullable=False),
        sa.Column("created_by", UUID, nullable=True),
        sa.Column("expires_at", TS, nullable=False),
        sa.Column("used_at", TS, nullable=True),
        sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"], ["account.id"], name="fk_recovery_code_account_id_account", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["account.id"], name="fk_recovery_code_created_by_account", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recovery_code"),
        sa.UniqueConstraint("code_hash", name="uq_recovery_code_code_hash"),
    )
    op.create_index("ix_recovery_code_account_id", "recovery_code", ["account_id"])


def downgrade() -> None:
    op.drop_table("recovery_code")
    op.drop_table("refresh_token")
    op.drop_table("access_token")
    op.drop_table("login_throttle")
