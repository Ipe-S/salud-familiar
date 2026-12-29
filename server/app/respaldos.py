"""Registro de respaldos y avisos a los administradores cuando fallan o se atrasan."""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import clock
from app.models import Account, BackupRun, Notice

ATRASO_LOCAL = timedelta(hours=36)
ATRASO_EXTERNO = timedelta(days=7)
AVISO_FALLO = "respaldo_fallido"
AVISO_ATRASADO = "respaldo_atrasado"
AVISO_EXTERNO = "respaldo_externo_atrasado"


def avisar_administradores(db: Session, tipo: str) -> int:
    """Un aviso por administrador; no se repite mientras el anterior siga sin leer."""
    creados = 0
    for admin_id in db.scalars(select(Account.id).where(Account.is_admin.is_(True), Account.status == "activa")):
        pendiente = db.scalar(select(Notice.id).where(
            Notice.account_id == admin_id, Notice.kind == tipo, Notice.read_at.is_(None)))
        if pendiente is None:
            db.add(Notice(account_id=admin_id, member_id=None, kind=tipo))
            creados += 1
    db.commit()
    return creados


def registrar(db: Session, destino: str, ok: bool, tamano: int | None = None,
              integridad: bool | None = None, error: str | None = None) -> BackupRun:
    ejecucion = BackupRun(destination=destino, finished_at=clock.now(), ok=ok, size_bytes=tamano,
                          integrity_ok=integridad, error=error)
    db.add(ejecucion)
    db.commit()
    if not ok or integridad is False:
        avisar_administradores(db, AVISO_FALLO)
    return ejecucion


def ultimo_correcto(db: Session, destino: str):
    return db.scalar(select(func.max(BackupRun.finished_at)).where(
        BackupRun.destination == destino, BackupRun.ok.is_(True), BackupRun.integrity_ok.is_not(False)))


def revisar(db: Session) -> list[str]:
    """Lo llama el worker: avisa si no hay respaldo local en 36 horas o copia externa en 7 días."""
    t = clock.now()
    avisos = []
    for destino, limite, tipo in (("local", ATRASO_LOCAL, AVISO_ATRASADO), ("externo", ATRASO_EXTERNO, AVISO_EXTERNO)):
        ultimo = ultimo_correcto(db, destino)
        if ultimo is None or t - ultimo > limite:
            avisar_administradores(db, tipo)
            avisos.append(tipo)
    return avisos
