"""Escrituras idempotentes con la cabecera `Idempotency-Key` (design D4, spec offline-sync).

La primera solicitud reserva la clave; al terminar se guarda su respuesta. Un reenvío con la misma clave
recibe esa respuesta sin repetir el cambio, aunque la conexión se haya cortado antes de recibirla."""

from datetime import timedelta

from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.cuentas import seguridad
from app.db import get_engine
from app.models import AccessToken, IdempotencyKey

METODOS = {"POST", "PUT", "PATCH", "DELETE"}
CABECERA = "Idempotency-Key"
EN_CURSO_MAX = timedelta(seconds=60)
VIGENCIA = timedelta(days=7)


def _dispositivo(token: str):
    with Session(get_engine()) as db:
        return db.scalar(select(AccessToken.device_id).where(AccessToken.token_hash == seguridad.token_hash(token)))


def _reservar(device_id, clave: str, metodo: str, ruta: str):
    t = clock.now()
    with Session(get_engine()) as db:
        nueva = db.execute(insert(IdempotencyKey).values(
            device_id=device_id, key=clave, method=metodo, path=ruta, created_at=t,
        ).on_conflict_do_nothing().returning(IdempotencyKey.key)).first()
        if nueva:
            db.commit()
            return "reservada"
        fila = db.execute(select(IdempotencyKey).where(IdempotencyKey.device_id == device_id,
                                                       IdempotencyKey.key == clave).with_for_update()).scalar_one()
        if (fila.method, fila.path) != (metodo, ruta):
            return "distinta"
        if fila.status_code is None:
            if fila.created_at > t - EN_CURSO_MAX:
                return "en_curso"
            fila.created_at = t  # la solicitud anterior se interrumpió sin terminar: se toma de nuevo
            db.commit()
            return "reservada"
        return Response(content=fila.body, status_code=fila.status_code, media_type=fila.content_type,
                        headers={"Idempotent-Replay": "true"})


def _guardar(device_id, clave: str, estado: int, tipo: str | None, cuerpo: bytes) -> None:
    with Session(get_engine()) as db:
        fila = db.get(IdempotencyKey, (device_id, clave))
        fila.status_code, fila.content_type, fila.body = estado, tipo, cuerpo
        db.commit()


def _liberar(device_id, clave: str) -> None:
    with Session(get_engine()) as db:
        db.execute(delete(IdempotencyKey).where(IdempotencyKey.device_id == device_id, IdempotencyKey.key == clave,
                                                IdempotencyKey.status_code.is_(None)))
        db.commit()


def limpiar(db: Session) -> None:
    db.execute(delete(IdempotencyKey).where(IdempotencyKey.created_at < clock.now() - VIGENCIA))
    db.commit()


async def middleware(request: Request, call_next):
    clave = request.headers.get(CABECERA)
    autorizacion = request.headers.get("Authorization", "")
    if not clave or request.method not in METODOS or not autorizacion.startswith("Bearer "):
        return await call_next(request)
    if len(clave) > 100:
        return JSONResponse({"detail": "La clave de idempotencia es demasiado larga."}, status_code=400)
    device_id = await run_in_threadpool(_dispositivo, autorizacion[7:])
    if device_id is None:
        return await call_next(request)
    estado = await run_in_threadpool(_reservar, device_id, clave, request.method, request.url.path)
    if isinstance(estado, Response):
        return estado
    if estado == "en_curso":
        return JSONResponse({"detail": "Esta solicitud ya se está procesando. Reintenta en unos segundos."},
                            status_code=409, headers={"Retry-After": "5"})
    if estado == "distinta":
        return JSONResponse({"detail": "Esa clave de idempotencia ya se usó para otra solicitud."}, status_code=422)
    try:
        respuesta = await call_next(request)
    except Exception:
        await run_in_threadpool(_liberar, device_id, clave)
        raise
    cuerpo = b"".join([parte async for parte in respuesta.body_iterator])
    if respuesta.status_code < 500:
        await run_in_threadpool(_guardar, device_id, clave, respuesta.status_code,
                                respuesta.headers.get("content-type"), cuerpo)
    else:
        await run_in_threadpool(_liberar, device_id, clave)
    cabeceras = {k: v for k, v in respuesta.headers.items() if k.lower() != "content-length"}
    return Response(content=cuerpo, status_code=respuesta.status_code, headers=cabeceras)
