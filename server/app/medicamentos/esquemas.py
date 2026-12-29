import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

EstadoTratamiento = Literal["activo", "suspendido", "terminado"]
EstadoToma = Literal["tomada", "pospuesta", "omitida"]
Movimiento = Literal["retiro", "compra", "ajuste", "perdida"]


class Horario(BaseModel):
    """`horas`: horas fijas (opcional `dias` 1=lunes…7=domingo). `intervalo`: `cada_horas` desde `desde`.
    `ciclo`: `horas` con `dias_activos` y `dias_descanso`. `segun_necesidad`: sin horario ni alarmas."""

    tipo: Literal["horas", "intervalo", "ciclo", "segun_necesidad"]
    horas: list[str] | None = Field(None, description="Horas locales HH:MM, por ejemplo [\"08:00\", \"20:00\"]")
    dias: list[int] | None = None
    cada_horas: int | None = None
    desde: str | None = Field(None, description="Primera toma de un intervalo, con zona: 2027-01-15T08:00:00-03:00")
    dias_activos: int | None = None
    dias_descanso: int | None = None

    def regla(self) -> dict:
        return self.model_dump(exclude_none=True)


class TratamientoDatos(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    principio_activo: str | None = Field(None, max_length=120)
    presentacion: str | None = Field(None, max_length=120, description="Por ejemplo: comprimido 50 mg")
    dosis: str = Field(min_length=1, max_length=120, description="Tal como la indica la receta: «1 comprimido»")
    unidades_por_toma: Decimal = Field(Decimal(1), gt=0, le=100, description="Para descontar del stock")
    via: str | None = Field(None, max_length=60)
    critico: bool = Field(False, description="Si una toma sin confirmar debe avisar a los cuidadores")
    indicaciones: str | None = Field(None, max_length=500)
    horario: Horario
    zona_horaria: str | None = None
    inicio: date
    termino: date | None = None
    permanente: bool = False
    aviso_stock_dias: int = Field(7, ge=1, le=90)
    escalar_minutos: int = Field(30, ge=5, le=24 * 60, description="Si es crítico: minutos sin confirmación antes de avisar al cuidador principal")
    escalar_siguiente_minutos: int = Field(60, ge=5, le=24 * 60, description="Minutos antes de avisar al siguiente cuidador")


class TratamientoNuevo(TratamientoDatos):
    confirmado: bool = Field(False, description="Debe ser true: se guarda solo después de revisar el resumen")


class TratamientoCambios(TratamientoNuevo):
    version: int


class Resumen(BaseModel):
    resumen: str


class CambioEstadoTratamiento(BaseModel):
    estado: EstadoTratamiento
    motivo: str | None = Field(None, max_length=300)


class Tratamiento(BaseModel):
    id: uuid.UUID
    integrante_id: uuid.UUID
    nombre: str
    principio_activo: str | None
    presentacion: str | None
    dosis: str
    unidades_por_toma: Decimal
    via: str | None
    critico: bool
    indicaciones: str | None
    horario: Horario
    zona_horaria: str
    inicio: date
    termino: date | None
    permanente: bool
    aviso_stock_dias: int
    escalar_minutos: int
    escalar_siguiente_minutos: int
    estado: EstadoTratamiento
    motivo_estado: str | None
    resumen: str
    stock: Decimal
    dias_restantes: int | None
    version: int
    actualizado: datetime


class Version(BaseModel):
    version: int
    datos: dict[str, str | None] = Field(description="Valores del tratamiento en esa versión, como texto")
    cambiado_por: str | None
    cambiado: datetime


class MovimientoNuevo(BaseModel):
    tipo: Movimiento
    cantidad: Decimal | None = Field(None, gt=0, le=100000)
    contada: Decimal | None = Field(None, ge=0, le=100000, description="Solo para ajuste: unidades contadas en casa")
    nota: str | None = Field(None, max_length=200)


class Stock(BaseModel):
    stock: Decimal
    dias_restantes: int | None


class Toma(BaseModel):
    id: str
    prevista: datetime
    estado: EstadoToma | None
    pospuesta_hasta: datetime | None
    registrada_por: str | None
    registrada: datetime | None


class RegistroToma(BaseModel):
    estado: EstadoToma
    hasta: AwareDatetime | None = Field(None, description="Solo para pospuesta")


class Uso(BaseModel):
    hora: AwareDatetime


class TomaRegistrada(BaseModel):
    toma: Toma
    mensaje: str | None = None
    indicaciones: str | None = None
