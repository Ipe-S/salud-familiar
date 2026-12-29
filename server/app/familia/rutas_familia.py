import json
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import respaldos
from app.cuentas import servicio as cuentas
from app.cuentas.dependencias import SesionActual, sesion_actual
from app.cuentas.esquemas import Sesion
from app.cuentas.rutas import _sesion
from app.deps import get_db
from app.familia import esquemas as e
from app.familia import invitaciones, permisos
from app.familia.dependencias import Admin, Basico, Gestionar
from app.familia.autorizacion import puede_administrar_permisos
from app.familia.rutas_integrantes import ERRORES, error
from app.atenciones import servicio as atenciones_servicio
from app.atenciones import textos as atenciones_textos
from app.avisos import escalamiento
from app.avisos import preferencias
from app.ges import avisos as ges_avisos
from app.retiros import avisos as retiros_avisos
from app.familia import servicio as familia_servicio
from app.familia.autorizacion import authorize
from app.models import Account, AuditEvent, CareEvent, HealthCenter, Member

router = APIRouter(tags=["familia"])
DB = Annotated[Session, Depends(get_db)]
Actual = Annotated[SesionActual, Depends(sesion_actual)]


@router.get("/cuentas", summary="Cuentas de la familia, para elegir a quién dar permisos")
def cuentas_familia(_: Actual, db: DB) -> list[e.CuentaFamilia]:
    filas = db.execute(
        select(Account, Member).join(Member, Member.id == Account.member_id)
        .where(Account.status == "activa").order_by(Member.name)
    ).tuples()
    return [e.CuentaFamilia(id=a.id, usuario=a.username, nombre=m.name) for a, m in filas]


@router.get("/integrantes/{integrante_id}/permisos", summary="Quién puede ver o gestionar al integrante")
def ver_permisos(a: Basico, db: DB) -> list[e.Permiso]:
    if not puede_administrar_permisos(a.ctx):
        raise error(permisos.Prohibido())
    return [e.Permiso(cuenta_id=c.id, usuario=c.username, nombre=t.name, nivel=g.level)
            for g, c, t in permisos.permisos(db, a.member)]


@router.put("/integrantes/{integrante_id}/permisos/{cuenta_id}", status_code=204, summary="Dar o cambiar un permiso")
def otorgar(cuenta_id: uuid.UUID, datos: e.PermisoNuevo, a: Basico, db: DB) -> None:
    try:
        permisos.otorgar(db, a.member, a.ctx, cuenta_id, datos.nivel)
    except ERRORES as exc:
        raise error(exc) from None


@router.delete("/integrantes/{integrante_id}/permisos/{cuenta_id}", status_code=204, summary="Quitar un permiso")
def revocar(cuenta_id: uuid.UUID, a: Basico, db: DB) -> None:
    try:
        permisos.revocar(db, a.member, a.ctx, cuenta_id)
    except ERRORES as exc:
        raise error(exc) from None


@router.post("/integrantes/{integrante_id}/invitacion", summary="Invitar al integrante a crear su cuenta (administrador)")
def invitar(a: Admin, db: DB) -> e.Codigo:
    try:
        codigo, vence = invitaciones.invitar(db, a.member, a.account)
    except ERRORES as exc:
        raise error(exc) from None
    return e.Codigo(codigo=codigo, vence=vence)


@router.post("/invitaciones/usar", summary="Crear la cuenta con un código de invitación")
def usar_invitacion(datos: e.InvitacionUso, db: DB) -> Sesion:
    try:
        tokens = invitaciones.aceptar(db, datos.codigo, datos.usuario, datos.contrasena, datos.dispositivo)
    except invitaciones.InvitacionInvalida:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El código de invitación no es válido o ya venció.") from None
    except cuentas.UsuarioExiste as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    except cuentas.ContrasenaInvalida as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    return _sesion(tokens)


MENSAJES = {
    permisos.AVISO_MAYORIA: "{nombre} cumplió 18 años. Revisen juntos quién puede ver y gestionar su información.",
    respaldos.AVISO_FALLO: "Falló el último respaldo. Revisa el servidor y el disco de respaldo hoy mismo.",
    respaldos.AVISO_ATRASADO: "No hay un respaldo correcto en las últimas 36 horas. Revisa el servidor.",
    respaldos.AVISO_EXTERNO: "La copia fuera de casa tiene más de 7 días. Revisa el destino externo.",
    "ficha_sin_revisar": "La ficha de emergencia de {nombre} lleva más de 6 meses sin revisión. Confírmala o actualízala.",
    "documento_danado": "Un documento no pasó la verificación de integridad. Recupéralo desde el respaldo (docs/restauracion.md).",
    "telefono_sin_contacto": "El teléfono de {nombre} lleva más de 24 horas sin sincronizar y tiene medicamentos críticos. Llama para confirmar que esté bien y que la app siga activa.",
}


