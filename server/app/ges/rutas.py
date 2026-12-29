import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auditoria import registrar_acceso
from app.cuentas.dependencias import SesionActual, sesion_actual
from app.deps import get_db
from app.familia.dependencias import Gestionar, Ver
from app.familia.rutas_integrantes import ERRORES, error
from app.ges import catalogo, servicio
from app.models import Document, DocumentLink, GesCase, GesProblem

router = APIRouter(tags=["ges"])
DB = Annotated[Session, Depends(get_db)]
BASE = "/integrantes/{integrante_id}/ges"
TipoEtapa = Literal["sospecha", "confirmacion", "diagnostico", "tratamiento", "seguimiento", "otra"]
ADVERTENCIA = ("Información orientativa, registrada por la familia. Tu asegurador (Fonasa o tu Isapre) o la "
               "Superintendencia de Salud confirman los derechos GES.")
NO_EXISTE = HTTPException(status.HTTP_404_NOT_FOUND, "Caso GES no encontrado.")


class ProblemaGes(BaseModel):
    numero: int
    nombre: str
    enlace: str


class Catalogo(BaseModel):
    version: str
    decreto: str
    vigente_desde: date
    fuente: str
    verificado: date
    problemas: list[ProblemaGes]


class EtapaGes(BaseModel):
    id: uuid.UUID
    tipo: TipoEtapa
    descripcion: str | None
    fecha_limite: date | None = Field(description="Ingresada por la persona desde su documentación; nunca calculada")
    origen_fecha: str | None
    cumplida: date | None


class CasoGes(BaseModel):
    id: uuid.UUID
    integrante_id: uuid.UUID
    problema: ProblemaGes
    version_catalogo: str
    notificado: date | None
    aseguradora: str | None
    prestador: str | None
    inicio: date | None
    sin_constancia: bool = Field(description="No hay una constancia GES adjunta: dato pendiente")
    advertencia: str
    estado: Literal["activo", "cerrado"]
    notas: str | None
    etapas: list[EtapaGes]
    actualizado: datetime


class CasoNuevo(BaseModel):
    problema: int = Field(ge=1, description="Número del problema en el catálogo vigente")
    notificado: date | None = Field(None, description="Fecha del formulario de constancia GES")
    aseguradora: str | None = Field(None, max_length=80, description="Fonasa o el nombre de la Isapre")
    prestador: str | None = Field(None, max_length=120)
    inicio: date | None = None
    notas: str | None = Field(None, max_length=500)


class EtapaNueva(BaseModel):
    tipo: TipoEtapa
    descripcion: str | None = Field(None, max_length=300)
    fecha_limite: date | None = None
    origen_fecha: str | None = Field(None, max_length=200, description="Obligatorio si hay fecha límite")


class EtapaCambios(BaseModel):
    descripcion: str | None = Field(None, max_length=300)
    fecha_limite: date | None = None
    origen_fecha: str | None = Field(None, max_length=200)
    cumplida: date | None = None


def _con_constancia(db: Session, c: GesCase) -> bool:
    return db.scalar(select(Document.id).join(DocumentLink, DocumentLink.document_id == Document.id).where(
        DocumentLink.target_kind == "caso_ges", DocumentLink.target_id == c.id, Document.kind == "constancia_ges",
        Document.deleted_at.is_(None)).limit(1)) is not None


def caso(db: Session, c: GesCase) -> CasoGes:
    p = db.get(GesProblem, (c.catalog_version, c.problem_number))
    return CasoGes(
        id=c.id, integrante_id=c.member_id, problema=ProblemaGes(numero=p.number, nombre=p.name, enlace=p.link),
        version_catalogo=c.catalog_version, notificado=c.notified_on, aseguradora=c.insurer, prestador=c.provider,
        inicio=c.started_on, sin_constancia=not _con_constancia(db, c), advertencia=ADVERTENCIA, estado=c.status, notas=c.notes,
        etapas=[EtapaGes(id=e.id, tipo=e.kind, descripcion=e.description, fecha_limite=e.deadline,
                         origen_fecha=e.deadline_source, cumplida=e.completed_on) for e in servicio.etapas(db, c)],
        actualizado=c.updated_at)


def _caso(db: Session, a, caso_id: uuid.UUID) -> GesCase:
    try:
        return servicio.caso_de(db, a.member, caso_id)
    except servicio.NoEncontrado:
        raise NO_EXISTE from None


@router.get("/ges/catalogo", summary="Catálogo GES vigente (número, nombre y enlace oficial)")
def ver_catalogo(_: Annotated[SesionActual, Depends(sesion_actual)], db: DB) -> Catalogo:
    v = catalogo.activa(db)
    if v is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay un catálogo GES cargado.")
    problemas = db.scalars(select(GesProblem).where(GesProblem.version == v.version).order_by(GesProblem.number))
    return Catalogo(version=v.version, decreto=v.decree, vigente_desde=v.valid_from, fuente=v.source, verificado=v.verified_on,
                    problemas=[ProblemaGes(numero=p.number, nombre=p.name, enlace=p.link) for p in problemas])


@router.get(BASE, summary="Casos GES del integrante")
def casos(a: Ver, db: DB) -> list[CasoGes]:
    registrar_acceso(db, a.account.id, a.member.id, "ges")
    return [caso(db, c) for c in db.scalars(select(GesCase).where(GesCase.member_id == a.member.id)
                                            .order_by(GesCase.status, GesCase.created_at.desc()))]


@router.post(BASE, status_code=201, summary="Registrar un caso GES")
def crear_caso(datos: CasoNuevo, a: Gestionar, db: DB) -> CasoGes:
    try:
        return caso(db, servicio.crear_caso(db, a.account, a.member, datos.problema, datos.notificado, datos.notas,
                                            datos.aseguradora, datos.prestador, datos.inicio))
    except ERRORES as exc:
        raise error(exc) from None


@router.post(BASE + "/{caso_id}/etapas", status_code=201, summary="Agregar una etapa con su fecha límite y origen")
def agregar_etapa(caso_id: uuid.UUID, datos: EtapaNueva, a: Gestionar, db: DB) -> CasoGes:
    c = _caso(db, a, caso_id)
    try:
        servicio.agregar_etapa(db, c, datos.tipo, datos.descripcion, datos.fecha_limite, datos.origen_fecha)
    except ERRORES as exc:
        raise error(exc) from None
    return caso(db, c)


@router.patch(BASE + "/{caso_id}/etapas/{etapa_id}", summary="Actualizar o marcar cumplida una etapa")
def actualizar_etapa(caso_id: uuid.UUID, etapa_id: uuid.UUID, datos: EtapaCambios, a: Gestionar, db: DB) -> CasoGes:
    c = _caso(db, a, caso_id)
    mapa = {"descripcion": "description", "fecha_limite": "deadline", "origen_fecha": "deadline_source", "cumplida": "completed_on"}
    try:
        servicio.actualizar_etapa(db, servicio.etapa_de(db, c, etapa_id),
                                  {mapa[k]: v for k, v in datos.model_dump(exclude_unset=True).items()})
    except ERRORES as exc:
        raise error(exc) from None
    return caso(db, c)


@router.post(BASE + "/{caso_id}/cerrar", summary="Cerrar el caso")
def cerrar_caso(caso_id: uuid.UUID, a: Gestionar, db: DB) -> CasoGes:
    return caso(db, servicio.cerrar(db, _caso(db, a, caso_id)))
