"""avisos: cola de push y plazos de escalamiento por medicamento

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OUTBOX_STATUSES = ("pendiente", "enviado", "fallido", "sin_dispositivo")


def upgrade() -> None:
    op.add_column("medication", sa.Column("escalate_first_minutes", sa.Integer(), server_default=sa.text("30"), nullable=False))
    op.add_column("medication", sa.Column("escalate_next_minutes", sa.Integer(), server_default=sa.text("60"), nullable=False))
    op.create_table(
        "notification_outbox",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("unique_key", sa.Text(), nullable=False),
        sa.Column("critical", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("status", sa.Text(), server_default="pendiente", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(f"status IN {OUTBOX_STATUSES}", name=op.f("ck_notification_outbox_status")),
        sa.ForeignKeyConstraint(["account_id"], ["account.id"], name=op.f("fk_notification_outbox_account_id_account"),
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notification_outbox")),
        sa.UniqueConstraint("account_id", "unique_key", name=op.f("uq_notification_outbox_account_id")),
    )
    op.create_index(op.f("ix_notification_outbox_account_id"), "notification_outbox", ["account_id"])
    op.create_index(op.f("ix_notification_outbox_status"), "notification_outbox", ["status"])


def downgrade() -> None:
    op.drop_table("notification_outbox")
    op.drop_column("medication", "escalate_next_minutes")
    op.drop_column("medication", "escalate_first_minutes")
