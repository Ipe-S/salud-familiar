import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.atenciones.rutas import _nombre_cuenta
from app.auditoria import registrar_acceso
from app.cuentas.dependencias import SesionActual, sesion_actual
from app.deps import get_db
from app.documentos import almacen, formatos, servicio
from app.familia.dependencias import Gestionar, Ver
from app.familia.rutas_integrantes import ERRORES, error
from app.models import Document, Member

router = APIRouter(tags=["documentos"])
DB = Annotated[Session, Depends(get_db)]
BASE = "/integrantes/{integrante_id}/documentos"
TipoDocumento = Literal["receta", "orden", "interconsulta", "resultado", "informe", "epicrisis", "bono", "licencia",
                        "constancia_ges", "consentimiento", "vacuna", "otro"]
TipoVinculo = Literal["atencion", "receta", "caso_ges"]
NO_EXISTE = HTTPException(status.HTTP_404_NOT_FOUND, "Documento no encontrado.")
DANADO = HTTPException(status.HTTP_409_CONFLICT, "El archivo no pasó la verificación de integridad. "
                                                 "Se avisó a los administradores para recuperarlo del respaldo.")


class Vinculo(BaseModel):
    tipo: TipoVinculo
    id: uuid.UUID


class Pagina(BaseModel):
    numero: int
    tipo: str
    tamano: int


class Documento(BaseModel):
    id: uuid.UUID
    integrante_id: uuid.UUID
    integrante: str
    tipo: TipoDocumento
    titulo: str
    fecha: date | None
    centro_id: uuid.UUID | None
    subido_por: str | None
    tamano: int
    paginas: list[Pagina]
    vinculos: list[Vinculo]
    eliminado: datetime | None
    actualizado: datetime


def documento(db: Session, d: Document) -> Documento:
    return Documento(
        id=d.id, integrante_id=d.member_id, integrante=db.get(Member, d.member_id).name, tipo=d.kind, titulo=d.title,
        fecha=d.document_date, centro_id=d.center_id, subido_por=_nombre_cuenta(db, d.uploaded_by), tamano=d.size_bytes,
        paginas=[Pagina(numero=p.number, tipo=p.mime, tamano=p.size_bytes) for p in servicio.paginas(db, d)],
        vinculos=[Vinculo(tipo=v.target_kind, id=v.target_id) for v in servicio.vinculos(db, d)],
        eliminado=d.deleted_at, actualizado=d.updated_at)


def _doc(db: Session, a, documento_id: uuid.UUID, en_papelera: bool = False) -> Document:
    try:
        return servicio.obtener(db, a.member, documento_id, en_papelera)
    except servicio.NoEncontrado:
        raise NO_EXISTE from None


async def _leer_todos(archivos: list[UploadFile]) -> list[bytes]:
    """Lee en orden y corta apenas el total supera el límite: nunca carga más de 25 MB en memoria."""
    if len(archivos) > formatos.MAXIMO_PAGINAS:
        raise formatos.FormatoInvalido(f"Un documento puede tener hasta {formatos.MAXIMO_PAGINAS} páginas.")
    paginas, total = [], 0
    for archivo in archivos:
        contenido = await archivo.read(formatos.MAXIMO - total + 1)
        total += len(contenido)
        if total > formatos.MAXIMO:
            raise formatos.FormatoInvalido("El documento supera los 25 MB.")
        paginas.append(contenido)
    return paginas


@router.post(BASE, status_code=201, summary="Subir un documento (PDF o fotos en el orden elegido)")
async def subir(a: Gestionar, db: DB, tipo: Annotated[TipoDocumento, Form()], titulo: Annotated[str, Form(min_length=1, max_length=150)],
                archivos: Annotated[list[UploadFile], File(description="Un PDF, o una o más fotos JPEG/PNG en orden")],
                fecha: Annotated[date | None, Form()] = None, centro_id: Annotated[uuid.UUID | None, Form()] = None) -> Documento:
    try:
        paginas = await _leer_todos(archivos)
        d = servicio.crear(db, a.account, a.member, {"kind": tipo, "title": titulo.strip(), "document_date": fecha,
                                                     "center_id": centro_id}, paginas)
    except (*ERRORES, formatos.FormatoInvalido) as exc:
        raise error(exc) from None
    return documento(db, d)


@router.get("/documentos", summary="Buscar documentos entre los integrantes accesibles")
def buscar(sesion: Annotated[SesionActual, Depends(sesion_actual)], db: DB, integrante_id: uuid.UUID | None = None,
           tipo: TipoDocumento | None = None, desde: date | None = None, hasta: date | None = None,
           centro_id: uuid.UUID | None = None, texto: str | None = None, papelera: bool = False) -> list[Documento]:
    docs = servicio.buscar(db, sesion.account, integrante_id, tipo, desde, hasta, centro_id, texto, papelera)
    for member_id in {d.member_id for d in docs}:
        registrar_acceso(db, sesion.account.id, member_id, "documentos")
    return [documento(db, d) for d in docs]


@router.get(BASE + "/{documento_id}", summary="Datos de un documento")
def detalle(documento_id: uuid.UUID, a: Ver, db: DB) -> Documento:
    return documento(db, _doc(db, a, documento_id))


@router.get(BASE + "/{documento_id}/paginas/{numero}", summary="Abrir una página (se verifica su integridad)",
            response_class=Response, responses={200: {"content": {"application/pdf": {}, "image/jpeg": {}, "image/png": {}}}})
def abrir(documento_id: uuid.UUID, numero: int, a: Ver, db: DB) -> Response:
    d = _doc(db, a, documento_id)
    try:
        contenido, mime = servicio.leer_pagina(db, d, numero)
    except servicio.NoEncontrado:
        raise NO_EXISTE from None
    except almacen.ArchivoDanado:
        raise DANADO from None
    registrar_acceso(db, a.account.id, a.member.id, "documento", str(d.id))
    return Response(content=contenido, media_type=mime, headers={"Cache-Control": "no-store"})


@router.post(BASE + "/{documento_id}/vinculos", status_code=201, summary="Vincular a una atención, receta o caso GES")
def vincular(documento_id: uuid.UUID, datos: Vinculo, a: Gestionar, db: DB) -> Documento:
    d = _doc(db, a, documento_id)
    try:
        servicio.vincular(db, d, datos.tipo, datos.id)
    except ERRORES as exc:
        raise error(exc) from None
    return documento(db, d)


@router.delete(BASE + "/{documento_id}", status_code=204, summary="Enviar a la papelera (30 días)")
def eliminar(documento_id: uuid.UUID, a: Gestionar, db: DB) -> Response:
    servicio.eliminar(db, a.account, _doc(db, a, documento_id))
    return Response(status_code=204)


@router.post(BASE + "/{documento_id}/restaurar", summary="Recuperar desde la papelera, con sus vínculos")
def restaurar(documento_id: uuid.UUID, a: Gestionar, db: DB) -> Documento:
    try:
        return documento(db, servicio.restaurar(db, _doc(db, a, documento_id, en_papelera=True)))
    except ERRORES as exc:
        raise error(exc) from None
