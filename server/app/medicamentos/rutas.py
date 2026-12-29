import uuid
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.atenciones.rutas import _nombre_cuenta
from app.auditoria import registrar_acceso
from app.deps import get_db
from app.familia.dependencias import Gestionar, Ver
from app.familia.rutas_familia import _textos
from app.familia.rutas_integrantes import ERRORES, error
from app.medicamentos import esquemas as e
from app.medicamentos import horarios, servicio, textos
from app.models import Dose, Medication, MedicationVersion

router = APIRouter(tags=["medicamentos"])
DB = Annotated[Session, Depends(get_db)]
BASE = "/integrantes/{integrante_id}/medicamentos"
ERRORES_MED = (*ERRORES, horarios.HorarioInvalido)


def _datos(t: e.TratamientoDatos) -> dict:
    return {
        "name": t.nombre.strip(), "active_ingredient": t.principio_activo, "presentation": t.presentacion,
        "dose_text": t.dosis.strip(), "units_per_dose": t.unidades_por_toma, "route": t.via, "critical": t.critico,
        "instructions": t.indicaciones, "schedule": t.horario.regla(), "timezone": t.zona_horaria,
        "starts_on": t.inicio, "ends_on": t.termino, "permanent": t.permanente, "low_stock_days": t.aviso_stock_dias,
        "escalate_first_minutes": t.escalar_minutos, "escalate_next_minutes": t.escalar_siguiente_minutos,
    }


def _resumen(med: Medication) -> str:
    return textos.resumen(med.name, med.dose_text, med.schedule, med.timezone, med.starts_on, med.ends_on,
                          med.route, med.instructions)


def tratamiento(db: Session, med: Medication) -> e.Tratamiento:
    cantidad = servicio.stock(db, med)
    return e.Tratamiento(
        id=med.id, integrante_id=med.member_id, nombre=med.name, principio_activo=med.active_ingredient,
        presentacion=med.presentation, dosis=med.dose_text, unidades_por_toma=med.units_per_dose, via=med.route,
        critico=med.critical, indicaciones=med.instructions, horario=e.Horario(**med.schedule),
        zona_horaria=med.timezone, inicio=med.starts_on, termino=med.ends_on, permanente=med.permanent,
        aviso_stock_dias=med.low_stock_days, escalar_minutos=med.escalate_first_minutes,
        escalar_siguiente_minutos=med.escalate_next_minutes, estado=med.status, motivo_estado=med.status_reason,
        resumen=_resumen(med), stock=cantidad, dias_restantes=servicio.dias_restantes(med, cantidad),
        version=med.version, actualizado=med.updated_at,
    )


def toma(db: Session, prevista, registro: Dose | None) -> e.Toma:
    return e.Toma(
        id=prevista.id if prevista else registro.id, prevista=prevista.cuando if prevista else registro.scheduled_at,
        estado=registro.status if registro else None, pospuesta_hasta=registro.postponed_until if registro else None,
        registrada_por=_nombre_cuenta(db, registro.registered_by) if registro else None,
        registrada=registro.registered_at if registro else None,
    )


def _med(db: Session, a, medicamento_id: uuid.UUID) -> Medication:
    try:
        return servicio.obtener(db, a.member, medicamento_id)
    except servicio.NoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Medicamento no encontrado.") from None


def _resumen_previo(datos: e.TratamientoDatos, zona: str) -> str:
    regla = horarios.validar(datos.horario.regla())
    return textos.resumen(datos.nombre, datos.dosis, regla, datos.zona_horaria or zona, datos.inicio,
                          datos.termino, datos.via, datos.indicaciones)


@router.post(BASE + "/resumen", summary="Resumen en lenguaje simple, sin guardar")
def resumen_medicamento(datos: e.TratamientoDatos, a: Gestionar) -> e.Resumen:
    try:
        return e.Resumen(resumen=_resumen_previo(datos, a.member.timezone))
    except horarios.HorarioInvalido as exc:
        raise error(exc) from None


