import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app import clock
from app.atenciones import reglas
from app.familia import edad
from app.familia import servicio as familia
from app.familia.autorizacion import Accion, Contexto, Privacidad, authorize
from app.familia.servicio import Conflicto, NoEncontrado, Prohibido
from app.models import (
    EVENT_KINDS, Account, CareEvent, CareEventShare, HealthCenter, Member, Notice, TherapySeries,
)


class VersionDistinta(Exception):
    """Otra persona guardó un cambio antes: el cliente debe elegir qué conservar (design D4)."""

    def __init__(self, actual: CareEvent):
        self.actual = actual


class Choque(Exception):
    def __init__(self, eventos: list[CareEvent]):
        self.eventos = eventos


def privacidad(db: Session, ev: CareEvent) -> Privacidad:
    if not ev.private:
        return Privacidad()
    cuentas = db.scalars(select(CareEventShare.account_id).where(CareEventShare.event_id == ev.id))
    return Privacidad(privado=True, cuentas_permitidas=frozenset(cuentas))


def obtener(db: Session, ctx: Contexto, member: Member, evento_id: uuid.UUID, accion: Accion = "ver") -> CareEvent:
    ev = db.get(CareEvent, evento_id)
    if ev is None or ev.member_id != member.id or not authorize(ctx, accion, privacidad(db, ev)):
        raise NoEncontrado
    return ev


def _tocar(ev: CareEvent) -> None:
    ev.version = (ev.version or 0) + 1
    ev.updated_at = clock.now()


def _validar_referencias(db: Session, member: Member, datos: dict) -> None:
    if datos.get("kind") is not None and datos["kind"] not in EVENT_KINDS:
        raise ValueError("Tipo de atención no reconocido.")
    if datos.get("center_id") and db.get(HealthCenter, datos["center_id"]) is None:
        raise NoEncontrado
    if datos.get("series_id"):
        serie = db.get(TherapySeries, datos["series_id"])
        if serie is None or serie.member_id != member.id:
            raise NoEncontrado
    if "timezone" in datos and datos["timezone"] is not None:
        familia.validar_zona(datos["timezone"])


def choques(db: Session, cuenta_id: uuid.UUID, inicio: datetime | None, minutos: int, excluir: uuid.UUID | None) -> list[CareEvent]:
    if inicio is None:
        return []
    fin = inicio + timedelta(minutes=minutos)
    otros = db.scalars(select(CareEvent).where(
        CareEvent.companion_account_id == cuenta_id,
        CareEvent.status.in_(reglas.ACTIVOS),
        CareEvent.id != (excluir or uuid.uuid4()),
        CareEvent.starts_at < fin,
    ))
    return [o for o in otros if o.starts_at + timedelta(minutes=o.duration_minutes) > inicio]


def _validar_acompanante(db: Session, member: Member, ev: CareEvent, cuenta_id: uuid.UUID, forzar: bool) -> None:
    cuenta = db.get(Account, cuenta_id)
    if cuenta is None or cuenta.status != "activa":
        raise NoEncontrado
    if not authorize(familia.contexto(db, cuenta, member), "ver", privacidad(db, ev)):
        raise Conflicto("Esa persona no tiene acceso a la información de este integrante.")
    encontrados = choques(db, cuenta_id, ev.starts_at, ev.duration_minutes, ev.id)
    if encontrados and not forzar:
        raise Choque(encontrados)


def crear(db: Session, cuenta: Account, member: Member, datos: dict, forzar: bool = False) -> CareEvent:
    _validar_referencias(db, member, datos)
    en_espera = datos.pop("en_espera", False)
    estado = datos.pop("status", None) or reglas.estado_inicial(datos.get("starts_at") is not None, en_espera)
    if estado in reglas.FINALES or estado == "reprogramada":
        raise ValueError("Una atención nueva no puede partir en ese estado.")
    if estado in reglas.CON_FECHA and datos.get("starts_at") is None:
        raise reglas.TransicionInvalida("Indica la fecha y la hora de la atención.")
    if estado == "lista_espera" and datos.get("issued_on") is None:
        datos["issued_on"] = edad.hoy_en(member.timezone, clock.now())
    datos.setdefault("timezone", member.timezone)
    companion = datos.pop("companion_account_id", None)
    ev = CareEvent(id=uuid.uuid4(), member_id=member.id, status=estado, created_by=cuenta.id,
                   version=1, updated_at=clock.now(), **{k: v for k, v in datos.items() if v is not None})
    ev.duration_minutes = ev.duration_minutes or 60
    if companion:
        _validar_acompanante(db, member, ev, companion, forzar)
        ev.companion_account_id = companion
    db.add(ev)
    db.commit()
    return ev


def actualizar(db: Session, member: Member, ev: CareEvent, cambios: dict, version: int, forzar: bool = False) -> CareEvent:
    if ev.version != version:
        raise VersionDistinta(ev)
    _validar_referencias(db, member, cambios)
    if "starts_at" in cambios and cambios["starts_at"] != ev.starts_at and ev.status in reglas.ACTIVOS:
        if cambios["starts_at"] is None:
            raise reglas.TransicionInvalida("Una atención agendada necesita fecha y hora.")
        ev.status = "reprogramada"
    companion = cambios.pop("companion_account_id", ev.companion_account_id)
    for campo, valor in cambios.items():
        setattr(ev, campo, valor)
    if companion and companion != ev.companion_account_id or (companion and "starts_at" in cambios):
        _validar_acompanante(db, member, ev, companion, forzar)
    ev.companion_account_id = companion
    _tocar(ev)
    db.commit()
    return ev


