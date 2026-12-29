import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.familia.servicio import Conflicto, NoEncontrado
from app.ges import catalogo
from app.models import Account, GesCase, GesProblem, GesStage, Member


def crear_caso(db: Session, cuenta: Account, member: Member, numero: int, notificado: date | None, notas: str | None,
               aseguradora: str | None = None, prestador: str | None = None, inicio: date | None = None) -> GesCase:
    version = catalogo.activa(db)
    if version is None or db.get(GesProblem, (version.version, numero)) is None:
        raise NoEncontrado
    caso = GesCase(id=uuid.uuid4(), member_id=member.id, catalog_version=version.version, problem_number=numero,
                   notified_on=notificado, notes=notas, insurer=aseguradora, provider=prestador, started_on=inicio,
                   status="activo", created_by=cuenta.id, version=1, updated_at=clock.now())
    db.add(caso)
    db.commit()
    return caso


def caso_de(db: Session, member: Member, caso_id: uuid.UUID) -> GesCase:
    caso = db.get(GesCase, caso_id)
    if caso is None or caso.member_id != member.id:
        raise NoEncontrado
    return caso


def _validar_plazo(fecha: date | None, origen: str | None) -> str | None:
    """La fecha límite viene de la documentación de la persona: sin origen no se acepta. Nunca se calcula."""
    origen = (origen or "").strip() or None
    if fecha is not None and origen is None:
        raise ValueError("Indica de dónde sale la fecha límite, por ejemplo «constancia GES del 10-01-2027».")
    return origen


def agregar_etapa(db: Session, caso: GesCase, tipo: str, descripcion: str | None, plazo: date | None, origen: str | None) -> GesStage:
    if caso.status != "activo":
        raise Conflicto("El caso está cerrado.")
    etapa = GesStage(id=uuid.uuid4(), case_id=caso.id, member_id=caso.member_id, kind=tipo, description=descripcion,
                     deadline=plazo, deadline_source=_validar_plazo(plazo, origen), version=1, updated_at=clock.now())
    db.add(etapa)
    caso.updated_at = clock.now()
    db.commit()
    return etapa


def etapa_de(db: Session, caso: GesCase, etapa_id: uuid.UUID) -> GesStage:
    etapa = db.get(GesStage, etapa_id)
    if etapa is None or etapa.case_id != caso.id:
        raise NoEncontrado
    return etapa


def actualizar_etapa(db: Session, etapa: GesStage, cambios: dict) -> GesStage:
    plazo = cambios.get("deadline", etapa.deadline)
    origen = cambios.get("deadline_source", etapa.deadline_source)
    cambios["deadline_source"] = _validar_plazo(plazo, origen)
    for campo, valor in cambios.items():
        setattr(etapa, campo, valor)
    etapa.version += 1
    etapa.updated_at = clock.now()
    db.commit()
    return etapa


def cerrar(db: Session, caso: GesCase) -> GesCase:
    caso.status, caso.updated_at = "cerrado", clock.now()
    caso.version += 1
    db.commit()
    return caso


def etapas(db: Session, caso: GesCase) -> list[GesStage]:
    return list(db.scalars(select(GesStage).where(GesStage.case_id == caso.id)
                           .order_by(GesStage.deadline.nulls_last(), GesStage.created_at)))