@router.get(BASE, summary="Medicamentos del integrante, con stock")
def listar_medicamentos(a: Ver, db: DB, incluir_inactivos: bool = False) -> list[e.Tratamiento]:
    registrar_acceso(db, a.account.id, a.member.id, "medicamentos")
    q = select(Medication).where(Medication.member_id == a.member.id)
    if not incluir_inactivos:
        q = q.where(Medication.status == "activo")
    return [tratamiento(db, m) for m in db.scalars(q.order_by(Medication.name))]


@router.post(BASE, status_code=201, summary="Registrar un tratamiento (después de revisar el resumen)")
def crear_medicamento(datos: e.TratamientoNuevo, a: Gestionar, db: DB) -> e.Tratamiento:
    try:
        if not datos.confirmado:
            raise ValueError("Revisa el resumen y confirma antes de guardar: " + _resumen_previo(datos, a.member.timezone))
        return tratamiento(db, servicio.crear(db, a.account, a.member, _datos(datos)))
    except ERRORES_MED as exc:
        raise error(exc) from None


@router.get(BASE + "/{medicamento_id}", summary="Detalle de un medicamento")
def detalle_medicamento(medicamento_id: uuid.UUID, a: Ver, db: DB) -> e.Tratamiento:
    med = _med(db, a, medicamento_id)
    registrar_acceso(db, a.account.id, a.member.id, "medicamento")
    return tratamiento(db, med)


@router.put(BASE + "/{medicamento_id}", summary="Cambiar dosis u horario (guarda la versión anterior)")
def modificar_medicamento(medicamento_id: uuid.UUID, datos: e.TratamientoCambios, a: Gestionar, db: DB):
    med = _med(db, a, medicamento_id)
    try:
        if not datos.confirmado:
            raise ValueError("Revisa el resumen y confirma antes de guardar: " + _resumen_previo(datos, a.member.timezone))
        cambios = {k: v for k, v in _datos(datos).items() if v is not None or k in ("ends_on", "active_ingredient",
                                                                                     "presentation", "route", "instructions")}
        cambios["timezone"] = cambios.get("timezone") or med.timezone
        return tratamiento(db, servicio.actualizar(db, a.account, med, cambios, datos.version))
    except servicio.VersionDistinta as exc:
        db.rollback()
        return JSONResponse(status_code=409, content=jsonable_encoder({
            "detail": "Otra persona cambió este tratamiento mientras lo editabas. Revisa ambas versiones y elige cuál conservar.",
            "actual": tratamiento(db, db.get(Medication, exc.actual.id))}))
    except ERRORES_MED as exc:
        raise error(exc) from None


@router.post(BASE + "/{medicamento_id}/estado", summary="Suspender, terminar o reactivar")
def cambiar_estado_medicamento(medicamento_id: uuid.UUID, datos: e.CambioEstadoTratamiento, a: Gestionar, db: DB) -> e.Tratamiento:
    med = _med(db, a, medicamento_id)
    try:
        return tratamiento(db, servicio.cambiar_estado(db, a.account, med, datos.estado, datos.motivo))
    except ERRORES_MED as exc:
        raise error(exc) from None


@router.get(BASE + "/{medicamento_id}/versiones", summary="Versiones anteriores del tratamiento")
def versiones_medicamento(medicamento_id: uuid.UUID, a: Ver, db: DB) -> list[e.Version]:
    med = _med(db, a, medicamento_id)
    filas = db.scalars(select(MedicationVersion).where(MedicationVersion.medication_id == med.id)
                       .order_by(MedicationVersion.version.desc()))
    return [e.Version(version=v.version, datos=_textos(v.snapshot), cambiado_por=_nombre_cuenta(db, v.changed_by),
                      cambiado=v.changed_at) for v in filas]


