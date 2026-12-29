"""Textos simples de un tratamiento. Describen lo indicado por el profesional; nunca sugieren dosis ni conducta."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

DIAS = {1: "lunes", 2: "martes", 3: "miércoles", 4: "jueves", 5: "viernes", 6: "sábado", 7: "domingo"}
CONSULTAR = "Ante cualquier duda, consulta al profesional tratante o al químico farmacéutico."
OMISION = "La toma quedó registrada como omitida. " + CONSULTAR


def _lista(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " y " + items[-1]


def _fecha(d: date) -> str:
    return d.strftime("%d-%m-%Y")


def horario(h: dict, zona: str) -> str:
    tipo = h["tipo"]
    if tipo == "horas":
        texto = f"a las {_lista(h['horas'])}"
        if "dias" in h and len(h["dias"]) < 7:
            return f"{texto}, los días {_lista([DIAS[d] for d in h['dias']])}"
        return f"{texto}, todos los días"
    if tipo == "intervalo":
        primera = datetime.fromisoformat(h["desde"]).astimezone(ZoneInfo(zona))
        return f"cada {h['cada_horas']} horas, desde el {primera:%d-%m-%Y a las %H:%M}"
    if tipo == "ciclo":
        return (f"a las {_lista(h['horas'])}, {h['dias_activos']} días de toma y "
                f"{h['dias_descanso']} de descanso, repitiendo el ciclo")
    return "solo según necesidad, sin horario fijo y sin alarmas"


def resumen(nombre: str, dosis: str, horario_: dict, zona: str, inicio: date, fin: date | None,
            via: str | None, indicaciones: str | None) -> str:
    partes = [f"{nombre}: {dosis}, {horario(horario_, zona)}."]
    if via:
        partes.append(f"Vía: {via}.")
    partes.append(f"Desde el {_fecha(inicio)}" + (f" hasta el {_fecha(fin)}." if fin else ", sin fecha de término."))
    if indicaciones:
        partes.append(f"Indicaciones de la receta: {indicaciones}.")
    partes.append("Revisa que coincida con la receta antes de guardar.")
    return " ".join(partes)
