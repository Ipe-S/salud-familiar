import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models import CHILE_TIMEZONES

TipoPrevision = Literal["fonasa", "isapre", "ffaa", "particular", "otra"]
TipoCentro = Literal[
    "cesfam", "cecosf", "posta", "sapu_sar", "cosam", "hospital",
    "crs_cdt", "clinica", "centro_privado", "laboratorio", "farmacia",
]
Acceso = Literal["basico", "ver", "gestionar"]
Texto = Field(min_length=1, max_length=120)


class IntegranteNuevo(BaseModel):
    nombre: str = Texto
    nacimiento: date
    parentesco: str = Field(min_length=1, max_length=40, description="Por ejemplo: madre, hijo, abuela.")
    run: str | None = Field(None, max_length=14, description="Opcional. Ejemplo: 12.345.678-5")
    zona_horaria: str = Field("America/Santiago", description=f"Una de: {', '.join(CHILE_TIMEZONES)}")
    responsable_id: uuid.UUID | None = Field(None, description="Cuenta adulta que gestionará al integrante. Obligatoria para menores de 18.")


class IntegranteCambios(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=120)
    parentesco: str | None = Field(None, min_length=1, max_length=40)
    nacimiento: date | None = None
    run: str | None = Field(None, max_length=14)
    zona_horaria: str | None = None


class IntegranteBasico(BaseModel):
    id: uuid.UUID
    nombre: str
    parentesco: str
    acceso: Acceso
    archivado: bool


class PrevisionNueva(BaseModel):
    tipo: TipoPrevision
    tramo: Literal["A", "B", "C", "D"] | None = Field(None, description="Solo Fonasa.")
    isapre: str | None = Field(None, max_length=80, description="Solo Isapre.")
    plan: str | None = Field(None, max_length=80)
    detalle: str | None = Field(None, max_length=120, description="Por ejemplo Capredena o Dipreca.")
    desde: date


class Prevision(PrevisionNueva):
    id: uuid.UUID


class SeguroNuevo(BaseModel):
    aseguradora: str = Texto
    plan: str | None = Field(None, max_length=80)


class Seguro(SeguroNuevo):
    id: uuid.UUID


class CentroNuevo(BaseModel):
    nombre: str = Texto
    tipo: TipoCentro
    direccion: str | None = Field(None, max_length=200)
    telefono: str | None = Field(None, max_length=30)


class CentroCambios(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=120)
    tipo: TipoCentro | None = None
    direccion: str | None = Field(None, max_length=200)
    telefono: str | None = Field(None, max_length=30)


class Centro(CentroNuevo):
    id: uuid.UUID


class Ficha(IntegranteBasico):
    """Con acceso «basico» (administrador sin permiso clínico) los datos de salud vienen vacíos."""

    nacimiento: date | None
    run: str | None
    zona_horaria: str | None
    tiene_cuenta: bool | None
    prevision: Prevision | None
    seguros: list[Seguro] | None
    centros: list[Centro] | None


class PermisoNuevo(BaseModel):
    nivel: Literal["ver", "gestionar"]


class Permiso(BaseModel):
    cuenta_id: uuid.UUID
    usuario: str
    nombre: str
    nivel: Literal["ver", "gestionar"]


class CuentaFamilia(BaseModel):
    id: uuid.UUID
    usuario: str
    nombre: str


class Codigo(BaseModel):
    codigo: str
    vence: datetime


class InvitacionUso(BaseModel):
    codigo: str = Field(min_length=1, max_length=32)
    usuario: str = Field(min_length=1, max_length=64)
    contrasena: str = Field(min_length=1, max_length=256)
    dispositivo: str = Field(min_length=1, max_length=80)


class Eliminacion(Codigo):
    aviso: str


class Confirmacion(BaseModel):
    codigo: str = Field(min_length=1, max_length=32)


class Resultado(BaseModel):
    aviso: str


class Aviso(BaseModel):
    id: uuid.UUID
    tipo: str
    integrante_id: uuid.UUID | None
    mensaje: str
    leido: bool
    creado: datetime
    critico: bool = False


class EventoHistorial(BaseModel):
    fecha: datetime
    usuario: str | None = Field(description="Cuenta que hizo el cambio o abrió la información. Vacío si fue un comando del servidor.")
    accion: Literal["crear", "modificar", "eliminar", "abrir", "compartir"]
    recurso: str
    recurso_id: str | None
    antes: dict[str, str | None] | None
    despues: dict[str, str | None] | None
