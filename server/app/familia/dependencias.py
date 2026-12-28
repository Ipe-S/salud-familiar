import uuid
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.cuentas.dependencias import SesionActual, sesion_actual
from app.deps import get_db
from app.familia import servicio
from app.familia.autorizacion import Contexto, authorize, puede_ver_basico
from app.models import Account, Member

Modo = Literal["basico", "ver", "gestionar", "admin"]

NO_EXISTE = HTTPException(status.HTTP_404_NOT_FOUND, "Integrante no encontrado.")
SOLO_LECTURA = HTTPException(status.HTTP_403_FORBIDDEN, "Tu permiso sobre este integrante es solo de lectura.")
SOLO_ADMIN = HTTPException(status.HTTP_403_FORBIDDEN, "Solo un administrador de la familia puede hacer esto.")


@dataclass(frozen=True)
class AccesoIntegrante:
    account: Account
    member: Member
    ctx: Contexto


def acceso_integrante(modo: Modo):
    """Dependencia obligatoria de toda ruta con {integrante_id}. Sin acceso responde 404, como si no existiera."""

    def dependencia(
        integrante_id: uuid.UUID,
        sesion: Annotated[SesionActual, Depends(sesion_actual)],
        db: Annotated[Session, Depends(get_db)],
    ) -> AccesoIntegrante:
        member = db.get(Member, integrante_id)
        if member is None:
            raise NO_EXISTE
        ctx = servicio.contexto(db, sesion.account, member)
        if not puede_ver_basico(ctx):
            raise NO_EXISTE
        if modo == "admin" and not ctx.es_admin:
            raise SOLO_ADMIN
        if modo in ("ver", "gestionar") and not authorize(ctx, modo):
            raise SOLO_LECTURA if modo == "gestionar" and authorize(ctx, "ver") else NO_EXISTE
        return AccesoIntegrante(sesion.account, member, ctx)

    dependencia.autoriza_integrante = True
    return dependencia


Basico = Annotated[AccesoIntegrante, Depends(acceso_integrante("basico"))]
Ver = Annotated[AccesoIntegrante, Depends(acceso_integrante("ver"))]
Gestionar = Annotated[AccesoIntegrante, Depends(acceso_integrante("gestionar"))]
Admin = Annotated[AccesoIntegrante, Depends(acceso_integrante("admin"))]
