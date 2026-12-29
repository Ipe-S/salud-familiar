"""Horarios de toma como reglas locales y generación de tomas con identificador determinista (design D3).

- Horas fijas y ciclos: hora local; las 08:00 siguen siendo las 08:00 después de un cambio de hora.
- Intervalos ("cada 8 horas"): tiempo transcurrido, sin importar los cambios de hora."""

import math
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
TIPOS = ("horas", "intervalo", "ciclo", "segun_necesidad")


class HorarioInvalido(ValueError):
    pass


@dataclass(frozen=True)
class TomaPrevista:
    id: str
    cuando: datetime


def _horas(valor) -> list[str]:
    if not isinstance(valor, list) or not 1 <= len(valor) <= 12 or not all(isinstance(h, str) and HORA.match(h) for h in valor):
        raise HorarioInvalido("Indica entre 1 y 12 horas de toma con formato HH:MM.")
    return sorted(set(valor))


def validar(horario: dict) -> dict:
    tipo = horario.get("tipo")
    if tipo not in TIPOS:
        raise HorarioInvalido("Tipo de horario no reconocido.")
    if tipo == "horas":
        dias = horario.get("dias")
        if dias is not None and (not dias or not all(isinstance(d, int) and 1 <= d <= 7 for d in dias)):
            raise HorarioInvalido("Los días van del 1 (lunes) al 7 (domingo).")
        return {"tipo": tipo, "horas": _horas(horario.get("horas")), **({"dias": sorted(set(dias))} if dias else {})}
    if tipo == "intervalo":
        cada = horario.get("cada_horas")
        if not isinstance(cada, int) or not 1 <= cada <= 72:
            raise HorarioInvalido("El intervalo va de 1 a 72 horas.")
        try:
            desde = datetime.fromisoformat(horario["desde"])
        except (KeyError, TypeError, ValueError):
            raise HorarioInvalido("Indica la fecha y hora de la primera toma.") from None
        if desde.tzinfo is None:
            raise HorarioInvalido("La primera toma debe incluir la zona horaria.")
        return {"tipo": tipo, "cada_horas": cada, "desde": desde.astimezone(UTC).isoformat()}
    if tipo == "ciclo":
        activos, descanso = horario.get("dias_activos"), horario.get("dias_descanso")
        if not all(isinstance(x, int) and 1 <= x <= 365 for x in (activos, descanso)):
            raise HorarioInvalido("Indica los días de toma y de descanso del ciclo.")
        return {"tipo": tipo, "horas": _horas(horario.get("horas")), "dias_activos": activos, "dias_descanso": descanso}
    return {"tipo": tipo}


def _dias(inicio: date, fin: date | None, desde: date, hasta: date):
    d, ultimo = max(inicio, desde), min(fin, hasta) if fin else hasta
    while d <= ultimo:
        yield d
        d += timedelta(days=1)


def generar(medicamento_id, horario: dict, zona: str, inicio: date, fin: date | None,
            desde: datetime, hasta: datetime) -> list[TomaPrevista]:
    """Tomas previstas con `desde <= cuando < hasta`."""
    tz = ZoneInfo(zona)
    tomas: list[TomaPrevista] = []
    tipo = horario["tipo"]
    if tipo in ("horas", "ciclo"):
        horas = [time.fromisoformat(h) for h in horario["horas"]]
        periodo = horario.get("dias_activos", 0) + horario.get("dias_descanso", 0)
        for d in _dias(inicio, fin, desde.astimezone(tz).date() - timedelta(days=1), hasta.astimezone(tz).date()):
            if tipo == "horas" and "dias" in horario and d.isoweekday() not in horario["dias"]:
                continue
            if tipo == "ciclo" and (d - inicio).days % periodo >= horario["dias_activos"]:
                continue
            for h in horas:
                cuando = datetime.combine(d, h, tzinfo=tz).astimezone(UTC)
                if desde <= cuando < hasta:
                    tomas.append(TomaPrevista(f"{medicamento_id}:{d.isoformat()}T{h:%H:%M}", cuando))
    elif tipo == "intervalo":
        ancla = datetime.fromisoformat(horario["desde"])
        paso = timedelta(hours=horario["cada_horas"])
        k = max(0, math.ceil((desde - ancla) / paso))
        cuando = ancla + k * paso
        while cuando < hasta:
            if fin is not None and cuando.astimezone(tz).date() > fin:
                break
            if cuando.astimezone(tz).date() >= inicio:
                tomas.append(TomaPrevista(f"{medicamento_id}:{cuando.astimezone(UTC):%Y-%m-%dT%H:%MZ}", cuando.astimezone(UTC)))
            cuando += paso
    return sorted(tomas, key=lambda t: t.cuando)


def tomas_por_dia(horario: dict) -> float | None:
    """Tomas diarias promedio, para calcular cuántos días alcanza el stock."""
    tipo = horario["tipo"]
    if tipo == "horas":
        return len(horario["horas"]) * len(horario.get("dias", range(7))) / 7
    if tipo == "intervalo":
        return 24 / horario["cada_horas"]
    if tipo == "ciclo":
        return len(horario["horas"]) * horario["dias_activos"] / (horario["dias_activos"] + horario["dias_descanso"])
    return None
