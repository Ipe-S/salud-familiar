from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cuentas.dependencias import SesionActual, administrador, sesion_actual
from app.auditoria import registrar_acceso
from app.deps import get_db
from app.familia import esquemas as e
from app.familia import permisos, servicio
from app.familia.autorizacion import Contexto, Nivel, nivel
from app.familia.dependencias import Admin, Basico
from app.familia.run import RunInvalido
from app.models import Account, HealthCenter, HealthCoverage, Member, SupplementaryInsurance

router = APIRouter(prefix="/integrantes", tags=["integrantes"])
DB = Annotated[Session, Depends(get_db)]


def error(exc: Exception) -> HTTPException:
    if isinstance(exc, servicio.NoEncontrado):
        return HTTPException(status.HTTP_404_NOT_FOUND, "No encontrado.")
    if isinstance(exc, servicio.Prohibido):
        return HTTPException(status.HTTP_403_FORBIDDEN, "No tienes permiso para hacer esto.")
    if isinstance(exc, servicio.Conflicto):
        return HTTPException(status.HTTP_409_CONFLICT, str(exc))
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))


ERRORES = (servicio.NoEncontrado, servicio.Prohibido, ValueError)


def _acceso(ctx: Contexto) -> str:
    return {Nivel.GESTIONAR: "gestionar", Nivel.VER: "ver"}.get(nivel(ctx), "basico")


def basico(m: Member, ctx: Contexto) -> e.IntegranteBasico:
    return e.IntegranteBasico(id=m.id, nombre=m.name, parentesco=m.relationship, acceso=_acceso(ctx),
                              archivado=m.archived_at is not None)


def prevision(c: HealthCoverage) -> e.Prevision:
    return e.Prevision(id=c.id, tipo=c.kind, tramo=c.fonasa_tier, isapre=c.isapre_name, plan=c.plan,
                       detalle=c.detail, desde=c.start_date)


def seguro(s: SupplementaryInsurance) -> e.Seguro:
    return e.Seguro(id=s.id, aseguradora=s.insurer, plan=s.plan)


def centro(c: HealthCenter) -> e.Centro:
    return e.Centro(id=c.id, nombre=c.name, tipo=c.kind, direccion=c.address, telefono=c.phone)


@router.get("", summary="Integrantes visibles para la cuenta")
def listar(sesion: Annotated[SesionActual, Depends(sesion_actual)], db: DB) -> list[e.IntegranteBasico]:
    return [basico(m, ctx) for m, ctx in servicio.listar(db, sesion.account)]


@router.post("", status_code=status.HTTP_201_CREATED, summary="Registrar un integrante (administrador)")
def registrar(datos: e.IntegranteNuevo, sesion: Annotated[SesionActual, Depends(administrador)], db: DB) -> e.IntegranteBasico:
    try:
        m = permisos.registrar(db, responsable_id=datos.responsable_id, name=datos.nombre, birth_date=datos.nacimiento,
                               relationship=datos.parentesco, run=datos.run, timezone=datos.zona_horaria)
    except (*ERRORES, RunInvalido) as exc:
        raise error(exc) from None
    return basico(m, servicio.contexto(db, sesion.account, m))


@router.get("/{integrante_id}", summary="Ficha del integrante")
def ficha(a: Basico, db: DB) -> e.Ficha:
    m, ctx = a.member, a.ctx
    if _acceso(ctx) == "basico":
        vacios = dict.fromkeys(("nacimiento", "run", "zona_horaria", "tiene_cuenta", "prevision", "seguros", "centros"))
        return e.Ficha(**basico(m, ctx).model_dump(), **vacios)
    registrar_acceso(db, a.account.id, m.id, "ficha")
    historial = servicio.historial_prevision(db, m)
    return e.Ficha(
        **basico(m, ctx).model_dump(), nacimiento=m.birth_date, run=m.run, zona_horaria=m.timezone,
        tiene_cuenta=db.scalar(select(Account.id).where(Account.member_id == m.id)) is not None,
        prevision=prevision(historial[0]) if historial else None,
        seguros=[seguro(s) for s in servicio.seguros(db, m)],
        centros=[centro(c) for c in servicio.centros_de(db, m)],
    )


@router.patch("/{integrante_id}", summary="Modificar datos del integrante")
def modificar(datos: e.IntegranteCambios, a: Basico, db: DB) -> e.IntegranteBasico:
    campos = {"nombre": "name", "parentesco": "relationship", "nacimiento": "birth_date", "run": "run",
              "zona_horaria": "timezone"}
    cambios = {campos[k]: v for k, v in datos.model_dump(exclude_unset=True).items()}
    try:
        m = servicio.actualizar(db, a.member, a.ctx, cambios)
    except (*ERRORES, RunInvalido) as exc:
        raise error(exc) from None
    return basico(m, a.ctx)


@router.post("/{integrante_id}/archivar", status_code=204, summary="Archivar (administrador)")
def archivar(a: Admin, db: DB) -> None:
    permisos.archivar(db, a.member, True)
    return None


@router.post("/{integrante_id}/reactivar", status_code=204, summary="Quitar de archivados (administrador)")
def reactivar(a: Admin, db: DB) -> None:
    permisos.archivar(db, a.member, False)
    return None


@router.post("/{integrante_id}/eliminacion", summary="Paso 1 de la eliminación definitiva (administrador)")
def solicitar_eliminacion(a: Admin, db: DB) -> e.Eliminacion:
    try:
        codigo = permisos.solicitar_eliminacion(db, a.member, a.account)
    except ERRORES as exc:
        raise error(exc) from None
    return e.Eliminacion(codigo=codigo, vence=servicio.clock.now() + permisos.DELETION_TTL,
                         aviso="Esto borra al integrante, su cuenta y toda su información. Confirma con el código. "
                               + "Los respaldos anteriores la conservan hasta su vencimiento, como máximo 12 meses.")


@router.post("/{integrante_id}/eliminacion/confirmar", summary="Paso 2: confirmar la eliminación (administrador)")
def confirmar_eliminacion(datos: e.Confirmacion, a: Admin, db: DB) -> e.Resultado:
    try:
        permisos.confirmar_eliminacion(db, a.member, datos.codigo)
    except ERRORES as exc:
        raise error(exc) from None
    return e.Resultado(aviso=permisos.AVISO_RESPALDOS)
