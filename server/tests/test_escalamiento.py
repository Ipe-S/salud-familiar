from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app.avisos import escalamiento as esc
from app.models import Notice
from tests.conftest import dar_permiso, token

SCL = ZoneInfo("America/Santiago")


@pytest.fixture
def critico(client, reloj, familia):
    abuela = familia["abuela"]
    dar_permiso(client, familia, abuela, "hija.prueba", "gestionar")
    dar_permiso(client, familia, abuela, "primo.prueba", "gestionar")
    def crear(**extra):
        r = client.post(f"/integrantes/{abuela}/medicamentos", headers=token(client, "hija.prueba"), json={
            "nombre": "Insulina", "dosis": "10 unidades", "critico": True, "inicio": "2026-03-01",
            "horario": {"tipo": "horas", "horas": ["08:00"]}, "confirmado": True, **extra})
        return f"/integrantes/{abuela}/medicamentos/{r.json()['id']}", f"{r.json()['id']}:2026-03-02T08:00"
    return crear


def a_las(reloj, h, m):
    reloj.actual = datetime(2026, 3, 2, h, m, tzinfo=SCL)


def avisos(db, familia, usuario, tipo=esc.SIN_CONFIRMACION):
    return list(db.scalars(select(Notice).where(Notice.account_id == familia["cuentas"][usuario].id, Notice.kind == tipo)))


def test_escala_al_principal_a_los_30_y_al_siguiente_a_los_60_sin_duplicar(client, db, reloj, familia, critico):
    critico()
    a_las(reloj, 8, 29)
    esc.revisar(db)
    assert avisos(db, familia, "hija.prueba") == []
    a_las(reloj, 8, 30)
    esc.revisar(db)
    esc.revisar(db)
    assert len(avisos(db, familia, "hija.prueba")) == 1 and avisos(db, familia, "primo.prueba") == []
    a_las(reloj, 9, 0)
    esc.revisar(db)
    esc.revisar(db)
    assert len(avisos(db, familia, "hija.prueba")) == 1 and len(avisos(db, familia, "primo.prueba")) == 1

    texto = client.get("/avisos", headers=token(client, "primo.prueba")).json()[0]["mensaje"]
    assert texto == "Abuela Ficticia: la toma de Insulina de las 08:00 está sin confirmación."
    for prohibido in ("no tomó", "no se tomó", "omitió", "olvidó"):
        assert prohibido not in texto


def test_confirmacion_tardia_avisa_y_detiene_el_escalamiento(client, db, reloj, familia, critico):
    url, toma = critico()
    a_las(reloj, 8, 40)
    esc.revisar(db)
    client.put(f"{url}/tomas/{toma}", json={"estado": "tomada"}, headers=token(client, "hija.prueba"))
    a_las(reloj, 9, 5)
    esc.revisar(db)
    assert avisos(db, familia, "primo.prueba") == []
    confirmada = avisos(db, familia, "hija.prueba", esc.CONFIRMADA)
    assert len(confirmada) == 1
    texto = client.get("/avisos", headers=token(client, "hija.prueba")).json()[0]["mensaje"]
    assert "ya fue confirmada por Integrante ficticio hija.prueba a las 08:40" in texto


def test_confirmada_a_tiempo_no_avisa(client, db, reloj, familia, critico):
    url, toma = critico()
    a_las(reloj, 8, 5)
    client.put(f"{url}/tomas/{toma}", json={"estado": "tomada"}, headers=token(client, "hija.prueba"))
    a_las(reloj, 10, 0)
    esc.revisar(db)
    assert db.query(Notice).count() == 0


def test_posponer_corre_el_plazo_y_los_plazos_son_configurables(client, db, reloj, familia, critico):
    url, toma = critico(escalar_minutos=10, escalar_siguiente_minutos=20)
    a_las(reloj, 8, 5)
    client.put(f"{url}/tomas/{toma}", json={"estado": "pospuesta", "hasta": "2026-03-02T09:00:00-03:00"},
               headers=token(client, "hija.prueba"))
    a_las(reloj, 9, 9)
    esc.revisar(db)
    assert avisos(db, familia, "hija.prueba") == []
    a_las(reloj, 9, 10)
    esc.revisar(db)
    assert len(avisos(db, familia, "hija.prueba")) == 1


def test_medicamento_no_critico_no_escala(client, db, reloj, familia, critico):
    critico(critico=False)
    a_las(reloj, 12, 0)
    esc.revisar(db)
    assert db.query(Notice).count() == 0
