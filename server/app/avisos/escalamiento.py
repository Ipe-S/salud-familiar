"""Escalamiento de tomas críticas sin confirmación (spec notifications, design D2).

El servidor no distingue entre "no tomó" y "tomó, pero el teléfono está sin red": el aviso siempre dice
"sin confirmación"."""

import uuid
from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.atenciones.rutas import _nombre_cuenta
from app.medicamentos import servicio as medicamentos
from app.models import AccessGrant, Account, Dose, Medication, Member, Notice

SIN_CONFIRMACION, CONFIRMADA = "toma_sin_confirmacion", "toma_confirmada"
TIPOS = (SIN_CONFIRMACION, CONFIRMADA)
VENTANA = timedelta(hours=24)


def cuidadores_en_orden(db: Session, member_id: uuid.UUID) -> list[uuid.UUID]:
    """El primero que recibió «gestionar» es el cuidador principal; el segundo, el siguiente."""
    filas = db.execute(select(AccessGrant.account_id, Account.status).join(Account, Account.id == AccessGrant.account_id)
                       .where(AccessGrant.member_id == member_id, AccessGrant.level == "gestionar")
                       .order_by(AccessGrant.created_at, AccessGrant.id)).all()
    return [cuenta for cuenta, estado in filas if estado == "activa"]


def _avisar(db: Session, cuenta: uuid.UUID, member_id: uuid.UUID, tipo: str, recurso: str) -> bool:
    return db.execute(insert(Notice).values(id=uuid.uuid4(), account_id=cuenta, member_id=member_id, kind=tipo,
                                            resource_id=recurso).on_conflict_do_nothing().returning(Notice.id)).first() is not None


def revisar(db: Session) -> int:
    t, creados = clock.now(), 0
    criticos = db.scalars(select(Medication).join(Member, Member.id == Medication.member_id).where(
        Medication.critical.is_(True), Medication.status == "activo", Member.archived_at.is_(None)))
    for med in criticos:
        for prevista in medicamentos.previstas(med, t - VENTANA, t):
            toma = db.get(Dose, prevista.id)
            if toma is not None and toma.status == "tomada":
                avisados = db.scalars(select(Notice.account_id).where(
                    Notice.kind == SIN_CONFIRMACION, Notice.resource_id.like(f"{prevista.id}:%")).distinct())
                for cuenta in avisados:
                    creados += _avisar(db, cuenta, med.member_id, CONFIRMADA, f"{prevista.id}:confirmada")
                continue
            if toma is not None and toma.status == "omitida":
                continue
            base = toma.postponed_until if toma is not None and toma.postponed_until else prevista.cuando
            cuidadores = cuidadores_en_orden(db, med.member_id)
            niveles = ((med.escalate_first_minutes, cuidadores[:1]), (med.escalate_next_minutes, cuidadores[1:2]))
            for nivel, (minutos, cuentas) in enumerate(niveles, start=1):
                if t >= base + timedelta(minutes=minutos):
                    for cuenta in cuentas:
                        creados += _avisar(db, cuenta, med.member_id, SIN_CONFIRMACION, f"{prevista.id}:{nivel}")
    db.commit()
    return creados


def mensaje(db: Session, tipo: str, recurso: str, nombre: str) -> str:
    toma_id = recurso.rsplit(":", 1)[0]
    med = db.get(Medication, uuid.UUID(toma_id.split(":")[0]))
    if med is None:
        return "Hay un aviso familiar."
    zona = ZoneInfo(med.timezone)
    prevista = next((p for p in medicamentos.previstas(med, clock.now() - VENTANA * 7, clock.now() + VENTANA)
                     if p.id == toma_id), None)
    hora = f" de las {prevista.cuando.astimezone(zona):%H:%M}" if prevista else ""
    if tipo == SIN_CONFIRMACION:
        return f"{nombre}: la toma de {med.name}{hora} está sin confirmación."
    toma = db.get(Dose, toma_id)
    quien = _nombre_cuenta(db, toma.registered_by) if toma else None
    cuando = f" a las {toma.registered_at.astimezone(zona):%H:%M}" if toma else ""
    return f"{nombre}: la toma de {med.name}{hora} ya fue confirmada" + (f" por {quien}" if quien else "") + f"{cuando}."
