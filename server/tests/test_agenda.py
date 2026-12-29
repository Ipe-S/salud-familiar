import pytest

from app.atenciones import recordatorios as r
from app.models import CareEvent
from tests.conftest import dar_permiso, nueva_atencion, token

RANGO = {"desde": "2026-03-01T00:00:00-03:00", "hasta": "2026-04-01T00:00:00-03:00"}


@pytest.fixture
def escenario(client, reloj, familia):
    """La hija gestiona a la abuela y el primo ve a la abuela y a la hija."""
    hija_cuenta = familia["cuentas"]["hija.prueba"]
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    dar_permiso(client, familia, familia["abuela"], "primo.prueba", "ver")
    dar_permiso(client, familia, hija_cuenta.member_id, "primo.prueba", "ver", como="hija.prueba")
    return familia, familia["t"]["hija.prueba"], familia["abuela"], hija_cuenta.member_id


def ids(lista):
    return [a["id"] for a in lista]


def test_agenda_combinada_ordenada_y_con_filtros(client, escenario):
    familia, hija, abuela, yo = escenario
    a1 = nueva_atencion(client, hija, abuela, tipo="examen", fecha="2026-03-12T08:00:00-03:00").json()
    a2 = nueva_atencion(client, hija, yo, tipo="dental", fecha="2026-03-05T16:00:00-03:00").json()
    nueva_atencion(client, hija, abuela, fecha="2026-05-01T09:00:00-03:00")
    cancelada = nueva_atencion(client, hija, abuela, fecha="2026-03-20T09:00:00-03:00").json()
    client.post(f"/integrantes/{abuela}/atenciones/{cancelada['id']}/estado", json={"estado": "cancelada"}, headers=hija)

    assert ids(client.get("/agenda", params=RANGO, headers=hija).json()) == [a2["id"], a1["id"]]
    assert ids(client.get("/agenda", params={**RANGO, "integrante_id": abuela}, headers=hija).json()) == [a1["id"]]
    assert ids(client.get("/agenda", params={**RANGO, "tipo": "dental"}, headers=hija).json()) == [a2["id"]]


def test_choque_de_horario_del_acompanante(client, escenario):
    familia, hija, abuela, yo = escenario
    primo = str(familia["cuentas"]["primo.prueba"].id)
    nueva_atencion(client, hija, abuela, fecha="2026-03-12T10:00:00-03:00", acompanante_id=primo)
    otra = nueva_atencion(client, hija, yo, tipo="consulta", fecha="2026-03-12T10:30:00-03:00").json()
    url = f"/integrantes/{yo}/atenciones/{otra['id']}/acompanante"

    choque = client.put(url, json={"cuenta_id": primo}, headers=hija)
    assert choque.status_code == 409 and "otra atención a esa hora" in choque.json()["detail"]
    assert len(choque.json()["choques"]) == 1
    assert client.put(url, json={"cuenta_id": primo, "forzar": True}, headers=hija).json()["acompanante_id"] == primo

    sin_choque = nueva_atencion(client, hija, yo, fecha="2026-03-12T12:00:00-03:00").json()
    url = f"/integrantes/{yo}/atenciones/{sin_choque['id']}/acompanante"
    assert client.put(url, json={"cuenta_id": primo}, headers=hija).status_code == 200


def test_acompanante_debe_tener_acceso(client, escenario):
    familia, hija, abuela, yo = escenario
    admin = str(familia["cuentas"]["admin.prueba"].id)
    a = nueva_atencion(client, hija, abuela, fecha="2026-03-12T10:00:00-03:00").json()
    r = client.put(f"/integrantes/{abuela}/atenciones/{a['id']}/acompanante", json={"cuenta_id": admin}, headers=hija)
    assert r.status_code == 409 and "no tiene acceso" in r.json()["detail"]


def test_atencion_privada_no_aparece_a_terceros(client, db, escenario):
    familia, hija, abuela, yo = escenario
    primo = token(client, "primo.prueba")
    privada = nueva_atencion(client, hija, yo, tipo="consulta", especialidad="salud mental",
                             fecha="2026-03-15T18:00:00-03:00").json()
    publica = nueva_atencion(client, hija, yo, tipo="dental", fecha="2026-03-16T18:00:00-03:00").json()
    r = client.put(f"/integrantes/{yo}/atenciones/{privada['id']}/privacidad", json={"privado": True}, headers=hija)
    assert r.status_code == 200 and r.json()["privado"] is True

    assert ids(client.get("/agenda", params=RANGO, headers=primo).json()) == [publica["id"]]
    assert ids(client.get(f"/integrantes/{yo}/atenciones", headers=primo).json()) == [publica["id"]]
    oculta = client.get(f"/integrantes/{yo}/atenciones/{privada['id']}", headers=primo)
    inexistente = client.get(f"/integrantes/{yo}/atenciones/00000000-0000-4000-8000-000000000000", headers=primo)
    assert oculta.status_code == inexistente.status_code == 404 and oculta.json() == inexistente.json()
    assert familia["cuentas"]["primo.prueba"].id not in r_destinatarios(db, privada["id"])

    client.put(f"/integrantes/{yo}/atenciones/{privada['id']}/privacidad",
               json={"privado": True, "cuentas": [str(familia["cuentas"]["primo.prueba"].id)]}, headers=hija)
    assert privada["id"] in ids(client.get("/agenda", params=RANGO, headers=primo).json())


def r_destinatarios(db, evento_id):
    ev = db.get(CareEvent, evento_id)
    ev.companion_account_id = None
    return r.destinatarios(db, ev, r.PARA_CUIDADORES) | r.destinatarios(db, ev, r.PARA_PACIENTE)


def test_solo_el_titular_marca_privado(client, escenario):
    familia, hija, abuela, yo = escenario
    a = nueva_atencion(client, hija, abuela, fecha="2026-03-12T10:00:00-03:00").json()
    r = client.put(f"/integrantes/{abuela}/atenciones/{a['id']}/privacidad", json={"privado": True}, headers=hija)
    assert r.status_code == 403
