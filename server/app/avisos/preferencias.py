"""Preferencias de aviso (spec notifications): tipos desactivados y horario de silencio. Los avisos críticos
(tomas y escalamientos) suenan durante el silencio salvo que la persona lo desactive expresamente."""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app import clock
from app.models import Account, NoticePreference

CRITICOS = {"toma_sin_confirmacion", "toma_confirmada", "telefono_sin_contacto"}
NO_DESACTIVABLES = CRITICOS | {"documento_danado", "respaldo_fallido", "respaldo_atrasado", "respaldo_externo_atrasado"}


def obtener(db: Session, cuenta_id) -> NoticePreference:
    return db.get(NoticePreference, cuenta_id) or NoticePreference(
        account_id=cuenta_id, quiet_start=None, quiet_end=None, timezone="America/Santiago", critical_in_quiet=True,
        disabled_kinds=[])


def en_silencio(p: NoticePreference, instante: datetime) -> bool:
    if p.quiet_start is None or p.quiet_end is None or p.quiet_start == p.quiet_end:
        return False
    hora = instante.astimezone(ZoneInfo(p.timezone)).time()
    if p.quiet_start < p.quiet_end:
        return p.quiet_start <= hora < p.quiet_end
    return hora >= p.quiet_start or hora < p.quiet_end  # cruza la medianoche, por ejemplo 22:00 a 07:00


def fin_silencio(p: NoticePreference, instante: datetime) -> datetime:
    local = instante.astimezone(ZoneInfo(p.timezone))
    fin = datetime.combine(local.date(), p.quiet_end, tzinfo=ZoneInfo(p.timezone))
    return fin if fin > local else fin + timedelta(days=1)


def entregar_desde(p: NoticePreference, tipo: str, instante: datetime) -> datetime | None:
    """Cuándo entregar un aviso; None si la persona desactivó ese tipo."""
    if tipo in p.disabled_kinds and tipo not in NO_DESACTIVABLES:
        return None
    if en_silencio(p, instante) and not (tipo in CRITICOS and p.critical_in_quiet):
        return fin_silencio(p, instante)
    return instante


def guardar(db: Session, cuenta: Account, inicio: time | None, fin: time | None, zona: str, criticos: bool,
            desactivados: list[str]) -> NoticePreference:
    if (inicio is None) != (fin is None):
        raise ValueError("Indica el inicio y el fin del horario de silencio, o ninguno.")
    bloqueados = sorted(set(desactivados) & NO_DESACTIVABLES)
    if bloqueados:
        raise ValueError("Los avisos de tomas críticas, de teléfonos sin contacto y de respaldos no se pueden desactivar.")
    p = db.get(NoticePreference, cuenta.id) or NoticePreference(account_id=cuenta.id)
    p.quiet_start, p.quiet_end, p.timezone, p.critical_in_quiet = inicio, fin, zona, criticos
    p.disabled_kinds, p.updated_at = sorted(set(desactivados)), clock.now()
    db.add(p)
    db.commit()
    return p
