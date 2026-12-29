import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.atenciones import esquemas as e
from app.atenciones import reglas, servicio
from app.auditoria import registrar_acceso
from app.cuentas.dependencias import SesionActual, sesion_actual
from app.deps import get_db
from app.familia import edad
from app.familia.dependencias import AccesoIntegrante, Gestionar, Ver
from app.familia.rutas_integrantes import ERRORES, error
from app.models import Account, CareEvent, Member, TherapySeries

router = APIRouter(tags=["atenciones"])
DB = Annotated[Session, Depends(get_db)]
BASE = "/integrantes/{integrante_id}/atenciones"
MAPA = {
    "tipo": "kind", "especialidad": "specialty", "centro_id": "center_id", "fecha": "starts_at",
    "duracion_minutos": "duration_minutes", "zona_horaria": "timezone", "modalidad": "modality",
    "profesional": "professional", "requiere_acompanante": "requires_companion", "preparacion": "preparation",
    "preparacion_desde": "preparation_starts_at", "llevar": "items_to_bring", "emitida": "issued_on",
    "sugerida": "due_on", "recordatorios_minutos": "reminder_minutes", "serie_id": "series_id",
}


def _nombre_cuenta(db: Session, cuenta_id) -> str | None:
    if cuenta_id is None:
        return None
    return db.scalar(select(Member.name).join(Account, Account.member_id == Member.id).where(Account.id == cuenta_id))


def atencion(db: Session, ev: CareEvent, member: Member) -> e.Atencion:
    hoy = edad.hoy_en(member.timezone, clock.now())
    return e.Atencion(
        id=ev.id, integrante_id=member.id, integrante=member.name, tipo=ev.kind, estado=ev.status,
        especialidad=ev.specialty, centro_id=ev.center_id, fecha=ev.starts_at, duracion_minutos=ev.duration_minutes,
        zona_horaria=ev.timezone, modalidad=ev.modality, profesional=ev.professional,
        requiere_acompanante=ev.requires_companion, acompanante_id=ev.companion_account_id,
        acompanante=_nombre_cuenta(db, ev.companion_account_id), preparacion=ev.preparation,
        preparacion_desde=ev.preparation_starts_at, llevar=ev.items_to_bring, emitida=ev.issued_on,
        dias_en_espera=reglas.dias_en_espera(ev.issued_on, hoy) if ev.status == "lista_espera" else None,
        sugerida=ev.due_on, recordatorios_minutos=ev.reminder_minutes, serie_id=ev.series_id, notas=ev.notes,
        resultado_esperado=ev.result_expected_on, resultado_recibido=ev.result_received_at, privado=ev.private,
        version=ev.version, actualizada=ev.updated_at,
    )


def _datos(modelo) -> dict:
    return {MAPA[k]: v for k, v in modelo.model_dump(exclude_unset=True).items() if k in MAPA}


def _conflictos(db: Session, member: Member, exc: Exception) -> JSONResponse:
    if isinstance(exc, servicio.VersionDistinta):
        db.rollback()
        actual = db.get(CareEvent, exc.actual.id)
        return JSONResponse(status_code=409, content=jsonable_encoder({
            "detail": "Otra persona cambió esta atención mientras la editabas. Revisa ambas versiones y elige cuál conservar.",
            "actual": atencion(db, actual, member)}))
    db.rollback()
    return JSONResponse(status_code=409, content=jsonable_encoder({
        "detail": "Esa persona ya acompaña otra atención a esa hora. Puedes continuar igual o elegir a otra persona.",
        "choques": [atencion(db, c, db.get(Member, c.member_id)) for c in exc.eventos]}))


def _evento(db: Session, a: AccesoIntegrante, atencion_id: uuid.UUID, accion="ver") -> CareEvent:
    try:
        return servicio.obtener(db, a.ctx, a.member, atencion_id, accion)
    except servicio.NoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Atención no encontrada.") from None


ERRORES_ATENCION = (*ERRORES, reglas.TransicionInvalida)


@router.get("/agenda", summary="Agenda familiar de los integrantes visibles")
def agenda(sesion: Annotated[SesionActual, Depends(sesion_actual)], db: DB,
           desde: AwareDatetime | None = None, hasta: AwareDatetime | None = None,
           integrante_id: uuid.UUID | None = None, tipo: e.TipoAtencion | None = None) -> list[e.Atencion]:
    desde = desde or clock.now()
    hasta = hasta or desde + timedelta(days=90)
    filas = servicio.agenda(db, sesion.account, desde, hasta, integrante_id, tipo)
    for member_id in {m.id for _, m in filas}:
        registrar_acceso(db, sesion.account.id, member_id, "agenda")
    return [atencion(db, ev, m) for ev, m in filas]


@router.get(BASE, summary="Atenciones del integrante")
def listar_atenciones(a: Ver, db: DB, pendientes: Annotated[bool, Query(description="Solo por agendar, en espera o con resultado pendiente")] = False) -> list[e.Atencion]:
    registrar_acceso(db, a.account.id, a.member.id, "atenciones")
    eventos = (servicio.pendientes(db, a.member, a.ctx) if pendientes
               else servicio.visibles(db, a.member, a.ctx, []))
    return [atencion(db, ev, a.member) for ev in eventos]


@router.post(BASE, status_code=201, summary="Registrar una atención", responses={409: {"model": e.ChoqueHorario}})
def crear_atencion(datos: e.AtencionNueva, a: Gestionar, db: DB):
    try:
        ev = servicio.crear(db, a.account, a.member, {**_datos(datos), "en_espera": datos.en_espera,
                                                      "companion_account_id": datos.acompanante_id}, datos.forzar)
    except servicio.Choque as exc:
        return _conflictos(db, a.member, exc)
    except ERRORES_ATENCION as exc:
        raise error(exc) from None
    return atencion(db, ev, a.member)