@router.get(BASE + "/{medicamento_id}/stock", summary="Stock en casa y días que alcanza")
def ver_stock(medicamento_id: uuid.UUID, a: Ver, db: DB) -> e.Stock:
    med = _med(db, a, medicamento_id)
    cantidad = servicio.stock(db, med)
    return e.Stock(stock=cantidad, dias_restantes=servicio.dias_restantes(med, cantidad))


@router.post(BASE + "/{medicamento_id}/stock", status_code=201, summary="Registrar retiro, compra, ajuste o pérdida")
def mover_stock(medicamento_id: uuid.UUID, datos: e.MovimientoNuevo, a: Gestionar, db: DB) -> e.Stock:
    med = _med(db, a, medicamento_id)
    try:
        servicio.mover_stock(db, a.account, med, datos.tipo, datos.cantidad, datos.contada, datos.nota)
    except ERRORES_MED as exc:
        raise error(exc) from None
    return ver_stock(medicamento_id, a, db)


@router.get(BASE + "/{medicamento_id}/tomas", summary="Tomas previstas y su registro")
def ver_tomas(medicamento_id: uuid.UUID, a: Ver, db: DB, desde: AwareDatetime | None = None,
              hasta: AwareDatetime | None = None) -> list[e.Toma]:
    med = _med(db, a, medicamento_id)
    hoy = clock.now().astimezone(ZoneInfo(med.timezone)).replace(hour=0, minute=0, second=0, microsecond=0)
    desde, hasta = desde or hoy, hasta or hoy + servicio.HORIZONTE
    registrar_acceso(db, a.account.id, a.member.id, "tomas")
    return [toma(db, p, d) for p, d in servicio.tomas(db, med, desde, hasta)]


def _registrada(db: Session, med: Medication, registro: Dose) -> e.TomaRegistrada:
    omitida = registro.status == "omitida"
    return e.TomaRegistrada(toma=toma(db, None, registro), mensaje=textos.OMISION if omitida else None,
                            indicaciones=med.instructions if omitida else None)


def _ya_confirmada(db: Session, exc: servicio.TomaYaConfirmada, med: Medication) -> JSONResponse:
    t = exc.toma
    hora = t.registered_at.astimezone(ZoneInfo(med.timezone)).strftime("%H:%M")
    return JSONResponse(status_code=409, content=jsonable_encoder({
        "detail": f"Esta toma ya la confirmó {_nombre_cuenta(db, t.registered_by) or 'otra persona'} a las {hora}. "
                  "No se descontó stock otra vez.",
        "toma": toma(db, None, t)}))


@router.put(BASE + "/{medicamento_id}/tomas/{toma_id}", summary="Confirmar, posponer u omitir una toma",
            responses={409: {"description": "La toma ya fue confirmada por otra persona"}})
def registrar_toma(medicamento_id: uuid.UUID, toma_id: str, datos: e.RegistroToma, a: Gestionar, db: DB):
    med = _med(db, a, medicamento_id)
    try:
        registro, _ = servicio.registrar_toma(db, a.account, med, toma_id, datos.estado, datos.hasta)
    except servicio.TomaYaConfirmada as exc:
        return _ya_confirmada(db, exc, med)
    except servicio.NoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esa toma no corresponde al horario de este medicamento.") from None
    except ERRORES_MED as exc:
        raise error(exc) from None
    return _registrada(db, med, registro)


@router.post(BASE + "/{medicamento_id}/usos", status_code=201, summary="Registrar un uso (según necesidad)")
def registrar_uso(medicamento_id: uuid.UUID, datos: e.Uso, a: Gestionar, db: DB):
    med = _med(db, a, medicamento_id)
    try:
        registro, _ = servicio.registrar_uso(db, a.account, med, datos.hora)
    except servicio.TomaYaConfirmada as exc:
        return _ya_confirmada(db, exc, med)
    except ERRORES_MED as exc:
        raise error(exc) from None
    return _registrada(db, med, registro)
