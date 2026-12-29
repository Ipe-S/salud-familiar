import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class Ingreso(BaseModel):
    usuario: str = Field(min_length=1, max_length=64)
    contrasena: str = Field(min_length=1, max_length=256)
    dispositivo: str = Field(min_length=1, max_length=80, description="Nombre del teléfono, por ejemplo «Teléfono de Ana».")


class Renovacion(BaseModel):
    token_renovacion: str = Field(min_length=1, max_length=256)


class Sesion(BaseModel):
    token_acceso: str
    token_renovacion: str
    expira_en: int = Field(description="Segundos de vigencia del token de acceso.")
    dispositivo_id: uuid.UUID


class CuentaActual(BaseModel):
    id: uuid.UUID
    usuario: str
    administrador: bool
    integrante_id: uuid.UUID


class Dispositivo(BaseModel):
    id: uuid.UUID
    nombre: str
    ultimo_uso: datetime | None
    version_app: str | None = None
    creado: datetime
    actual: bool


class SolicitudRecuperacion(BaseModel):
    usuario: str = Field(min_length=1, max_length=64)


class CodigoRecuperacion(BaseModel):
    codigo: str
    vence: datetime


class UsoRecuperacion(BaseModel):
    usuario: str = Field(min_length=1, max_length=64)
    codigo: str = Field(min_length=1, max_length=32)
    contrasena_nueva: str = Field(min_length=1, max_length=256)


class TokenPush(BaseModel):
    token: str = Field(min_length=10, max_length=4096, description="Token de Firebase Cloud Messaging del dispositivo")
