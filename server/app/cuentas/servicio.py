import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.cuentas import seguridad
from app.models import AccessToken, Account, Device, LoginThrottle, Member, RecoveryCode, RefreshToken

MAX_FAILED = 5
LOCK_FOR = timedelta(minutes=15)
ACCESS_TTL = timedelta(minutes=15)
REFRESH_TTL = timedelta(days=60)
RECOVERY_TTL = timedelta(hours=1)
LAST_USED_RESOLUTION = timedelta(minutes=5)


class CredencialesInvalidas(Exception):
    pass


class Bloqueado(Exception):
    pass


class SesionInvalida(Exception):
    pass


class CodigoInvalido(Exception):
    pass


class NoEncontrado(Exception):
    pass


class ContrasenaInvalida(ValueError):
    pass


class UsuarioExiste(ValueError):
    pass


@dataclass(frozen=True)
class Tokens:
    access_token: str
    refresh_token: str
    expires_in: int
    device_id: uuid.UUID


def normalize_username(username: str) -> str:
    return username.strip().lower()


def validate_password(password: str) -> None:
    if not seguridad.MIN_PASSWORD <= len(password) <= seguridad.MAX_PASSWORD:
        raise ContrasenaInvalida(
            f"La contraseña debe tener entre {seguridad.MIN_PASSWORD} y {seguridad.MAX_PASSWORD} caracteres."
        )


def find_account(db: Session, username: str) -> Account | None:
    return db.scalar(select(Account).where(Account.username == normalize_username(username)))


def create_account(
    db: Session, *, username: str, password: str, name: str, birth_date: date, relationship: str, is_admin: bool = False
) -> Account:
    validate_password(password)
    if find_account(db, username):
        raise UsuarioExiste("Ese nombre de usuario ya está en uso.")
    member = Member(name=name, birth_date=birth_date, relationship=relationship)
    db.add(member)
    db.flush()
    account = Account(
        username=normalize_username(username),
        password_hash=seguridad.hash_password(password),
        member_id=member.id,
        is_admin=is_admin,
        status="activa",
    )
    db.add(account)
    db.commit()
    return account


def set_status(db: Session, username: str, status: str) -> Account:
    account = find_account(db, username)
    if account is None:
        raise NoEncontrado
    account.status = status
    if status != "activa":
        _revoke_all(db, account.id, clock.now())
    db.commit()
    return account


# --- Límite de intentos ---


def _throttle(db: Session, key: str, t: datetime) -> LoginThrottle:
    db.execute(insert(LoginThrottle).values(key=key, failed_count=0, updated_at=t).on_conflict_do_nothing())
    th = db.execute(select(LoginThrottle).where(LoginThrottle.key == key).with_for_update()).scalar_one()
    if th.locked_until is not None and th.locked_until <= t:
        th.failed_count, th.locked_until = 0, None
    if th.locked_until is not None:
        db.commit()
        raise Bloqueado
    return th


def _register_failure(db: Session, th: LoginThrottle, t: datetime) -> None:
    th.failed_count += 1
    th.updated_at = t
    if th.failed_count >= MAX_FAILED:
        th.locked_until = t + LOCK_FOR
    db.commit()


def _clear_throttle(db: Session, key: str) -> None:
    db.execute(delete(LoginThrottle).where(LoginThrottle.key == key))


# --- Sesiones por dispositivo ---


def _issue(db: Session, device: Device, t: datetime) -> Tokens:
    access, refresh = seguridad.new_token(), seguridad.new_token()
    db.add(AccessToken(token_hash=seguridad.token_hash(access), device_id=device.id, expires_at=t + ACCESS_TTL))
    db.add(RefreshToken(token_hash=seguridad.token_hash(refresh), device_id=device.id, expires_at=t + REFRESH_TTL))
    return Tokens(access, refresh, int(ACCESS_TTL.total_seconds()), device.id)


def _revoke(db: Session, device: Device, t: datetime) -> None:
    if device.revoked_at is None:
        device.revoked_at = t
    db.execute(delete(AccessToken).where(AccessToken.device_id == device.id))
    db.execute(delete(RefreshToken).where(RefreshToken.device_id == device.id))


def _revoke_all(db: Session, account_id: uuid.UUID, t: datetime) -> None:
    for device in db.scalars(select(Device).where(Device.account_id == account_id, Device.revoked_at.is_(None))):
        _revoke(db, device, t)


def login(db: Session, username: str, password: str, device_name: str) -> Tokens:
    t = clock.now()
    key = "login:" + normalize_username(username)
    th = _throttle(db, key, t)
    account = find_account(db, username)
    if account is None:
        seguridad.burn_time(password)
    ok = account is not None and seguridad.verify_password(account.password_hash, password)
    if not ok or account.status != "activa":
        _register_failure(db, th, t)
        raise CredencialesInvalidas
    _clear_throttle(db, key)
    if seguridad.needs_rehash(account.password_hash):
        account.password_hash = seguridad.hash_password(password)
    device = Device(account_id=account.id, name=device_name, last_used_at=t)
    db.add(device)
    db.flush()
    tokens = _issue(db, device, t)
    db.commit()
    return tokens