@router.get(BASE + "/{atencion_id}", summary="Detalle de una atención")
def detalle_atencion(atencion_id: uuid.UUID, a: Ver, db: DB) -> e.Atencion:
    ev = _evento(db, a, atencion_id)
    registrar_acceso(db, a.account.id, a.member.id, "atencion")
    return atencion(db, ev, a.member)


@router.patch(BASE + "/{atencion_id}", summary="Modificar una atención", responses={409: {"description": "Versión distinta o choque de horario"}})
def modificar_atencion(atencion_id: uuid.UUID, datos: e.AtencionCambios, a: Gestionar, db: DB):
    ev = _evento(db, a, atencion_id, "gestionar")
    try:
        ev = servicio.actualizar(db, a.member, ev, _datos(datos), datos.version, datos.forzar)
    except (servicio.VersionDistinta, servicio.Choque) as exc:
        return _conflictos(db, a.member, exc)
    except ERRORES_ATENCION as exc:
        raise error(exc) from None
    return atencion(db, ev, a.member)


@router.post(BASE + "/{atencion_id}/estado", summary="Cambiar el estado (confirmar, reprogramar, cancelar…)")
def cambiar_estado_atencion(atencion_id: uuid.UUID, datos: e.CambioEstadoAtencion, a: Gestionar, db: DB) -> e.Atencion:
    ev = _evento(db, a, atencion_id, "gestionar")
    try:
        ev = servicio.cambiar_estado(db, ev, datos.estado, datos.fecha)
    except ERRORES_ATENCION as exc:
        raise error(exc) from None
    return atencion(db, ev, a.member)


@router.post(BASE + "/{atencion_id}/cerrar", summary="Marcar como realizada, con resultados y próximo control")
def cerrar_atencion(atencion_id: uuid.UUID, datos: e.Cierre, a: Gestionar, db: DB) -> e.Cerrada:
    ev = _evento(db, a, atencion_id, "gestionar")
    try:
        ev, siguiente = servicio.cerrar(db, a.account, a.member, ev, datos.notas, datos.resultado_esperado,
                                        datos.proximo_control_meses)
    except ERRORES_ATENCION as exc:
        raise error(exc) from None
    return e.Cerrada(atencion=atencion(db, ev, a.member),
                     proximo_control=atencion(db, siguiente, a.member) if siguiente else None)


@router.post(BASE + "/{atencion_id}/resultado-recibido", summary="Marcar el resultado como recibido")
def resultado_recibido(atencion_id: uuid.UUID, a: Gestionar, db: DB) -> e.Atencion:
    return atencion(db, servicio.marcar_resultado_recibido(db, _evento(db, a, atencion_id, "gestionar")), a.member)


@router.put(BASE + "/{atencion_id}/acompanante", summary="Asignar o quitar el acompañante", responses={409: {"model": e.ChoqueHorario}})
def asignar_acompanante(atencion_id: uuid.UUID, datos: e.Acompanante, a: Gestionar, db: DB):
    ev = _evento(db, a, atencion_id, "gestionar")
    try:
        ev = servicio.asignar_acompanante(db, a.member, ev, datos.cuenta_id, datos.forzar)
    except servicio.Choque as exc:
        return _conflictos(db, a.member, exc)
    except ERRORES_ATENCION as exc:
        raise error(exc) from None
    return atencion(db, ev, a.member)


@router.post(BASE + "/{atencion_id}/acompanar", summary="Ofrecerse como acompañante", responses={409: {"model": e.ChoqueHorario}})
def acompanar(atencion_id: uuid.UUID, datos: e.Aceptar, a: Ver, db: DB):
    ev = _evento(db, a, atencion_id)
    if ev.companion_account_id not in (None, a.account.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta atención ya tiene acompañante.")
    try:
        ev = servicio.asignar_acompanante(db, a.member, ev, a.account.id, datos.forzar)
    except servicio.Choque as exc:
        return _conflictos(db, a.member, exc)
    return atencion(db, ev, a.member)


@router.put(BASE + "/{atencion_id}/privacidad", summary="Marcar como privada (solo el titular)")
def privacidad_atencion(atencion_id: uuid.UUID, datos: e.Privacidad, a: Gestionar, db: DB) -> e.Atencion:
    ev = _evento(db, a, atencion_id, "gestionar")
    try:
        ev = servicio.cambiar_privacidad(db, a.ctx, ev, datos.privado, datos.cuentas)
    except ERRORES as exc:
        raise error(exc) from None
    return atencion(db, ev, a.member)


def serie(db: Session, s: TherapySeries) -> e.Serie:
    realizadas, pendientes = servicio.avance(db, s)
    return e.Serie(id=s.id, tipo=s.kind, sesiones=s.sessions_prescribed, realizadas=realizadas,
                   pendientes=pendientes, notas=s.notes)


@router.get("/integrantes/{integrante_id}/series", summary="Series de terapia y su avance")
def series(a: Ver, db: DB) -> list[e.Serie]:
    filas = db.scalars(select(TherapySeries).where(TherapySeries.member_id == a.member.id)
                       .order_by(TherapySeries.created_at))
    return [serie(db, s) for s in filas]


@router.post("/integrantes/{integrante_id}/series", status_code=201, summary="Crear una serie de terapia")
def crear_serie(datos: e.SerieNueva, a: Gestionar, db: DB) -> e.Serie:
    return serie(db, servicio.crear_serie(db, a.member, datos.tipo, datos.sesiones, datos.notas))
