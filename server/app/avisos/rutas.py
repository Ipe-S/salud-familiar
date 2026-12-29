from datetime import time
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.avisos import preferencias
from app.cuentas.dependencias import SesionActual, sesion_actual
from app.deps import get_db
from app.familia import servicio as familia
from app.familia.rutas_integrantes import ERRORES, error

router = APIRouter(tags=["avisos"])
Sesion = Annotated[SesionActual, Depends(sesion_actual)]
DB = Annotated[Session, Depends(get_db)]


class PreferenciasAvisos(BaseModel):
    silencio_desde: time | None = Field(None, description="Inicio del horario de silencio, por ejemplo 22:00")
    silencio_hasta: time | None = Field(None, description="Fin del horario de silencio, por ejemplo 07:00")
    zona_horaria: str = "America/Santiago"
    criticos_en_silencio: bool = Field(True, description="Tomas y escalamientos críticos suenan igual durante el silencio")
    tipos_desactivados: list[str] = Field(default_factory=list, description="Tipos de aviso que no se quieren recibir")


def preferencias_de(p) -> PreferenciasAvisos:
    return PreferenciasAvisos(silencio_desde=p.quiet_start, silencio_hasta=p.quiet_end, zona_horaria=p.timezone,
                              criticos_en_silencio=p.critical_in_quiet, tipos_desactivados=list(p.disabled_kinds))


@router.get("/cuentas/yo/preferencias-avisos", summary="Mis preferencias de aviso")
def ver_preferencias_avisos(sesion: Sesion, db: DB) -> PreferenciasAvisos:
    return preferencias_de(preferencias.obtener(db, sesion.account.id))


@router.put("/cuentas/yo/preferencias-avisos", summary="Cambiar tipos de aviso y horario de silencio")
def guardar_preferencias_avisos(datos: PreferenciasAvisos, sesion: Sesion, db: DB) -> PreferenciasAvisos:
    try:
        familia.validar_zona(datos.zona_horaria)
        p = preferencias.guardar(db, sesion.account, datos.silencio_desde, datos.silencio_hasta, datos.zona_horaria,
                                 datos.criticos_en_silencio, datos.tipos_desactivados)
    except ERRORES as exc:
        raise error(exc) from None
    return preferencias_de(p)
