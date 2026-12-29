"""documentos cifrados, páginas y vínculos

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
TS = sa.DateTime(timezone=True)
DOCUMENT_KINDS = ("receta", "orden", "interconsulta", "resultado", "informe", "epicrisis", "bono", "licencia",
                  "constancia_ges", "consentimiento", "vacuna", "otro")
DOCUMENT_LINKS = ("atencion", "receta", "caso_ges")


def _fk(table, column, target, ondelete):
    return sa.ForeignKeyConstraint([column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete)


def upgrade() -> None:
    op.create_table(
        "document",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("document_date", sa.Date(), nullable=True),
        sa.Column("center_id", UUID, nullable=True),
        sa.Column("uploaded_by", UUID, nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("ocr_status", sa.Text(), server_default="pendiente", nullable=False),
        sa.Column("deleted_at", TS, nullable=True),
        sa.Column("deleted_by", UUID, nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(f"kind IN {DOCUMENT_KINDS}", name=op.f("ck_document_kind")),
        _fk("document", "member_id", "member", "CASCADE"),
        _fk("document", "center_id", "health_center", "SET NULL"),
        _fk("document", "uploaded_by", "account", "SET NULL"),
        _fk("document", "deleted_by", "account", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document")),
    )
    for columna in ("member_id", "document_date", "deleted_at", "updated_at"):
        op.create_index(op.f(f"ix_document_{columna}"), "document", [columna])
    op.create_table(
        "document_page",
        sa.Column("document_id", UUID, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("mime", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column("storage_name", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["document.id"], name=op.f("fk_document_page_document_id_document"),
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("document_id", "number", name=op.f("pk_document_page")),
        sa.UniqueConstraint("storage_name", name=op.f("uq_document_page_storage_name")),
    )
    op.create_table(
        "document_link",
        sa.Column("document_id", UUID, nullable=False),
        sa.Column("target_kind", sa.Text(), nullable=False),
        sa.Column("target_id", UUID, nullable=False),
        sa.CheckConstraint(f"target_kind IN {DOCUMENT_LINKS}", name=op.f("ck_document_link_target_kind")),
        sa.ForeignKeyConstraint(["document_id"], ["document.id"], name=op.f("fk_document_link_document_id_document"),
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("document_id", "target_kind", "target_id", name=op.f("pk_document_link")),
    )


def downgrade() -> None:
    for tabla in ("document_link", "document_page", "document"):
        op.drop_table(tabla)