def cambiar_estado(db: Session, ev: CareEvent, nuevo: str, starts_at: datetime | None = None) -> CareEvent:
    if nuevo == "reprogramada" and (starts_at is None or starts_at == ev.starts_at):
        raise reglas.TransicionInvalida("Para reprogramar indica la nueva fecha y hora.")
    reglas.validar_transicion(ev.status, nuevo, (starts_at or ev.starts_at) is not None)
    if starts_at is not None:
        ev.starts_at = starts_at
    ev.status = nuevo
    _tocar(ev)
    db.commit()
    return ev


def cerrar(db: Session, cuenta: Account, member: Member, ev: CareEvent, notas: str | None,
           resultado_esperado, proximo_control_meses: int | None) -> tuple[CareEvent, CareEvent | None]:
    reglas.validar_transicion(ev.status, "realizada", ev.starts_at is not None)
    ev.status, ev.notes, ev.result_expected_on = "realizada", notas, resultado_esperado
    _tocar(ev)
    siguiente = None
    if proximo_control_meses:
        hoy = edad.hoy_en(member.timezone, clock.now())
        siguiente = CareEvent(
            id=uuid.uuid4(), member_id=member.id, kind="control", status="por_agendar",
            specialty=ev.specialty, center_id=ev.center_id, timezone=ev.timezone, modality=ev.modality,
            due_on=reglas.sumar_meses(hoy, proximo_control_meses), created_by=cuenta.id,
            duration_minutes=60, version=1, updated_at=clock.now(),
        )
        db.add(siguiente)
    db.commit()
    return ev, siguiente


def marcar_resultado_recibido(db: Session, ev: CareEvent) -> CareEvent:
    ev.result_received_at = clock.now()
    _tocar(ev)
    db.commit()
    return ev


def asignar_acompanante(db: Session, member: Member, ev: CareEvent, cuenta_id: uuid.UUID | None, forzar: bool) -> CareEvent:
    if cuenta_id is not None:
        _validar_acompanante(db, member, ev, cuenta_id, forzar)
    ev.companion_account_id = cuenta_id
    _tocar(ev)
    if cuenta_id is not None:
        # Alguien acompaña: el aviso "sin acompañante" se cierra para todos.
        db.query(Notice).filter(Notice.kind == "atencion_sin_acompanante", Notice.read_at.is_(None),
                                Notice.resource_id.like(f"{ev.id}:%")).update(
            {Notice.read_at: clock.now()}, synchronize_session=False)
    db.commit()
    return ev


def cambiar_privacidad(db: Session, ctx: Contexto, ev: CareEvent, privado: bool, cuentas: list[uuid.UUID]) -> CareEvent:
    if not (ctx.es_titular and ctx.integrante_adulto):
        raise Prohibido
    ev.private = privado
    db.execute(delete(CareEventShare).where(CareEventShare.event_id == ev.id))
    if privado:
        db.add_all(CareEventShare(event_id=ev.id, account_id=c) for c in set(cuentas))
    _tocar(ev)
    db.commit()
    return ev


def crear_serie(db: Session, member: Member, kind: str, sesiones: int, notas: str | None) -> TherapySeries:
    serie = TherapySeries(id=uuid.uuid4(), member_id=member.id, kind=kind, sessions_prescribed=sesiones,
                          notes=notas, version=1, updated_at=clock.now())
    db.add(serie)
    db.commit()
    return serie


def avance(db: Session, serie: TherapySeries) -> tuple[int, int]:
    realizadas = db.scalar(select(func.count()).select_from(CareEvent).where(
        CareEvent.series_id == serie.id, CareEvent.status == "realizada")) or 0
    return realizadas, max(serie.sessions_prescribed - realizadas, 0)


def visibles(db: Session, member: Member, ctx: Contexto, filtro) -> list[CareEvent]:
    eventos = db.scalars(select(CareEvent).where(CareEvent.member_id == member.id, *filtro)
                         .order_by(CareEvent.starts_at.nulls_last(), CareEvent.due_on, CareEvent.created_at))
    return [ev for ev in eventos if authorize(ctx, "ver", privacidad(db, ev))]


def agenda(db: Session, cuenta: Account, desde: datetime, hasta: datetime, integrante_id=None, tipo=None):
    filtro = [CareEvent.starts_at >= desde, CareEvent.starts_at < hasta, CareEvent.status != "cancelada"]
    if tipo:
        filtro.append(CareEvent.kind == tipo)
    resultado = []
    for member, ctx in familia.listar(db, cuenta):
        if (integrante_id and member.id != integrante_id) or not authorize(ctx, "ver"):
            continue
        resultado += [(ev, member) for ev in visibles(db, member, ctx, filtro)]
    return sorted(resultado, key=lambda par: par[0].starts_at)


def pendientes(db: Session, member: Member, ctx: Contexto) -> list[CareEvent]:
    sin_fecha = CareEvent.status.in_(("por_agendar", "lista_espera"))
    resultado = CareEvent.result_expected_on.is_not(None) & CareEvent.result_received_at.is_(None)
    return visibles(db, member, ctx, [or_(sin_fecha, resultado)])
