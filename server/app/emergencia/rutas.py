import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import Annotated

from app.auditoria import registrar_acceso
from app.deps import get_db
from app.emergencia import servicio
from app.familia.dependencias import Gestionar, Ver
from app.familia.rutas_integrantes import ERRORES, error
from app.models import Member

router = APIRouter(tags=["emergencia"])
DB = Annotated[Session, Depends(get_db)]
BASE = "/integrantes/{integrante_id}/ficha-emergencia"
CampoFicha = Literal["edad", "prevision", "grupo_sanguineo", "alergias", "condiciones", "medicamentos", "dispositivos"]


class ContactoEmergencia(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    telefono: str = Field(min_length=3, max_length=20)
    relacion: str | None = Field(None, max_length=40)


class CampoEmergencia(BaseModel):
    clave: CampoFicha
    etiqueta: str
    valor: str = Field(description="«Sin información» si no se ha registrado")


class FichaEmergencia(BaseModel):
    integrante_id: uuid.UUID
    nombre: str
    campos: list[CampoEmergencia]
    contactos: list[ContactoEmergencia]
    revisada: datetime | None
    sin_revisar: bool = Field(description="Nunca confirmada o hace más de 6 meses")
    pantalla_bloqueada: bool
    campos_pantalla_bloqueada: list[CampoFicha]
    puede_cambiar_pantalla_bloqueada: bool
    version: int
    actualizada: datetime


class FichaEmergenciaReducida(BaseModel):
    """Lo que se ve sin desbloquear la app, solo si el titular o su responsable lo habilitó."""

    integrante_id: uuid.UUID
    nombre: str
    campos: list[CampoEmergencia]
    contactos: list[ContactoEmergencia]
    actualizada: datetime


class FichaEmergenciaDatos(BaseModel):
    grupo_sanguineo: Literal["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"] | None = None
    alergias: str | None = Field(None, max_length=500, description="Vacío = sin información. Para «sin alergias conocidas», escríbelo")
    condiciones: str | None = Field(None, max_length=500)
    dispositivos: str | None = Field(None, max_length=300)
    contactos: list[ContactoEmergencia] = Field(default_factory=list, max_length=5)
    version: int


class PantallaBloqueadaDatos(BaseModel):
    activa: bool
    campos: list[CampoFicha] = []


def ficha(db: Session, member: Member, ctx=None) -> FichaEmergencia:
    card = servicio.ficha(db, member)
    return FichaEmergencia(
        integrante_id=member.id, nombre=member.name,
        campos=[CampoEmergencia(clave=c, etiqueta=e, valor=v) for c, e, v in servicio.campos(db, member, card)],
        contactos=[ContactoEmergencia(**c) for c in card.contacts], revisada=card.reviewed_at, sin_revisar=servicio.sin_revisar(card),
        pantalla_bloqueada=card.lock_screen, campos_pantalla_bloqueada=card.lock_screen_fields,
        puede_cambiar_pantalla_bloqueada=bool(ctx and servicio.puede_pantalla_bloqueada(db, ctx, member)),
        version=card.version, actualizada=card.updated_at,
    )


def reducida(db: Session, member: Member) -> FichaEmergenciaReducida | None:
    card = servicio.ficha(db, member)
    if not card.lock_screen:
        return None
    return FichaEmergenciaReducida(
        integrante_id=member.id, nombre=member.name,
        campos=[CampoEmergencia(clave=c, etiqueta=e, valor=v) for c, e, v in servicio.campos(db, member, card, card.lock_screen_fields)],
        contactos=[ContactoEmergencia(**c) for c in card.contacts], actualizada=card.updated_at)


@router.get(BASE, summary="Ficha de emergencia")
def ver(a: Ver, db: DB) -> FichaEmergencia:
    registrar_acceso(db, a.account.id, a.member.id, "ficha_emergencia")
    return ficha(db, a.member, a.ctx)


@router.put(BASE, summary="Actualizar la ficha de emergencia")
def actualizar(datos: FichaEmergenciaDatos, a: Gestionar, db: DB) -> FichaEmergencia:
    try:
        servicio.actualizar(db, servicio.ficha(db, a.member), {
            "blood_type": datos.grupo_sanguineo, "allergies": datos.alergias, "conditions": datos.condiciones,
            "implanted_devices": datos.dispositivos, "contacts": [c.model_dump() for c in datos.contactos],
        }, datos.version)
    except ERRORES as exc:
        raise error(exc) from None
    return ficha(db, a.member, a.ctx)


@router.post(BASE + "/confirmar", summary="Confirmar que la ficha está al día")
def confirmar(a: Gestionar, db: DB) -> FichaEmergencia:
    servicio.confirmar(db, a.account, servicio.ficha(db, a.member))
    return ficha(db, a.member, a.ctx)


@router.put(BASE + "/pantalla-bloqueada", summary="Mostrar una versión reducida sin desbloquear la app")
def pantalla_bloqueada(datos: PantallaBloqueadaDatos, a: Gestionar, db: DB) -> FichaEmergencia:
    try:
        servicio.pantalla_bloqueada(db, a.ctx, a.member, servicio.ficha(db, a.member), datos.activa, datos.campos)
    except ERRORES as exc:
        raise error(exc) from None
    return ficha(db, a.member, a.ctx)