@router.get("/avisos", summary="Avisos de la cuenta")
def avisos(sesion: Actual, db: DB) -> list[e.Aviso]:
    p = preferencias.obtener(db, sesion.account.id)
    return [
        e.Aviso(id=n.id, tipo=n.kind, integrante_id=n.member_id, leido=n.read_at is not None, creado=n.created_at,
                mensaje=_mensaje(db, sesion.account, n, m), critico=n.kind in preferencias.CRITICOS)
        for n, m in permisos.avisos(db, sesion.account)[:200]
        if n.kind not in p.disabled_kinds or n.kind in preferencias.NO_DESACTIVABLES
    ]


@router.post("/avisos/{aviso_id}/leido", status_code=204, summary="Marcar un aviso como leído")
def marcar_leido(aviso_id: uuid.UUID, sesion: Actual, db: DB) -> None:
    try:
        permisos.marcar_leido(db, sesion.account, aviso_id)
    except ERRORES as exc:
        raise error(exc) from None


@router.get("/integrantes/{integrante_id}/historial", summary="Quién cambió o abrió la información del integrante")
def historial(a: Gestionar, db: DB, limite: Annotated[int, Query(ge=1, le=500)] = 100) -> list[e.EventoHistorial]:
    filas = db.execute(
        select(AuditEvent, Account.username).outerjoin(Account, Account.id == AuditEvent.account_id)
        .where(AuditEvent.member_id == a.member.id)
        .order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc()).limit(limite)
    ).tuples()
    return [e.EventoHistorial(fecha=ev.occurred_at, usuario=u, accion=ev.action, recurso=ev.resource,
                              recurso_id=ev.resource_id, antes=_textos(ev.old_values), despues=_textos(ev.new_values))
            for ev, u in filas]


def _mensaje(db: Session, cuenta: Account, n, m: Member | None) -> str:
    try:
        return _armar_mensaje(db, cuenta, n, m)
    except ValueError:
        return "Hay un aviso familiar."  # un aviso mal formado no debe romper la lista


def _armar_mensaje(db: Session, cuenta: Account, n, m: Member | None) -> str:
    if n.kind.startswith("atencion_") and n.resource_id and m is not None:
        ev = db.get(CareEvent, uuid.UUID(n.resource_id.split(":")[0]))
        if ev is None:
            return "La atención de este aviso ya no existe."
        if not authorize(familia_servicio.contexto(db, cuenta, m), "ver", atenciones_servicio.privacidad(db, ev)):
            return "Hay un aviso familiar."
        centro = db.get(HealthCenter, ev.center_id).name if ev.center_id else None
        return atenciones_textos.mensaje(n.kind, ev, m.name, centro)
    if n.kind in escalamiento.TIPOS and n.resource_id and m is not None:
        if not authorize(familia_servicio.contexto(db, cuenta, m), "ver"):
            return "Hay un aviso familiar."
        return escalamiento.mensaje(db, n.kind, n.resource_id, m.name)
    if n.kind in ges_avisos.TIPOS and n.resource_id and m is not None:
        if not authorize(familia_servicio.contexto(db, cuenta, m), "ver"):
            return "Hay un aviso familiar."
        return ges_avisos.mensaje(db, n.kind, n.resource_id, m.name)
    if n.kind in retiros_avisos.TIPOS and n.resource_id and m is not None:
        if not authorize(familia_servicio.contexto(db, cuenta, m), "ver"):
            return "Hay un aviso familiar."
        return retiros_avisos.mensaje(db, n.kind, uuid.UUID(n.resource_id.split(":")[0]), m.name)
    return MENSAJES.get(n.kind, "").format(nombre=m.name if m else "")


def _textos(valores: dict | None) -> dict[str, str | None] | None:
    if valores is None:
        return None
    return {k: v if v is None or isinstance(v, str) else json.dumps(v, ensure_ascii=False) for k, v in valores.items()}
