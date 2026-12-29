"""Ficha de emergencia (spec emergency-card). Un dato no registrado se muestra como "Sin información"."""

import re
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.familia import edad
from app.familia import servicio as familia
from app.familia.autorizacion import Contexto, authorize
from app.familia.servicio import Prohibido
from app.models import EMERGENCY_FIELDS, Account, EmergencyCard, HealthCoverage, Medication, Member, Notice

SIN_INFORMACION = "Sin información"
REVISION = timedelta(days=182)
SIN_REVISAR = "ficha_sin_revisar"
ETIQUETAS = {
    "edad": "Edad", "prevision": "Previsión", "grupo_sanguineo": "Grupo sanguíneo", "alergias": "Alergias",
    "condiciones": "Condiciones relevantes", "medicamentos": "Medicamentos vigentes", "dispositivos": "Dispositivos implantados",
}
PREVISIONES = {"fonasa": "Fonasa", "isapre": "Isapre", "capredena": "Capredena", "dipreca": "Dipreca", "sin_prevision": "Sin previsión"}
TELEFONO = re.compile(r"^\+?[0-9 ()-]{3,20}$")


def ficha(db: Session, member: Member) -> EmergencyCard:
    card = db.get(EmergencyCard, member.id)
    if card is None:
        db.execute(insert(EmergencyCard).values(member_id=member.id, version=1, updated_at=clock.now())
                   .on_conflict_do_nothing())
        db.commit()
        card = db.get(EmergencyCard, member.id)
    return card


def _edad(member: Member) -> str | None:
    if member.birth_date is None:
        return None
    hoy = edad.hoy_en(member.timezone, clock.now())
    anios = hoy.year - member.birth_date.year - ((hoy.month, hoy.day) < (member.birth_date.month, member.birth_date.day))
    return f"{anios} años"


def _prevision(db: Session, member: Member) -> str | None:
    p = db.scalars(select(HealthCoverage).where(HealthCoverage.member_id == member.id)
                   .order_by(HealthCoverage.start_date.desc(), HealthCoverage.created_at.desc())).first()
    if p is None:
        return None
    texto = PREVISIONES.get(p.kind, p.kind.capitalize())
    if p.fonasa_tier:
        texto += f" tramo {p.fonasa_tier}"
    if p.isapre_name:
        texto += f" {p.isapre_name}"
    return texto


def _medicamentos(db: Session, member: Member) -> str | None:
    meds = db.scalars(select(Medication).where(Medication.member_id == member.id, Medication.status == "activo")
                      .order_by(Medication.name))
    return "; ".join(f"{m.name} ({m.dose_text})" for m in meds) or None


def valores(db: Session, member: Member, card: EmergencyCard) -> dict[str, str | None]:
    return {
        "edad": _edad(member), "prevision": _prevision(db, member), "grupo_sanguineo": card.blood_type,
        "alergias": card.allergies, "condiciones": card.conditions, "medicamentos": _medicamentos(db, member),
        "dispositivos": card.implanted_devices,
    }


def campos(db: Session, member: Member, card: EmergencyCard, solo: list[str] | None = None) -> list[tuple[str, str, str]]:
    datos = valores(db, member, card)
    return [(c, ETIQUETAS[c], datos[c] or SIN_INFORMACION) for c in EMERGENCY_FIELDS if solo is None or c in solo]


def sin_revisar(card: EmergencyCard) -> bool:
    return card.reviewed_at is None or card.reviewed_at < clock.now() - REVISION


def actualizar(db: Session, card: EmergencyCard, datos: dict, version: int) -> EmergencyCard:
    if card.version != version:
        raise familia.Conflicto("Otra persona cambió la ficha mientras la editabas. Vuelve a abrirla.")
    for contacto in datos.get("contacts", card.contacts):
        if not TELEFONO.match(contacto.get("telefono", "")):
            raise ValueError("Revisa el teléfono de cada contacto de emergencia.")
    for campo, valor in datos.items():
        setattr(card, campo, valor.strip() or None if isinstance(valor, str) else valor)
    card.version += 1
    card.updated_at = clock.now()
    db.commit()
    return card


def confirmar(db: Session, cuenta: Account, card: EmergencyCard) -> EmergencyCard:
    card.reviewed_at, card.reviewed_by, card.updated_at = clock.now(), cuenta.id, clock.now()
    card.version += 1
    db.commit()
    return card


def puede_pantalla_bloqueada(db: Session, ctx: Contexto, member: Member) -> bool:
    """El titular adulto decide; si el integrante no tiene cuenta propia o es menor, decide su responsable."""
    if ctx.es_titular and ctx.integrante_adulto:
        return True
    return authorize(ctx, "gestionar") and not (ctx.integrante_tiene_cuenta and ctx.integrante_adulto)


def pantalla_bloqueada(db: Session, ctx: Contexto, member: Member, card: EmergencyCard, activa: bool, solo: list[str]) -> EmergencyCard:
    if not puede_pantalla_bloqueada(db, ctx, member):
        raise Prohibido
    if any(c not in EMERGENCY_FIELDS for c in solo):
        raise ValueError("Campo de la ficha no reconocido.")
    card.lock_screen, card.lock_screen_fields = activa, solo if activa else []
    card.version += 1
    card.updated_at = clock.now()
    db.commit()
    return card


def revisar(db: Session) -> int:
    """Avisa a los responsables cuando una ficha confirmada lleva 6 meses sin revisión."""
    from app.retiros.avisos import cuidadores

    creados = 0
    limite = clock.now() - REVISION
    for card in db.scalars(select(EmergencyCard).where(EmergencyCard.reviewed_at < limite)):
        member = db.get(Member, card.member_id)
        if member.archived_at is not None:
            continue
        for cuenta in cuidadores(db, member):
            fila = db.execute(insert(Notice).values(
                id=uuid.uuid4(), account_id=cuenta, member_id=member.id, kind=SIN_REVISAR,
                resource_id=f"{member.id}:{SIN_REVISAR}:{card.reviewed_at.date()}",
            ).on_conflict_do_nothing().returning(Notice.id)).first()
            creados += fila is not None
    db.commit()
    return creados
