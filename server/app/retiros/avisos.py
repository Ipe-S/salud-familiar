"""Avisos a los cuidadores: receta por vencer, retiro sin encargado y stock bajo (specs medication-pickups y medications)."""

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.familia import edad
from app.familia import servicio as familia
from app.medicamentos import servicio as medicamentos
from app.models import AccessGrant, Account, Medication, Member, Notice, Pickup, PickupItem, Prescription, PrescriptionItem

RECETA_POR_VENCER, RETIRO_SIN_ENCARGADO, STOCK_BAJO = "receta_por_vencer", "retiro_sin_encargado", "stock_bajo"
TIPOS = (RECETA_POR_VENCER, RETIRO_SIN_ENCARGADO, STOCK_BAJO)
ANTES_VENCER = timedelta(days=30)
ANTES_RETIRO = timedelta(days=2)


def cuidadores(db: Session, member: Member) -> set[uuid.UUID]:
    """Quienes gestionan al integrante, incluido el titular adulto."""
    cuentas = set(db.scalars(select(AccessGrant.account_id).where(
        AccessGrant.member_id == member.id, AccessGrant.level == "gestionar")))
    titular = db.scalar(select(Account.id).where(Account.member_id == member.id))
    if titular and familia.es_adulto(member):
        cuentas.add(titular)
    return {c for c in cuentas if db.get(Account, c).status == "activa"}


def _avisar(db: Session, member: Member, tipo: str, recurso: str) -> int:
    creados = 0
    for cuenta in cuidadores(db, member):
        fila = db.execute(insert(Notice).values(id=uuid.uuid4(), account_id=cuenta, member_id=member.id, kind=tipo,
                                                resource_id=recurso).on_conflict_do_nothing().returning(Notice.id)).first()
        creados += fila is not None
    return creados


def revisar(db: Session) -> int:
    t, creados = clock.now(), 0
    for member in db.scalars(select(Member).where(Member.archived_at.is_(None))):
        hoy = edad.hoy_en(member.timezone, t)
        recetas = db.scalars(select(Prescription).join(PrescriptionItem).join(Medication).where(
            Prescription.member_id == member.id, Medication.permanent.is_(True), Medication.status == "activo",
            Prescription.expires_on >= hoy, Prescription.expires_on - ANTES_VENCER <= hoy).distinct())
        for receta in recetas:
            creados += _avisar(db, member, RECETA_POR_VENCER, f"{receta.id}:{RECETA_POR_VENCER}")
        retiros = db.scalars(select(Pickup).where(
            Pickup.member_id == member.id, Pickup.status == "programado", Pickup.responsible_account_id.is_(None),
            Pickup.scheduled_on >= hoy, Pickup.scheduled_on - ANTES_RETIRO <= hoy))
        for retiro in retiros:
            creados += _avisar(db, member, RETIRO_SIN_ENCARGADO, f"{retiro.id}:{RETIRO_SIN_ENCARGADO}")
        for med in db.scalars(select(Medication).where(Medication.member_id == member.id, Medication.status == "activo",
                                                        Medication.permanent.is_(True))):
            dias = medicamentos.dias_restantes(med, medicamentos.stock(db, med))
            if dias is None or dias > med.low_stock_days:
                continue
            programado = db.scalar(select(Pickup.id).join(PickupItem).where(
                PickupItem.medication_id == med.id, Pickup.status == "programado", Pickup.scheduled_on >= hoy).limit(1))
            if programado is None:
                anio, semana, _ = hoy.isocalendar()
                creados += _avisar(db, member, STOCK_BAJO, f"{med.id}:{STOCK_BAJO}:{anio}-{semana:02d}")
    db.commit()
    return creados


def mensaje(db: Session, tipo: str, recurso_id: uuid.UUID, nombre: str) -> str:
    if tipo == RECETA_POR_VENCER:
        receta = db.get(Prescription, recurso_id)
        if receta:
            return (f"La receta de {nombre} vence el {receta.expires_on:%d-%m-%Y}. "
                    "Gestiona el control o la renovación a tiempo.")
    if tipo == RETIRO_SIN_ENCARGADO:
        retiro = db.get(Pickup, recurso_id)
        if retiro:
            return f"El retiro de medicamentos de {nombre} del {retiro.scheduled_on:%d-%m} no tiene encargado."
    if tipo == STOCK_BAJO:
        med = db.get(Medication, recurso_id)
        if med:
            dias = medicamentos.dias_restantes(med, medicamentos.stock(db, med))
            return f"A {nombre} le queda {med.name} para unos {dias} días y no hay un retiro programado."
    return "Hay un aviso familiar."
