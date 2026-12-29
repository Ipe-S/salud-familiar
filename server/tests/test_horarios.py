import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.medicamentos.horarios import HorarioInvalido, generar, tomas_por_dia, validar

MED = uuid.UUID("00000000-0000-4000-8000-000000000001")
SCL = ZoneInfo("America/Santiago")


def rango(desde: date, hasta: date):
    return datetime.combine(desde, datetime.min.time(), SCL), datetime.combine(hasta, datetime.min.time(), SCL)


def tomas(horario, inicio, fin, desde, hasta, zona="America/Santiago"):
    return generar(MED, validar(horario), zona, inicio, fin, *rango(desde, hasta))


def test_las_0800_siguen_siendo_las_0800_al_terminar_el_horario_de_verano():
    # Chile vuelve a UTC-4 el domingo 5 de abril de 2026.
    lista = tomas({"tipo": "horas", "horas": ["08:00"]}, date(2026, 4, 1), None, date(2026, 4, 3), date(2026, 4, 8))
    assert [t.cuando.astimezone(SCL).strftime("%d %H:%M") for t in lista] == [f"{d:02d} 08:00" for d in range(3, 8)]
    assert lista[0].cuando.astimezone(UTC).hour == 11 and lista[-1].cuando.astimezone(UTC).hour == 12


def test_las_0800_siguen_siendo_las_0800_al_empezar_el_horario_de_verano():
    # Chile pasa a UTC-3 el domingo 6 de septiembre de 2026.
    lista = tomas({"tipo": "horas", "horas": ["08:00"]}, date(2026, 9, 1), None, date(2026, 9, 4), date(2026, 9, 9))
    assert {t.cuando.astimezone(SCL).hour for t in lista} == {8} and len(lista) == 5
    assert lista[0].cuando.astimezone(UTC).hour == 12 and lista[-1].cuando.astimezone(UTC).hour == 11


def test_hora_repetida_e_inexistente_generan_una_sola_toma():
    repetida = tomas({"tipo": "horas", "horas": ["23:30"]}, date(2026, 4, 1), None, date(2026, 4, 4), date(2026, 4, 5))
    assert len(repetida) == 1
    inexistente = tomas({"tipo": "horas", "horas": ["00:30"]}, date(2026, 9, 1), None, date(2026, 9, 6), date(2026, 9, 7))
    assert len(inexistente) == 1


def test_identificador_determinista():
    a = tomas({"tipo": "horas", "horas": ["20:00", "08:00"]}, date(2026, 3, 1), None, date(2026, 3, 1), date(2026, 3, 3))
    b = tomas({"tipo": "horas", "horas": ["08:00", "20:00"]}, date(2026, 3, 1), None, date(2026, 3, 1), date(2026, 3, 3))
    assert [t.id for t in a] == [t.id for t in b]
    assert a[0].id == f"{MED}:2026-03-01T08:00" and len({t.id for t in a}) == 4


def test_ano_bisiesto():
    lista = tomas({"tipo": "horas", "horas": ["08:00"]}, date(2028, 2, 27), date(2028, 3, 1),
                  date(2028, 2, 27), date(2028, 3, 5))
    assert [t.id.split(":")[-2][-8:] for t in lista] == ["02-27T08", "02-28T08", "02-29T08", "03-01T08"]


def test_cada_8_horas_cuenta_tiempo_transcurrido_aunque_cambie_la_hora():
    lista = tomas({"tipo": "intervalo", "cada_horas": 8, "desde": "2026-04-04T08:00:00-03:00"},
                  date(2026, 4, 4), None, date(2026, 4, 4), date(2026, 4, 7))
    diferencias = {b.cuando - a.cuando for a, b in zip(lista, lista[1:])}
    assert diferencias == {timedelta(hours=8)}
    locales = [t.cuando.astimezone(SCL).strftime("%d %H:%M") for t in lista[:5]]
    assert locales == ["04 08:00", "04 16:00", "04 23:00", "05 07:00", "05 15:00"]
    assert len({t.id for t in lista}) == len(lista)


def test_dias_de_la_semana_y_ciclos():
    lunes_y_jueves = tomas({"tipo": "horas", "horas": ["09:00"], "dias": [1, 4]}, date(2026, 3, 1), None,
                           date(2026, 3, 2), date(2026, 3, 16))
    assert [t.cuando.astimezone(SCL).isoweekday() for t in lunes_y_jueves] == [1, 4, 1, 4]
    ciclo = tomas({"tipo": "ciclo", "horas": ["21:00"], "dias_activos": 21, "dias_descanso": 7}, date(2026, 3, 1),
                  None, date(2026, 3, 1), date(2026, 4, 26))
    dias = [t.cuando.astimezone(SCL).date() for t in ciclo]
    assert len(dias) == 42 and date(2026, 3, 22) not in dias and date(2026, 3, 29) in dias


def test_termino_y_segun_necesidad():
    fin = tomas({"tipo": "horas", "horas": ["08:00"]}, date(2026, 3, 1), date(2026, 3, 3), date(2026, 3, 1), date(2026, 3, 10))
    assert len(fin) == 3
    assert tomas({"tipo": "segun_necesidad"}, date(2026, 3, 1), None, date(2026, 3, 1), date(2026, 3, 10)) == []


@pytest.mark.parametrize("horario", [
    {"tipo": "horas", "horas": []}, {"tipo": "horas", "horas": ["8:00"]}, {"tipo": "horas", "horas": ["08:00"], "dias": [0]},
    {"tipo": "intervalo", "cada_horas": 0, "desde": "2026-03-01T08:00:00-03:00"},
    {"tipo": "intervalo", "cada_horas": 8, "desde": "2026-03-01T08:00:00"}, {"tipo": "otro"},
])
def test_horarios_invalidos(horario):
    with pytest.raises(HorarioInvalido):
        validar(horario)


def test_tomas_por_dia():
    assert tomas_por_dia({"tipo": "horas", "horas": ["08:00", "20:00"]}) == 2
    assert tomas_por_dia({"tipo": "intervalo", "cada_horas": 8, "desde": "x"}) == 3
    assert tomas_por_dia({"tipo": "segun_necesidad"}) is None
