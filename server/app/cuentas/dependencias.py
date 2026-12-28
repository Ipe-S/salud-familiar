from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, status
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


def sesion_actual(
    db: Annotated[Session, Depends(get_db)],
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> SesionActual:
    if credenciales is None:
        raise NO_AUTENTICADO
    try:
        account, device = servicio.authenticate(db, credenciales.credentials)
    except servicio.SesionInvalida:
        raise NO_AUTENTICADO from None
    asignar_actor(db, account.id)
    return SesionActual(account, device)


def administrador(sesion: Annotated[SesionActual, Depends(sesion_actual)]) -> SesionActual:
    if not sesion.account.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo un administrador de la familia puede hacer esto.")
    return sesion
