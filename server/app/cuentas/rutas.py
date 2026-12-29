import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.cuentas import esquemas, servicio
from app.cuentas.dependencias import NO_AUTENTICADO, SesionActual, administrador, sesion_actual
from app.deps import get_db

router = APIRouter(tags=["cuentas"])
DB = Annotated[Session, Depends(get_db)]
Actual = Annotated[SesionActual, Depends(sesion_actual)]

CREDENCIALES_INVALIDAS = HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos.")
DEMASIADOS_INTENTOS = HTTPException(
    status.HTTP_429_TOO_MANY_REQUESTS, "Demasiados intentos. Espera 15 minutos antes de volver a intentar."
)


def _sesion(tokens: servicio.Tokens) -> esquemas.Sesion:
    return esquemas.Sesion(
        token_acceso=tokens.access_token,
        token_renovacion=tokens.refresh_token,
        expira_en=tokens.expires_in,
        dispositivo_id=tokens.device_id,
    )


@router.post("/sesiones", summary="Ingresar desde un dispositivo")
def ingresar(datos: esquemas.Ingreso, db: DB) -> esquemas.Sesion:
    try:
        return _sesion(servicio.login(db, datos.usuario, datos.contrasena, datos.dispositivo))
    except servicio.Bloqueado:
        raise DEMASIADOS_INTENTOS from None
    except servicio.CredencialesInvalidas:
        raise CREDENCIALES_INVALIDAS from None


@router.post("/sesiones/renovar", summary="Renovar la sesión del dispositivo")
def renovar(datos: esquemas.Renovacion, db: DB) -> esquemas.Sesion:
    try:
        return _sesion(servicio.refresh(db, datos.token_renovacion))
    except servicio.SesionInvalida:
        raise NO_AUTENTICADO from None


@router.delete("/sesiones/actual", status_code=status.HTTP_204_NO_CONTENT, summary="Cerrar sesión en este dispositivo")
def salir(sesion: Actual, db: DB) -> Response:
    servicio.revoke_device(db, sesion.account, sesion.device.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/cuentas/yo", summary="Datos de la cuenta actual")
def cuenta_actual(sesion: Actual) -> esquemas.CuentaActual:
    a = sesion.account
    return esquemas.CuentaActual(id=a.id, usuario=a.username, administrador=a.is_admin, integrante_id=a.member_id)


@router.get("/dispositivos", summary="Dispositivos con sesión abierta")
def dispositivos(sesion: Actual, db: DB) -> list[esquemas.Dispositivo]:
    return [
        esquemas.Dispositivo(
            id=d.id, nombre=d.name, ultimo_uso=d.last_used_at, version_app=d.app_version, creado=d.created_at,
            actual=d.id == sesion.device.id
        )
        for d in servicio.list_devices(db, sesion.account)
    ]


@router.delete("/dispositivos/{dispositivo_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Cerrar la sesión de un dispositivo")
def revocar_dispositivo(dispositivo_id: uuid.UUID, sesion: Actual, db: DB) -> Response:
    try:
        servicio.revoke_device(db, sesion.account, dispositivo_id)
    except servicio.NoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dispositivo no encontrado.") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/recuperaciones", summary="Generar un código de recuperación para otra cuenta (administrador)")
def generar_recuperacion(
    datos: esquemas.SolicitudRecuperacion, sesion: Annotated[SesionActual, Depends(administrador)], db: DB
) -> esquemas.CodigoRecuperacion:
    try:
        codigo, vence = servicio.create_recovery_code(db, datos.usuario, created_by=sesion.account)
    except servicio.NoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cuenta no encontrada.") from None
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from None
    return esquemas.CodigoRecuperacion(codigo=codigo, vence=vence)


@router.post("/recuperaciones/usar", status_code=status.HTTP_204_NO_CONTENT, summary="Definir una contraseña nueva con un código")
def usar_recuperacion(datos: esquemas.UsoRecuperacion, db: DB) -> Response:
    try:
        servicio.recover(db, datos.usuario, datos.codigo, datos.contrasena_nueva)
    except servicio.ContrasenaInvalida as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from None
    except servicio.Bloqueado:
        raise DEMASIADOS_INTENTOS from None
    except servicio.CodigoInvalido:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El código no es válido o ya venció.") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/dispositivos/actual/push", status_code=status.HTTP_204_NO_CONTENT, summary="Registrar el token de push de este dispositivo")
def registrar_push(datos: esquemas.TokenPush, sesion: Actual, db: DB) -> Response:
    sesion.device.push_token = datos.token
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/dispositivos/actual/push", status_code=status.HTTP_204_NO_CONTENT, summary="Dejar de recibir push en este dispositivo")
def quitar_push(sesion: Actual, db: DB) -> Response:
    sesion.device.push_token = None
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
