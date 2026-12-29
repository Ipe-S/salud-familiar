from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.deps import get_db
from app.emergencia.servicio import puede_pantalla_bloqueada
from app.exportacion import completa, resumen
from app.familia.dependencias import Gestionar, Ver
from app.models import AuditEvent

router = APIRouter(tags=["exportacion"])
DB = Annotated[Session, Depends(get_db)]
Seccion = Literal["antecedentes", "medicamentos", "adherencia", "atenciones", "preguntas"]
PDF = {200: {"content": {"application/pdf": {}}}}
ZIP = {200: {"content": {"application/zip": {}}}}


class SolicitudResumen(BaseModel):
    secciones: list[Seccion] = Field(min_length=1)
    preguntas: str | None = Field(None, max_length=2000, description="Una pregunta por línea")


class SolicitudExportacion(BaseModel):
    contrasena: str = Field(min_length=completa.MINIMO_CONTRASENA, max_length=200,
                            description="Protege el archivo; no se guarda en el servidor")


def _registrar(db: Session, a, recurso: str, detalle: dict) -> None:
    """Queda en el historial quién compartió qué y cuándo (spec data-export)."""
    db.add(AuditEvent(account_id=a.account.id, member_id=a.member.id, action="compartir", resource=recurso,
                      new_values=detalle))
    db.commit()


@router.post("/integrantes/{integrante_id}/resumen", summary="Resumen en PDF con las secciones elegidas",
             response_class=Response, responses=PDF)
def resumen_pdf(datos: SolicitudResumen, a: Ver, db: DB) -> Response:
    secciones = [s for s in resumen.SECCIONES if s in datos.secciones]
    _registrar(db, a, "resumen_pdf", {"secciones": secciones})
    contenido = resumen.generar(db, a.member, a.ctx, secciones, datos.preguntas)
    return Response(contenido, media_type="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="resumen-de-salud.pdf"', "Cache-Control": "no-store"})


@router.post("/integrantes/{integrante_id}/exportacion", summary="Exportación completa cifrada (titular o responsable)",
             response_class=Response, responses=ZIP)
def exportar(datos: SolicitudExportacion, a: Gestionar, db: DB) -> Response:
    if not puede_pantalla_bloqueada(db, a.ctx, a.member):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el titular o su responsable puede exportar todos sus datos.")
    contenido, cantidades = completa.generar(db, a.member, a.ctx, datos.contrasena)
    _registrar(db, a, "exportacion", {"cantidades": cantidades})
    return Response(contenido, media_type="application/zip", headers={
        "Content-Disposition": 'attachment; filename="salud-familiar-exportacion.zip"', "Cache-Control": "no-store"})
