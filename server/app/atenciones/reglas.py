"""Estados de una atención y transiciones permitidas (spec care-events)."""

from datetime import date

CON_FECHA = {"agendada", "confirmada", "reprogramada", "realizada"}
ACTIVOS = {"agendada", "confirmada", "reprogramada"}
FINALES = {"realizada", "inasistencia", "cancelada"}

TRANSICIONES: dict[str, set[str]] = {
    "por_agendar": {"lista_espera", "agendada", "cancelada"},
    "lista_espera": {"por_agendar", "agendada", "cancelada"},
    "agendada": {"confirmada", "reprogramada", "realizada", "inasistencia", "cancelada"},
    "confirmada": {"reprogramada", "realizada", "inasistencia", "cancelada"},
    "reprogramada": {"confirmada", "reprogramada", "realizada", "inasistencia", "cancelada"},
    "realizada": set(),
    "inasistencia": set(),
    "cancelada": set(),
}

NOMBRES = {
    "por_agendar": "por agendar",
    "lista_espera": "en lista de espera",
    "agendada": "agendada",
    "confirmada": "confirmada",
    "realizada": "realizada",
    "inasistencia": "inasistencia",
    "cancelada": "cancelada",
    "reprogramada": "reprogramada",
}


class TransicionInvalida(ValueError):
    pass


def validar_transicion(actual: str, nuevo: str, tiene_fecha: bool) -> None:
    if nuevo not in TRANSICIONES.get(actual, set()):
        raise TransicionInvalida(
            f"Una atención {NOMBRES[actual]} no puede pasar a {NOMBRES.get(nuevo, nuevo)}.")
    if nuevo in CON_FECHA and not tiene_fecha:
        raise TransicionInvalida("Indica la fecha y la hora de la atención.")


def estado_inicial(tiene_fecha: bool, en_espera: bool) -> str:
    if tiene_fecha:
        return "agendada"
    return "lista_espera" if en_espera else "por_agendar"


def dias_en_espera(emitida: date | None, hoy: date) -> int | None:
    return (hoy - emitida).days if emitida else None


def sumar_meses(d: date, meses: int) -> date:
    mes = d.month - 1 + meses
    anio, mes = d.year + mes // 12, mes % 12 + 1
    for dia in (d.day, 30, 29, 28):
        try:
            return date(anio, mes, dia)
        except ValueError:
            continue
    raise AssertionError("inalcanzable")
