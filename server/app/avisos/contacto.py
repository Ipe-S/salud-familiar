"""Teléfono sin contacto (spec notifications, estado de los avisos): si el teléfono de un integrante con
medicamentos críticos no sincroniza en 24 horas, se avisa al cuidador principal."""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.avisos.escalamiento import cuidadores_en_orden
from app.models import Account, Device, Medication, Member, Notice

SIN_CONTACTO = "telefono_sin_contacto"
PLAZO = timedelta(hours=24)


def ultimo_contacto(db: Session, member_id: uuid.UUID) -> datetime | None:
    """Última vez que un teléfono activo de la cuenta del integrante habló con el servidor."""
    return db.scalar(select(func.max(Device.last_used_at)).join(Account, Account.id == Device.account_id).where(
        Account.member_id == member_id, Device.revoked_at.is_(None)))


def revisar(db: Session) -> int:
    t, creados = clock.now(), 0
    con_criticos = db.scalars(select(Member).join(Medication, Medication.member_id == Member.id).where(
        Medication.critical.is_(True), Medication.status == "activo", Member.archived_at.is_(None)).distinct())
    for member in con_criticos:
        contacto = ultimo_contacto(db, member.id)
        if contacto is None or contacto > t - PLAZO:
            continue  # sin cuenta propia no hay teléfono que vigilar
        for cuenta in cuidadores_en_orden(db, member.id)[:1]:
            fila = db.execute(insert(Notice).values(
                id=uuid.uuid4(), account_id=cuenta, member_id=member.id, kind=SIN_CONTACTO,
                resource_id=f"{member.id}:{SIN_CONTACTO}:{contacto.isoformat()}",
            ).on_conflict_do_nothing().returning(Notice.id)).first()
            creados += fila is not None
    db.commit()
    return creados
