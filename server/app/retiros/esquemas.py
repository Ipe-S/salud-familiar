import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl

TipoReceta = Literal["simple", "retenida", "cheque", "otra"]
Lugar = Literal["cesfam", "hospital", "farmacia_comunal", "farmacia_privada", "punto_retiro", "despacho"]
EstadoRetiro = Literal["programado", "completo", "parcial", "sin_stock", "no_realizado"]
TipoContacto = Literal["orientacion", "reclamo", "urgencia", "otro"]


class Cantidad(BaseModel):
    medicamento_id: uuid.UUID
    cantidad: Decimal = Field(ge=0, le=100000)


class RecetaNueva(BaseModel):
    tipo: TipoReceta = "simple"
    emitida: date
    vence: date
    centro_id: uuid.UUID | None = None
    entregas: int = Field(1, ge=1, le=24)
    notas: str | None = Field(None, max_length=500)
    medicamentos: list[Cantidad] = Field(min_length=1, description="Cantidad por entrega de cada medicamento")
    lugar_retiro: Lugar | None = Field(None, description="Si se indica, se proponen las fechas de retiro (una por mes)")
    centro_retiro_id: uuid.UUID | None = None
    encargado_id: uuid.UUID | None = None


class ItemRetiro(BaseModel):
    medicamento_id: uuid.UUID
    nombre: str
    esperado: Decimal
    recibido: Decimal | None


class Pendiente(BaseModel):
    medicamento_id: uuid.UUID
    nombre: str
    cantidad: Decimal
    dias_stock_en_casa: int | None


class Contacto(BaseModel):
    id: uuid.UUID
    nombre: str
    tipo: TipoContacto
    telefono: str | None
    url: str | None
    descripcion: str | None
    fuente: str
    revisado: date
    desactualizado: bool = Field(description="Más de 12 meses sin revisión: puede estar desactualizado")


class Retiro(BaseModel):
    id: uuid.UUID
    receta_id: uuid.UUID
    integrante_id: uuid.UUID
    numero: int
    fecha: date
    ventana: str | None
    lugar: Lugar
    centro_id: uuid.UUID | None
    encargado_id: uuid.UUID | None
    encargado: str | None
    llevar: str | None
    estado: EstadoRetiro
    seguimiento: date | None
    items: list[ItemRetiro]
    pendientes: list[Pendiente]
    contactos: list[Contacto] = Field(description="Para reclamar u orientarse cuando el centro no tiene stock")
    version: int


class Receta(BaseModel):
    id: uuid.UUID
    tipo: TipoReceta
    emitida: date
    vence: date
    centro_id: uuid.UUID | None
    entregas: int
    notas: str | None
    medicamentos: list[ItemRetiro]
    retiros: list[Retiro]


class RetiroCambios(BaseModel):
    fecha: date | None = None
    ventana: str | None = Field(None, max_length=60, description="Por ejemplo: 08:00 a 12:00")
    lugar: Lugar | None = None
    centro_id: uuid.UUID | None = None
    encargado_id: uuid.UUID | None = None
    llevar: str | None = Field(None, max_length=300, description="Documentos o elementos por llevar")
    version: int


class Resultado(BaseModel):
    estado: Literal["completo", "parcial", "sin_stock", "no_realizado"]
    recibidos: list[Cantidad] = []
    seguimiento: date | None = Field(None, description="Fecha para volver a consultar lo pendiente")


class CentroRetiro(BaseModel):
    nombre: str
    direccion: str | None
    telefono: str | None


class RetiroEncargado(BaseModel):
    """Lo que ve quien retira: sin acceso al resto de la ficha."""

    id: uuid.UUID
    integrante: str
    fecha: date
    ventana: str | None
    lugar: Lugar
    centro: CentroRetiro | None
    medicamentos: list[ItemRetiro]
    llevar: str | None
    estado: EstadoRetiro


class ContactoDatos(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    tipo: TipoContacto
    telefono: str | None = Field(None, max_length=30)
    url: HttpUrl | None = None
    descripcion: str | None = Field(None, max_length=300)
    fuente: HttpUrl = Field(description="Página oficial donde se verificó el dato")
    revisado: date
