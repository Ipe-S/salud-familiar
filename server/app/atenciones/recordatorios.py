"""Qué recordar de cada atención, cuándo y a quién. Se calcula siempre desde el estado actual:
si la atención se reprograma, los recordatorios anteriores dejan de existir (spec care-events)."""

import uuid
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.atenciones import reglas
from app.atenciones.servicio import privacidad
from app.familia import servicio as familia
from app.familia.autorizacion import authorize
from app.models import AccessGrant, Account, CareEvent, Member, Notice

AVISO_ANTES_MIN = (7 * 24 * 60, 24 * 60, 3 * 60)
PREPARACION_ANTES = timedelta(hours=2)
SIN_ACOMPANANTE_ANTES = timedelta(days=3)
PROXIMO_CONTROL_ANTES = timedelta(days=30)
HORA_AVISO_DIARIO = time(9, 0)
VENTANA = timedelta(hours=24)

ATENCION, PREPARACION = "atencion_recordatorio", "atencion_preparacion"
SIN_ACOMPANANTE, RESULTADO, POR_AGENDAR = "atencion_sin_acompanante", "atencion_resultado", "atencion_por_agendar"
PARA_PACIENTE, PARA_CUIDADORES = "paciente", "cuidadores"


@dataclass(frozen=True)
class Recordatorio:
    tipo: str
    cuando: datetime
    para: str

    def clave(self, ev: CareEvent) -> str:
        return f"{ev.id}:{self.tipo}:{self.cuando.isoformat()}"


def _a_las_9(dia, zona: str) -> datetime:
    return datetime.combine(dia, HORA_AVISO_DIARIO, tzinfo=ZoneInfo(zona))


def planificar(ev: CareEvent) -> list[Recordatorio]:
    plan: list[Recordatorio] = []
    if ev.status in reglas.ACTIVOS and ev.starts_at is not None:
        for minutos in ev.reminder_minutes or AVISO_ANTES_MIN:
            plan.append(Recordatorio(ATENCION, ev.starts_at - timedelta(minutes=minutos), PARA_PACIENTE))
        if ev.preparation_starts_at is not None:
            plan.append(Recordatorio(PREPARACION, ev.preparation_starts_at - PREPARACION_ANTES, PARA_PACIENTE))
        if ev.requires_companion and ev.companion_account_id is None:
            plan.append(Recordatorio(SIN_ACOMPANANTE, ev.starts_at - SIN_ACOMPANANTE_ANTES, PARA_CUIDADORES))
    if ev.result_expected_on is not None and ev.result_received_at is None:
        plan.append(Recordatorio(RESULTADO, _a_las_9(ev.result_expected_on, ev.timezone), PARA_CUIDADORES))
    if ev.status == "por_agendar" and ev.due_on is not None:
        plan.append(Recordatorio(POR_AGENDAR, _a_las_9(ev.due_on, ev.timezone) - PROXIMO_CONTROL_ANTES,
                                 PARA_CUIDADORES))
    return plan


def destinatarios(db: Session, ev: CareEvent, para: str) -> set[uuid.UUID]:
    member = db.get(Member, ev.member_id)
    if para == PARA_PACIENTE:
        cuentas = set(db.scalars(select(Account.id).where(Account.member_id == ev.member_id)))
        if ev.companion_account_id:
            cuentas.add(ev.companion_account_id)
    else:
        cuentas = set(db.scalars(select(AccessGrant.account_id).where(
            AccessGrant.member_id == ev.member_id, AccessGrant.level == "gestionar")))
    priv = privacidad(db, ev)
    validas = set()
    for cuenta_id in cuentas:
        cuenta = db.get(Account, cuenta_id)
        if cuenta.status == "activa" and authorize(familia.contexto(db, cuenta, member), "ver", priv):
            validas.add(cuenta_id)
    return validas


def revisar(db: Session) -> int:
    """Lo llama el worker: crea los avisos cuyo momento llegó en las últimas 24 horas, una vez cada uno."""
    t = clock.now()
    creados = 0
    eventos = db.scalars(select(CareEvent).join(Member, Member.id == CareEvent.member_id).where(
        Member.archived_at.is_(None), CareEvent.status.not_in(("cancelada", "inasistencia"))))
    for ev in eventos:
        for r in planificar(ev):
            if not (t - VENTANA < r.cuando <= t):
                continue
            for cuenta_id in destinatarios(db, ev, r.para):
                fila = db.execute(insert(Notice).values(
                    id=uuid.uuid4(), account_id=cuenta_id, member_id=ev.member_id, kind=r.tipo,
                    resource_id=r.clave(ev)).on_conflict_do_nothing().returning(Notice.id)).first()
                creados += fila is not None
    db.commit()
    return creados
