"""Avisos de plazos GES (spec ges-tracking). Usan solo la fecha que ingresó la persona; nunca calculan un plazo."""

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.familia import edad
from app.models import ContactChannel, GesCase, GesProblem, GesStage, Member, Notice

PLAZO, VENCIDO = "ges_plazo", "ges_vencido"
TIPOS = (PLAZO, VENCIDO)
ANTES = (timedelta(days=10), timedelta(days=1))
ETAPAS = {"sospecha": "sospecha", "confirmacion": "confirmación diagnóstica", "diagnostico": "diagnóstico", "tratamiento": "tratamiento",
          "seguimiento": "seguimiento", "otra": "etapa"}


def revisar(db: Session) -> int:
    from app.retiros.avisos import cuidadores

    creados = 0
    pendientes = db.execute(select(GesStage, GesCase).join(GesCase, GesCase.id == GesStage.case_id).where(
        GesStage.deadline.is_not(None), GesStage.completed_on.is_(None), GesCase.status == "activo")).tuples()
    for etapa, caso in pendientes:
        member = db.get(Member, caso.member_id)
        if member.archived_at is not None:
            continue
        hoy = edad.hoy_en(member.timezone, clock.now())
        if hoy > etapa.deadline:
            tipo, recurso = VENCIDO, f"{etapa.id}:{VENCIDO}:{etapa.deadline}"
        elif any(hoy == etapa.deadline - antes for antes in ANTES):
            tipo, recurso = PLAZO, f"{etapa.id}:{PLAZO}:{etapa.deadline}:{(etapa.deadline - hoy).days}"
        else:
            continue
        for cuenta in cuidadores(db, member):
            fila = db.execute(insert(Notice).values(id=uuid.uuid4(), account_id=cuenta, member_id=member.id, kind=tipo,
                                                    resource_id=recurso).on_conflict_do_nothing().returning(Notice.id)).first()
            creados += fila is not None
    db.commit()
    return creados


def _canal(db: Session, nombre: str, respaldo: str) -> str:
    canal = db.scalar(select(ContactChannel).where(ContactChannel.name.ilike(f"%{nombre}%")).limit(1))
    return f"{canal.name} ({canal.phone})" if canal and canal.phone else respaldo


def reclamo(db: Session, aseguradora: str | None) -> str:
    canales = [_canal(db, "superintendencia", "la Superintendencia de Salud")]
    if aseguradora:
        canales.insert(0, _canal(db, aseguradora.strip(), aseguradora.strip()))
    return " o ".join(canales)


def mensaje(db: Session, tipo: str, recurso: str, nombre: str) -> str:
    etapa = db.get(GesStage, uuid.UUID(recurso.split(":")[0]))
    if etapa is None:
        return "Hay un aviso familiar."
    caso = db.get(GesCase, etapa.case_id)
    problema = db.get(GesProblem, (caso.catalog_version, caso.problem_number))
    que = f"{ETAPAS.get(etapa.kind, 'etapa')} de «{problema.name}»"
    fecha = etapa.deadline.strftime("%d-%m-%Y")
    if tipo == PLAZO:
        return f"{nombre}: la fecha límite de {que} es el {fecha}, según {etapa.deadline_source}."
    return (f"{nombre}: la fecha límite de {que} era el {fecha} y no está registrada como cumplida. "
            f"Verifica con {reclamo(db, caso.insurer)} y, si la garantía no se cumplió, reclama.")
