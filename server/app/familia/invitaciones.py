from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import clock
from app.cuentas import seguridad
from app.cuentas import servicio as cuentas
from app.familia.servicio import Conflicto
from app.models import Account, Invitation, Member

INVITATION_TTL = timedelta(hours=48)


class InvitacionInvalida(Exception):
    pass


def _tiene_cuenta(db: Session, member: Member) -> bool:
    return db.scalar(select(Account.id).where(Account.member_id == member.id)) is not None


def invitar(db: Session, member: Member, admin: Account) -> tuple[str, datetime]:
    if member.archived_at is not None:
        raise Conflicto("El integrante está archivado.")
    if _tiene_cuenta(db, member):
        raise Conflicto("El integrante ya tiene una cuenta.")
    t = clock.now()
    db.execute(update(Invitation).where(Invitation.member_id == member.id, Invitation.used_at.is_(None)).values(used_at=t))
    codigo = seguridad.new_recovery_code()
    vence = t + INVITATION_TTL
    db.add(Invitation(member_id=member.id, code_hash=seguridad.token_hash(seguridad.normalize_code(codigo)),
                      created_by=admin.id, expires_at=vence))
    db.commit()
    return codigo, vence


def aceptar(db: Session, codigo: str, usuario: str, contrasena: str, dispositivo: str) -> cuentas.Tokens:
    """Ante un código inválido no se revela nada de la familia: ni el integrante ni si el código existió."""
    t = clock.now()
    inv = db.scalar(select(Invitation).where(
        Invitation.code_hash == seguridad.token_hash(seguridad.normalize_code(codigo))).with_for_update())
    member = db.get(Member, inv.member_id) if inv else None
    if (inv is None or inv.used_at is not None or inv.expires_at <= t
            or member.archived_at is not None or _tiene_cuenta(db, member)):
        db.rollback()
        raise InvitacionInvalida
    cuentas.validate_password(contrasena)
    if cuentas.find_account(db, usuario):
        raise cuentas.UsuarioExiste("Ese nombre de usuario ya está en uso. Elige otro.")
    db.add(Account(username=cuentas.normalize_username(usuario), password_hash=seguridad.hash_password(contrasena),
                   member_id=member.id, status="activa"))
    inv.used_at = t
    db.commit()
    return cuentas.login(db, usuario, contrasena, dispositivo)