def refresh(db: Session, refresh_token: str) -> Tokens:
    t = clock.now()
    rt = db.get(RefreshToken, seguridad.token_hash(refresh_token), with_for_update=True)
    if rt is None:
        raise SesionInvalida
    device = db.get(Device, rt.device_id, with_for_update=True)
    if rt.used_at is not None:
        # Un token ya usado solo vuelve si alguien lo copió: se cierra la sesión del dispositivo.
        _revoke(db, device, t)
        db.commit()
        raise SesionInvalida
    account = db.get(Account, device.account_id)
    if device.revoked_at is not None or rt.expires_at <= t or account.status != "activa":
        raise SesionInvalida
    rt.used_at = t
    device.last_used_at = t
    tokens = _issue(db, device, t)
    db.commit()
    return tokens


def authenticate(db: Session, access_token: str, version: str | None = None) -> tuple[Account, Device]:
    t = clock.now()
    row = db.execute(
        select(AccessToken, Device, Account)
        .join(Device, Device.id == AccessToken.device_id)
        .join(Account, Account.id == Device.account_id)
        .where(AccessToken.token_hash == seguridad.token_hash(access_token))
    ).first()
    if row is None:
        raise SesionInvalida
    token, device, account = row
    if token.expires_at <= t or device.revoked_at is not None or account.status != "activa":
        raise SesionInvalida
    if device.last_used_at is None or t - device.last_used_at > LAST_USED_RESOLUTION or (version and version != device.app_version):
        device.last_used_at = t
        device.app_version = version or device.app_version
        db.commit()
    return account, device


def list_devices(db: Session, account: Account) -> list[Device]:
    return list(
        db.scalars(
            select(Device)
            .where(Device.account_id == account.id, Device.revoked_at.is_(None))
            .order_by(Device.created_at)
        )
    )


def revoke_device(db: Session, account: Account, device_id: uuid.UUID) -> None:
    device = db.get(Device, device_id)
    if device is None or device.account_id != account.id or device.revoked_at is not None:
        raise NoEncontrado
    _revoke(db, device, clock.now())
    db.commit()


# --- Recuperación de acceso ---


def create_recovery_code(db: Session, username: str, created_by: Account | None) -> tuple[str, datetime]:
    account = find_account(db, username)
    if account is None:
        raise NoEncontrado
    if created_by is not None and created_by.id == account.id:
        raise ValueError("El código de recuperación se genera para otra cuenta.")
    t = clock.now()
    # Un código nuevo anula los anteriores que no se usaron.
    db.execute(
        update(RecoveryCode)
        .where(RecoveryCode.account_id == account.id, RecoveryCode.used_at.is_(None))
        .values(used_at=t)
    )
    code = seguridad.new_recovery_code()
    expires_at = t + RECOVERY_TTL
    db.add(
        RecoveryCode(
            account_id=account.id,
            code_hash=seguridad.token_hash(seguridad.normalize_code(code)),
            created_by=created_by.id if created_by else None,
            expires_at=expires_at,
        )
    )
    db.commit()
    return code, expires_at


def recover(db: Session, username: str, code: str, new_password: str) -> None:
    validate_password(new_password)
    t = clock.now()
    key = "recuperar:" + normalize_username(username)
    th = _throttle(db, key, t)
    account = find_account(db, username)
    rc = None
    if account is not None:
        rc = db.scalar(
            select(RecoveryCode)
            .where(
                RecoveryCode.account_id == account.id,
                RecoveryCode.code_hash == seguridad.token_hash(seguridad.normalize_code(code)),
            )
            .with_for_update()
        )
    if rc is None or rc.used_at is not None or rc.expires_at <= t or account.status != "activa":
        _register_failure(db, th, t)
        raise CodigoInvalido
    rc.used_at = t
    account.password_hash = seguridad.hash_password(new_password)
    _revoke_all(db, account.id, t)
    _clear_throttle(db, key)
    _clear_throttle(db, "login:" + account.username)
    db.commit()


def cleanup(db: Session) -> None:
    t = clock.now()
    db.execute(delete(AccessToken).where(AccessToken.expires_at <= t))
    db.execute(delete(RefreshToken).where(RefreshToken.expires_at <= t))
    db.execute(delete(RecoveryCode).where(RecoveryCode.expires_at <= t - timedelta(days=1)))
    db.execute(
        delete(LoginThrottle).where(
            LoginThrottle.updated_at <= t - timedelta(days=1),
            (LoginThrottle.locked_until.is_(None)) | (LoginThrottle.locked_until <= t),
        )
    )
    db.commit()
