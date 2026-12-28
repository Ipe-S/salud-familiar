from datetime import date, datetime
from zoneinfo import ZoneInfo

MAYORIA = 18


def fecha_mayoria(nacimiento: date) -> date:
    try:
        return nacimiento.replace(year=nacimiento.year + MAYORIA)
    except ValueError:  # 29 de febrero en un año no bisiesto: cumple el 1 de marzo
        return date(nacimiento.year + MAYORIA, 3, 1)


def hoy_en(zona: str, ahora: datetime) -> date:
    return ahora.astimezone(ZoneInfo(zona)).date()


def es_adulto(nacimiento: date, hoy: date) -> bool:
    return hoy >= fecha_mayoria(nacimiento)
