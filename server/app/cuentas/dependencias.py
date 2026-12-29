import re
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auditoria import asignar_actor
from app.cuentas import servicio
from app.deps import get_db
from app.models import Account, Device

_bearer = HTTPBearer(auto_error=False)
NO_AUTENTICADO = HTTPException(
    status.HTTP_401_UNAUTHORIZED, "Sesión no válida. Vuelve a ingresar.", headers={"WWW-Authenticate": "Bearer"}
)


@dataclass(frozen=True)
class SesionActual:
    account: Account
    device: Device


VERSION = re.compile(r"^SaludFamiliar/([0-9]+\.[0-9]+\.[0-9]+) \(Android ([0-9.]+)\)")


def version_app(agente: str | None) -> str | None:
    """Solo la versión de la app («SaludFamiliar/0.7.0 (Android 16)»), nunca el agente completo."""
    m = VERSION.match(agente or "")
    return f"{m.group(1)} · Android {m.group(2)}" if m else None


def sesion_actual(
    db: Annotated[Session, Depends(get_db)],
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    agente: Annotated[str | None, Header(alias="User-Agent")] = None,
) -> SesionActual:
    if credenciales is None:
        raise NO_AUTENTICADO
    try:
        account, device = servicio.authenticate(db, credenciales.credentials, version_app(agente))
    except servicio.SesionInvalida:
        raise NO_AUTENTICADO from None
    asignar_actor(db, account.id)
    return SesionActual(account, device)


def administrador(sesion: Annotated[SesionActual, Depends(sesion_actual)]) -> SesionActual:
    if not sesion.account.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo un administrador de la familia puede hacer esto.")
    return sesion
