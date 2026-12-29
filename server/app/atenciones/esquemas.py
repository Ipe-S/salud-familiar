import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

TipoAtencion = Literal["control", "consulta", "terapia", "examen", "procedimiento", "dental", "vacuna", "urgencia"]
EstadoAtencion = Literal["por_agendar", "lista_espera", "agendada", "confirmada", "realizada", "inasistencia",
                         "cancelada", "reprogramada"]
TipoSerie = Literal["kinesiologia", "fonoaudiologia", "terapia_ocupacional", "psicologia", "otra"]
Modalidad = Literal["presencial", "telemedicina"]
Texto = Field(None, max_length=300)


class AtencionDatos(BaseModel):
    especialidad: str | None = Field(None, max_length=120)
    centro_id: uuid.UUID | None = None
    fecha: AwareDatetime | None = Field(None, description="Fecha y hora con zona, por ejemplo 2027-01-15T08:30:00-03:00")
    duracion_minutos: int | None = Field(None, ge=5, le=24 * 60)
    zona_horaria: str | None = None
    modalidad: Modalidad | None = None
    profesional: str | None = Field(None, max_length=120)
    requiere_acompanante: bool | None = None
    preparacion: str | None = Texto
    preparacion_desde: AwareDatetime | None = Field(None, description="Desde cuándo rige la preparación, por ejemplo el inicio del ayuno")
    llevar: str | None = Texto
    emitida: date | None = Field(None, description="Fecha de emisión de la orden o interconsulta")
    sugerida: date | None = Field(None, description="Fecha sugerida para agendar")
    recordatorios_minutos: list[int] | None = Field(None, max_length=6, description="Por defecto 7 días, 1 día y 3 horas antes")
    serie_id: uuid.UUID | None = None


class AtencionNueva(AtencionDatos):
    tipo: TipoAtencion
    en_espera: bool = Field(False, description="Sin fecha: queda en lista de espera en vez de «por agendar»")
    acompanante_id: uuid.UUID | None = None
    forzar: bool = Field(False, description="Guardar aunque el acompañante tenga otra atención a esa hora")


class AtencionCambios(AtencionDatos):
    tipo: TipoAtencion | None = None
    version: int = Field(description="Versión que se editó; si otra persona guardó antes, la respuesta es 409")
    forzar: bool = False


class CambioEstadoAtencion(BaseModel):
    estado: EstadoAtencion
    fecha: AwareDatetime | None = None


class Cierre(BaseModel):
    notas: str | None = Field(None, max_length=2000)
    resultado_esperado: date | None = None
    proximo_control_meses: int | None = Field(None, ge=1, le=36)


class Acompanante(BaseModel):
    cuenta_id: uuid.UUID | None
    forzar: bool = False


class Aceptar(BaseModel):
    forzar: bool = False


class Privacidad(BaseModel):
    privado: bool
    cuentas: list[uuid.UUID] = []


class Atencion(BaseModel):
    id: uuid.UUID
    integrante_id: uuid.UUID
    integrante: str
    tipo: TipoAtencion
    estado: EstadoAtencion
    especialidad: str | None
    centro_id: uuid.UUID | None
    fecha: datetime | None
    duracion_minutos: int
    zona_horaria: str
    modalidad: Modalidad
    profesional: str | None
    requiere_acompanante: bool
    acompanante_id: uuid.UUID | None
    acompanante: str | None
    preparacion: str | None
    preparacion_desde: datetime | None
    llevar: str | None
    emitida: date | None
    dias_en_espera: int | None
    sugerida: date | None
    recordatorios_minutos: list[int] | None
    serie_id: uuid.UUID | None
    notas: str | None
    resultado_esperado: date | None
    resultado_recibido: datetime | None
    privado: bool
    version: int
    actualizada: datetime


class Cerrada(BaseModel):
    atencion: Atencion
    proximo_control: Atencion | None


class ChoqueHorario(BaseModel):
    detail: str
    choques: list[Atencion]


class SerieNueva(BaseModel):
    tipo: TipoSerie
    sesiones: int = Field(ge=1, le=200)
    notas: str | None = Texto


class Serie(BaseModel):
    id: uuid.UUID
    tipo: TipoSerie
    sesiones: int
    realizadas: int
    pendientes: int
    notas: str | None
