"""recetas, retiros y catálogo de contactos

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-29
"""
from datetime import date, datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
TS = sa.DateTime(timezone=True)
ID = lambda: sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False)  # noqa: E731
PRESCRIPTION_KINDS = ("simple", "retenida", "cheque", "otra")
PICKUP_PLACES = ("cesfam", "hospital", "farmacia_comunal", "farmacia_privada", "punto_retiro", "despacho")
PICKUP_STATUSES = ("programado", "completo", "parcial", "sin_stock", "no_realizado")
CONTACT_KINDS = ("orientacion", "reclamo", "urgencia", "otro")
REVISADO = date(2026, 12, 29)

# Verificados en el sitio oficial de cada institución el 29-12-2026.
CONTACTOS = [
    ("Salud Responde", "orientacion", "600 360 7777", "https://saludresponde.minsal.cl/",
     "Orientación en salud del Ministerio de Salud, todos los días.", "https://saludresponde.minsal.cl/"),
    ("Fonasa", "orientacion", "600 360 3000", "https://www.fonasa.cl/",
     "Consultas sobre beneficios, tramos y trámites de Fonasa.", "https://sucursalserviciosweb.fonasa.cl/inicio/inicio"),
    ("Superintendencia de Salud", "reclamo", "600 836 9000", "https://www.supersalud.gob.cl/",
     "Reclamos sobre Fonasa, Isapres y garantías GES.", "https://www.supersalud.gob.cl/portal/w3-channel.html"),
    ("SAMU", "urgencia", "131", None,
     "Urgencias con riesgo vital. Gratis, las 24 horas.", "https://saludresponde.minsal.cl/fiestas-patrias-samu/"),
    ("Línea de prevención del suicidio", "urgencia", "*4141", None,
     "Atención psicológica gratuita las 24 horas, desde celulares.",
     "https://portalsaluddigital.minsal.cl/teleasistencia/4141-linea-prevencion-del-suicidio/"),
]


def _fk(table, column, target, ondelete):
    return sa.ForeignKeyConstraint([column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete)


def upgrade() -> None:
    op.create_table(
        "prescription", ID(),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("kind", sa.Text(), server_default="simple", nullable=False),
        sa.Column("issued_on", sa.Date(), nullable=False),
        sa.Column("expires_on", sa.Date(), nullable=False),
        sa.Column("center_id", UUID, nullable=True),
        sa.Column("deliveries", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(f"kind IN {PRESCRIPTION_KINDS}", name=op.f("ck_prescription_kind")),
        sa.CheckConstraint("deliveries > 0", name=op.f("ck_prescription_deliveries")),
        _fk("prescription", "member_id", "member", "CASCADE"),
        _fk("prescription", "center_id", "health_center", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prescription")),
    )
    op.create_index(op.f("ix_prescription_member_id"), "prescription", ["member_id"])
    op.create_index(op.f("ix_prescription_updated_at"), "prescription", ["updated_at"])
    op.create_table(
        "prescription_item",
        sa.Column("prescription_id", UUID, nullable=False),
        sa.Column("medication_id", UUID, nullable=False),
        sa.Column("quantity_per_delivery", sa.Numeric(10, 2), nullable=False),
        _fk("prescription_item", "prescription_id", "prescription", "CASCADE"),
        _fk("prescription_item", "medication_id", "medication", "CASCADE"),
        sa.PrimaryKeyConstraint("prescription_id", "medication_id", name=op.f("pk_prescription_item")),
    )
    op.create_table(
        "pickup", ID(),
        sa.Column("prescription_id", UUID, nullable=False),
        sa.Column("member_id", UUID, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("scheduled_on", sa.Date(), nullable=False),
        sa.Column("time_window", sa.Text(), nullable=True),
        sa.Column("place", sa.Text(), nullable=False),
        sa.Column("center_id", UUID, nullable=True),
        sa.Column("responsible_account_id", UUID, nullable=True),
        sa.Column("to_bring", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default="programado", nullable=False),
        sa.Column("follow_up_on", sa.Date(), nullable=True),
        sa.Column("resolved_at", TS, nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("created_at", TS, server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(f"place IN {PICKUP_PLACES}", name=op.f("ck_pickup_place")),
        sa.CheckConstraint(f"status IN {PICKUP_STATUSES}", name=op.f("ck_pickup_status")),
        _fk("pickup", "prescription_id", "prescription", "CASCADE"),
        _fk("pickup", "member_id", "member", "CASCADE"),
        _fk("pickup", "center_id", "health_center", "SET NULL"),
        _fk("pickup", "responsible_account_id", "account", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pickup")),
    )
    for columna in ("prescription_id", "member_id", "scheduled_on", "responsible_account_id", "updated_at"):
        op.create_index(op.f(f"ix_pickup_{columna}"), "pickup", [columna])
    op.create_table(
        "pickup_item",
        sa.Column("pickup_id", UUID, nullable=False),
        sa.Column("medication_id", UUID, nullable=False),
        sa.Column("expected", sa.Numeric(10, 2), nullable=False),
        sa.Column("received", sa.Numeric(10, 2), nullable=True),
        sa.Column("stock_movement_id", UUID, nullable=True),
        _fk("pickup_item", "pickup_id", "pickup", "CASCADE"),
        _fk("pickup_item", "medication_id", "medication", "CASCADE"),
        _fk("pickup_item", "stock_movement_id", "stock_movement", "SET NULL"),
        sa.PrimaryKeyConstraint("pickup_id", "medication_id", name=op.f("pk_pickup_item")),
    )
    contactos = op.create_table(
        "contact_channel", ID(),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("reviewed_on", sa.Date(), nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.CheckConstraint(f"kind IN {CONTACT_KINDS}", name=op.f("ck_contact_channel_kind")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contact_channel")),
    )
    ahora = datetime.now(timezone.utc)
    op.bulk_insert(contactos, [
        {"name": n, "kind": k, "phone": p, "url": u, "description": d, "source_url": f, "reviewed_on": REVISADO,
         "updated_at": ahora} for n, k, p, u, d, f in CONTACTOS
    ])


def downgrade() -> None:
    for tabla in ("contact_channel", "pickup_item", "pickup", "prescription_item", "prescription"):
        op.drop_table(tabla)
