from datetime import date

import pytest

from app.familia import permisos
from app.familia.edad import es_adulto, fecha_mayoria
from tests.conftest import auth, dar_permiso, ingresar, registrar, token

CLAVE_NIETO = "contraseña-nieto-123"


def menor(client, familia, responsable="hija.prueba", nacimiento="2015-06-01"):
    datos = {"nombre": "Nieto Ficticio", "parentesco": "nieto", "nacimiento": nacimiento}
    if responsable:
        datos["responsable_id"] = str(familia["cuentas"][responsable].id)
    return registrar(client, familia["t"]["admin.prueba"], **datos)


def revocar(client, familia, integrante, usuario, como="hija.prueba"):
    return client.delete(f"/integrantes/{integrante}/permisos/{familia['cuentas'][usuario].id}", headers=familia["t"][como])


def test_fecha_de_mayoria_de_edad():
    assert fecha_mayoria(date(2008, 3, 2)) == date(2026, 3, 2)
    assert fecha_mayoria(date(2008, 2, 29)) == date(2026, 3, 1)
    assert not es_adulto(date(2008, 3, 2), date(2026, 3, 1))
    assert es_adulto(date(2008, 3, 2), date(2026, 3, 2))


def test_menor_exige_un_adulto_responsable(client, reloj, familia):
    assert menor(client, familia, responsable=None).status_code == 409
    r = menor(client, familia)
    assert r.status_code == 201
    ficha = client.get(f"/integrantes/{r.json()['id']}", headers=familia["t"]["hija.prueba"]).json()
    assert ficha["acceso"] == "gestionar"


def test_el_responsable_debe_ser_adulto(client, reloj, familia, crear_cuenta):
    familia["cuentas"]["teen.prueba"] = crear_cuenta("teen.prueba", nacimiento=date(2012, 1, 1))
    assert menor(client, familia, responsable="teen.prueba").status_code == 409


def test_no_se_quita_al_ultimo_adulto_responsable(client, reloj, familia, crear_cuenta):
    nieto = menor(client, familia).json()["id"]
    r = revocar(client, familia, nieto, "hija.prueba")
    assert r.status_code == 409 and "adulto" in r.json()["detail"]
    assert dar_permiso(client, familia, nieto, "hija.prueba", "ver", como="hija.prueba").status_code == 409

    familia["cuentas"]["teen.prueba"] = crear_cuenta("teen.prueba", nacimiento=date(2012, 1, 1))
    assert dar_permiso(client, familia, nieto, "teen.prueba", "gestionar", como="hija.prueba").status_code == 204
    assert revocar(client, familia, nieto, "hija.prueba").status_code == 409

    assert dar_permiso(client, familia, nieto, "primo.prueba", "gestionar", como="hija.prueba").status_code == 204
    assert revocar(client, familia, nieto, "hija.prueba").status_code == 204


@pytest.fixture
def cumple_18(client, reloj, familia):
    """Menor que cumple 18 el 2026-03-02, con cuenta propia; reloj en 2026-03-01 12:00 UTC."""
    nieto = menor(client, familia, nacimiento="2008-03-02").json()["id"]
    codigo = client.post(f"/integrantes/{nieto}/invitacion", headers=familia["t"]["admin.prueba"]).json()["codigo"]
    r = client.post("/invitaciones/usar", json={"codigo": codigo, "usuario": "nieto.prueba",
                                                 "contrasena": CLAVE_NIETO, "dispositivo": "Teléfono"})
    return nieto, auth(r.json()["token_acceso"])


def test_aviso_al_cumplir_18_segun_hora_de_chile(client, reloj, familia, cumple_18, db):
    nieto, t_nieto = cumple_18
    assert permisos.revisar_mayoria(db) == 0

    reloj.avanzar(hours=14, minutes=30)  # 02:30 UTC = 23:30 del 1 de marzo en Santiago
    assert permisos.revisar_mayoria(db) == 0

    reloj.avanzar(hours=1)  # 00:30 del 2 de marzo en Santiago
    assert permisos.revisar_mayoria(db) == 2
    assert permisos.revisar_mayoria(db) == 0

    t_nieto = auth(ingresar(client, usuario="nieto.prueba", contrasena=CLAVE_NIETO).json()["token_acceso"])
    for t in (t_nieto, token(client, "hija.prueba")):
        avisos = client.get("/avisos", headers=t).json()
        assert len(avisos) == 1 and avisos[0]["integrante_id"] == nieto and "cumplió 18" in avisos[0]["mensaje"]
    assert client.get("/avisos", headers=token(client, "admin.prueba")).json() == []


def test_al_cumplir_18_el_titular_controla_sus_permisos(client, reloj, familia, cumple_18):
    nieto, t_nieto = cumple_18
    assert client.get(f"/integrantes/{nieto}", headers=t_nieto).json()["acceso"] == "ver"
    reloj.avanzar(days=1)
    t_nieto = auth(ingresar(client, usuario="nieto.prueba", contrasena=CLAVE_NIETO).json()["token_acceso"])
    familia["t"]["hija.prueba"] = token(client, "hija.prueba")
    assert client.get(f"/integrantes/{nieto}", headers=t_nieto).json()["acceso"] == "gestionar"
    assert revocar(client, familia, nieto, "hija.prueba").status_code == 403
    r = client.delete(f"/integrantes/{nieto}/permisos/{familia['cuentas']['hija.prueba'].id}", headers=t_nieto)
    assert r.status_code == 204


def test_no_avisa_a_quien_cumplio_18_hace_tiempo(client, reloj, familia, db):
    reloj.avanzar(days=365)
    assert permisos.revisar_mayoria(db) == 0


def test_marcar_aviso_leido(client, reloj, familia, cumple_18, db):
    reloj.avanzar(days=1)
    permisos.revisar_mayoria(db)
    hija = token(client, "hija.prueba")
    aviso = client.get("/avisos", headers=hija).json()[0]
    assert client.post(f"/avisos/{aviso['id']}/leido", headers=hija).status_code == 204
    assert client.get("/avisos", headers=hija).json()[0]["leido"] is True
    assert client.post(f"/avisos/{aviso['id']}/leido", headers=token(client, "primo.prueba")).status_code == 404
