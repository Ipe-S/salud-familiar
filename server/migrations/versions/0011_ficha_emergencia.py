"""ficha de emergencia

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BLOOD_TYPES = ("O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-")


def upgrade() -> None:
    op.create_table(
        "emergency_card",
        sa.Column("member_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("blood_type", sa.Text(), nullable=True),
        sa.Column("allergies", sa.Text(), nullable=True),
        sa.Column("conditions", sa.Text(), nullable=True),
        sa.Column("implanted_devices", sa.Text(), nullable=True),
        sa.Column("contacts", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("lock_screen", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("lock_screen_fields", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"blood_type IS NULL OR blood_type IN {BLOOD_TYPES}", name=op.f("ck_emergency_card_blood_type")),
        sa.ForeignKeyConstraint(["member_id"], ["member.id"], name=op.f("fk_emergency_card_member_id_member"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["account.id"], name=op.f("fk_emergency_card_reviewed_by_account"),
                                ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("member_id", name=op.f("pk_emergency_card")),
    )


def downgrade() -> None:
    op.drop_table("emergency_card")
