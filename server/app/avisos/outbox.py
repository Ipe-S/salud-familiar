"""Cola de avisos push (design D1 y D2). FCM recibe solo un texto genérico y un identificador opaco."""

import json
import logging
import os
import urllib.error
import urllib.request
import uuid
from datetime import timedelta
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.avisos import preferencias
from app.models import Device, Notice, NotificationOutbox

log = logging.getLogger("avisos")
TITULO = "Salud Familiar"
TEXTO = "Hay un aviso familiar."
CRITICOS = {"toma_sin_confirmacion", "telefono_sin_contacto"}
MAX_INTENTOS = 8
RECIENTES = timedelta(days=2)


class TokenInvalido(Exception):
    pass


class Enviador(Protocol):
    def enviar(self, mensaje: dict) -> None: ...


def mensaje(entrada: NotificationOutbox, token: str) -> dict:
    """Lo único que sale de la casa. No incluir nombres, medicamentos, centros ni datos de salud."""
    return {"message": {
        "token": token,
        "notification": {"title": TITULO, "body": TEXTO},
        "data": {"tipo": "aviso", "ref": str(entrada.id)},
        "android": {"priority": "high" if entrada.critical else "normal"},
    }}


class EnviadorFcm:
    URL = "https://fcm.googleapis.com/v1/projects/{proyecto}/messages:send"

    def __init__(self, proyecto: str, credenciales: str):
        from google.oauth2 import service_account

        self.url = self.URL.format(proyecto=proyecto)
        self.cred = service_account.Credentials.from_service_account_file(
            credenciales, scopes=["https://www.googleapis.com/auth/firebase.messaging"])

    def enviar(self, mensaje_: dict) -> None:
        import google.auth.transport.requests

        if not self.cred.valid:
            self.cred.refresh(google.auth.transport.requests.Request())
        req = urllib.request.Request(self.url, data=json.dumps(mensaje_).encode(), method="POST", headers={
            "Authorization": f"Bearer {self.cred.token}", "Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=15).close()
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                raise TokenInvalido from None
            raise


def construir_enviador() -> Enviador | None:
    proyecto, credenciales = os.environ.get("FCM_PROYECTO"), os.environ.get("FCM_CREDENCIALES_FILE")
    if not (proyecto and credenciales and os.path.exists(credenciales)):
        return None
    return EnviadorFcm(proyecto, credenciales)


def encolar(db: Session) -> int:
    """Cada aviso nuevo genera un push por cuenta, una sola vez."""
    creados, preferencias_por_cuenta = 0, {}
    for n in db.scalars(select(Notice).where(Notice.read_at.is_(None), Notice.created_at >= clock.now() - RECIENTES)):
        if n.account_id not in preferencias_por_cuenta:
            preferencias_por_cuenta[n.account_id] = preferencias.obtener(db, n.account_id)
        p = preferencias_por_cuenta[n.account_id]
        cuando = preferencias.entregar_desde(p, n.kind, clock.now())
        if cuando is None:
            continue
        fila = db.execute(insert(NotificationOutbox).values(
            id=uuid.uuid4(), account_id=n.account_id, kind=n.kind, unique_key=f"aviso:{n.id}",
            critical=n.kind in CRITICOS, status="pendiente", attempts=0, next_attempt_at=cuando,
        ).on_conflict_do_nothing().returning(NotificationOutbox.id)).first()
        creados += fila is not None
    db.commit()
    return creados


def limpiar(db: Session) -> int:
    """Sin servicio de push (o con avisos ya viejos), la cola no crece sin fin: los avisos siguen en la app."""
    from sqlalchemy import delete

    r = db.execute(delete(NotificationOutbox).where(NotificationOutbox.created_at < clock.now() - timedelta(days=7)))
    db.commit()
    return r.rowcount


def entregar(db: Session, enviador: Enviador | None) -> int:
    if enviador is None:
        return 0
    t, enviados = clock.now(), 0
    pendientes = db.scalars(select(NotificationOutbox).where(
        NotificationOutbox.status == "pendiente", NotificationOutbox.next_attempt_at <= t).limit(200))
    for entrada in pendientes:
        dispositivos = list(db.scalars(select(Device).where(
            Device.account_id == entrada.account_id, Device.revoked_at.is_(None), Device.push_token.is_not(None))))
        if not dispositivos:
            entrada.status = "sin_dispositivo"
            continue
        ok = False
        for d in dispositivos:
            try:
                enviador.enviar(mensaje(entrada, d.push_token))
                ok = True
            except TokenInvalido:
                d.push_token = None
            except Exception as e:
                log.warning("falló un envío push: %s", type(e).__name__)
                entrada.last_error = type(e).__name__
        if ok:
            entrada.status, entrada.sent_at = "enviado", t
            enviados += 1
        else:
            entrada.attempts += 1
            entrada.status = "fallido" if entrada.attempts >= MAX_INTENTOS else "pendiente"
            entrada.next_attempt_at = t + timedelta(minutes=min(2 ** entrada.attempts, 60))
    db.commit()
    return enviados
