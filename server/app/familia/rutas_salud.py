import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.cuentas.dependencias import SesionActual, sesion_actual
from app.auditoria import registrar_acceso
from app.deps import get_db
from app.familia import esquemas as e
from app.familia import servicio
from app.familia.dependencias import Gestionar, Ver
from app.familia.rutas_integrantes import ERRORES, centro, error, prevision, seguro
from app.models import HealthCenter

router = APIRouter(tags=["previsión y centros"])
DB = Annotated[Session, Depends(get_db)]
Sesion = Annotated[SesionActual, Depends(sesion_actual)]


@router.get("/integrantes/{integrante_id}/prevision", summary="Previsión vigente primero, luego el historial")
def ver_prevision(a: Ver, db: DB) -> list[e.Prevision]:
    registrar_acceso(db, a.account.id, a.member.id, "prevision")
    return [prevision(c) for c in servicio.historial_prevision(db, a.member)]


@router.post("/integrantes/{integrante_id}/prevision", status_code=201, summary="Registrar un cambio de previsión")
def cambiar_prevision(datos: e.PrevisionNueva, a: Gestionar, db: DB) -> e.Prevision:
    try:
        c = servicio.agregar_prevision(db, a.member, kind=datos.tipo, fonasa_tier=datos.tramo, isapre_name=datos.isapre,
                                       plan=datos.plan, detail=datos.detalle, start_date=datos.desde)
    except ERRORES as exc:
        raise error(exc) from None
    return prevision(c)


@router.get("/integrantes/{integrante_id}/seguros", summary="Seguros complementarios")
def ver_seguros(a: Ver, db: DB) -> list[e.Seguro]:
    registrar_acceso(db, a.account.id, a.member.id, "seguros")
    return [seguro(s) for s in servicio.seguros(db, a.member)]


@router.post("/integrantes/{integrante_id}/seguros", status_code=201, summary="Agregar un seguro complementario")
def agregar_seguro(datos: e.SeguroNuevo, a: Gestionar, db: DB) -> e.Seguro:
    return seguro(servicio.agregar_seguro(db, a.member, datos.aseguradora, datos.plan))


@router.delete("/integrantes/{integrante_id}/seguros/{seguro_id}", status_code=204, summary="Quitar un seguro")
def quitar_seguro(seguro_id: uuid.UUID, a: Gestionar, db: DB) -> None:
    try:
        servicio.quitar_seguro(db, a.member, seguro_id)
    except ERRORES as exc:
        raise error(exc) from None
    return None


@router.get("/integrantes/{integrante_id}/centros", summary="Centros de salud del integrante")
def ver_centros(a: Ver, db: DB) -> list[e.Centro]:
    registrar_acceso(db, a.account.id, a.member.id, "centros")
    return [centro(c) for c in servicio.centros_de(db, a.member)]


@router.put("/integrantes/{integrante_id}/centros/{centro_id}", status_code=204, summary="Asociar un centro")
def asociar_centro(centro_id: uuid.UUID, a: Gestionar, db: DB) -> None:
    try:
        servicio.asociar_centro(db, a.member, centro_id)
    except ERRORES as exc:
        raise error(exc) from None
    return None


@router.delete("/integrantes/{integrante_id}/centros/{centro_id}", status_code=204, summary="Quitar un centro")
def desasociar_centro(centro_id: uuid.UUID, a: Gestionar, db: DB) -> None:
    try:
        servicio.desasociar_centro(db, a.member, centro_id)
    except ERRORES as exc:
        raise error(exc) from None
    return None


@router.get("/centros", summary="Centros de salud de la familia")
def listar_centros(_: Sesion, db: DB) -> list[e.Centro]:
    return [centro(c) for c in servicio.centros(db)]


@router.post("/centros", status_code=status.HTTP_201_CREATED, summary="Agregar un centro de salud")
def crear_centro(datos: e.CentroNuevo, _: Sesion, db: DB) -> e.Centro:
    return centro(servicio.guardar_centro(db, HealthCenter(
        name=datos.nombre.strip(), kind=datos.tipo, address=datos.direccion, phone=datos.telefono)))


@router.patch("/centros/{centro_id}", summary="Modificar un centro (se refleja en todos sus integrantes)")
def modificar_centro(centro_id: uuid.UUID, datos: e.CentroCambios, _: Sesion, db: DB) -> e.Centro:
    try:
        c = servicio.centro(db, centro_id)
    except ERRORES as exc:
        raise error(exc) from None
    campos = {"nombre": "name", "tipo": "kind", "direccion": "address", "telefono": "phone"}
    for k, v in datos.model_dump(exclude_unset=True).items():
        if v is not None or k in ("direccion", "telefono"):
            setattr(c, campos[k], v)
    return centro(servicio.guardar_centro(db, c))
