import pytest

from app.familia.run import RunInvalido, normalizar_run
from tests.conftest import dar_permiso, ingresar, registrar


@pytest.mark.parametrize("entrada, esperado", [
    ("12.345.678-5", "12345678-5"),
    ("12345678-5", "12345678-5"),
    ("123456785", "12345678-5"),
    (" 7.654.321-6 ", "7654321-6"),
    ("10.000.013-K", "10000013-K"),
    ("10000013-k", "10000013-K"),
    ("10000013k", "10000013-K"),
    ("10.000.004-0", "10000004-0"),
])
def test_run_valido(entrada, esperado):
    assert normalizar_run(entrada) == esperado


@pytest.mark.parametrize("entrada", [
    "12.345.678-4", "10.000.013-0", "10.000.004-K", "7654321-K", "0-0", "123456789-5", "abc", "", "12.345.678-",
])
def test_run_invalido(entrada):
    with pytest.raises(RunInvalido):
        normalizar_run(entrada)


def test_api_rechaza_run_invalido_y_repetido(client, familia):
    admin = familia["t"]["admin.prueba"]
    r = registrar(client, admin, nombre="Tío Ficticio", parentesco="tío", run="12.345.678-4")
    assert r.status_code == 400 and "RUN no es válido" in r.json()["detail"]
    assert registrar(client, admin, nombre="Tío Ficticio", parentesco="tío", run="12.345.678-5").status_code == 201
    assert registrar(client, admin, nombre="Otro Ficticio", parentesco="tío", run="12345678-5").status_code == 409


def test_integrante_sin_cuenta_y_cuidadores(client, familia):
    admin, hija, abuela = familia["t"]["admin.prueba"], familia["t"]["hija.prueba"], familia["abuela"]
    ficha = client.get(f"/integrantes/{abuela}", headers=admin).json()
    assert {k: v for k, v in ficha.items() if v is not None} == {"id": abuela, "nombre": "Abuela Ficticia", "parentesco": "abuela", "acceso": "basico", "archivado": False}

    assert client.get(f"/integrantes/{abuela}", headers=hija).status_code == 404
    assert dar_permiso(client, familia, abuela, "hija.prueba", "gestionar").status_code == 204
    ficha = client.get(f"/integrantes/{abuela}", headers=hija).json()
    assert ficha["acceso"] == "gestionar" and ficha["nacimiento"] == "1945-02-10" and ficha["tiene_cuenta"] is False


def test_cambio_de_prevision_conserva_historial(client, familia):
    abuela, hija = familia["abuela"], familia["t"]["hija.prueba"]
    dar_permiso(client, familia, abuela, "hija.prueba", "gestionar")
    url = f"/integrantes/{abuela}/prevision"
    assert client.post(url, json={"tipo": "fonasa", "tramo": "B", "desde": "2020-01-01"}, headers=hija).status_code == 201
    assert client.post(url, json={"tipo": "isapre", "isapre": "Isapre Ficticia", "plan": "Plan 1",
                                  "desde": "2026-02-01"}, headers=hija).status_code == 201

    historial = client.get(url, headers=hija).json()
    assert [(p["tipo"], p["desde"]) for p in historial] == [("isapre", "2026-02-01"), ("fonasa", "2020-01-01")]
    assert historial[1]["tramo"] == "B"
    assert client.get(f"/integrantes/{abuela}", headers=hija).json()["prevision"]["tipo"] == "isapre"


@pytest.mark.parametrize("datos", [
    {"tipo": "fonasa", "desde": "2026-01-01"},
    {"tipo": "fonasa", "tramo": "E", "desde": "2026-01-01"},
    {"tipo": "isapre", "desde": "2026-01-01"},
    {"tipo": "otra", "desde": "2026-01-01"},
])
def test_prevision_incompleta_se_rechaza(client, familia, datos):
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    r = client.post(f"/integrantes/{familia['abuela']}/prevision", json=datos, headers=familia["t"]["hija.prueba"])
    assert r.status_code in (400, 422)


def test_centro_compartido_entre_integrantes(client, familia):
    hija, admin = familia["t"]["hija.prueba"], familia["t"]["admin.prueba"]
    tio = registrar(client, admin, nombre="Tío Ficticio", parentesco="tío").json()["id"]
    for integrante in (familia["abuela"], tio):
        dar_permiso(client, familia, integrante, "hija.prueba", "gestionar")
    cesfam = client.post("/centros", json={"nombre": "CESFAM Ficticio", "tipo": "cesfam", "telefono": "+56 2 2000 0000"},
                         headers=hija).json()
    for integrante in (familia["abuela"], tio):
        assert client.put(f"/integrantes/{integrante}/centros/{cesfam['id']}", headers=hija).status_code == 204

    client.patch(f"/centros/{cesfam['id']}", json={"telefono": "+56 2 2999 9999"}, headers=hija)
    for integrante in (familia["abuela"], tio):
        centros = client.get(f"/integrantes/{integrante}/centros", headers=hija).json()
        assert [c["telefono"] for c in centros] == ["+56 2 2999 9999"]


def test_seguros_complementarios(client, familia):
    abuela, hija = familia["abuela"], familia["t"]["hija.prueba"]
    dar_permiso(client, familia, abuela, "hija.prueba", "gestionar")
    seguro = client.post(f"/integrantes/{abuela}/seguros", json={"aseguradora": "Seguros Ficticios", "plan": "Oro"},
                         headers=hija).json()
    assert len(client.get(f"/integrantes/{abuela}/seguros", headers=hija).json()) == 1
    assert client.delete(f"/integrantes/{abuela}/seguros/{seguro['id']}", headers=hija).status_code == 204
    assert client.get(f"/integrantes/{abuela}/seguros", headers=hija).json() == []


def test_solo_el_administrador_registra_y_archiva(client, familia):
    hija = familia["t"]["hija.prueba"]
    assert registrar(client, hija).status_code == 403
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    assert client.post(f"/integrantes/{familia['abuela']}/archivar", headers=hija).status_code == 403
    assert client.post(f"/integrantes/{familia['abuela']}/archivar", headers=familia["t"]["admin.prueba"]).status_code == 204
    assert client.get(f"/integrantes/{familia['abuela']}", headers=hija).json()["archivado"] is True


def test_eliminacion_definitiva_en_dos_pasos(client, familia, reloj):
    admin, primo = familia["t"]["admin.prueba"], familia["cuentas"]["primo.prueba"]
    url = f"/integrantes/{primo.member_id}/eliminacion"
    codigo = client.post(url, headers=admin).json()["codigo"]
    assert client.post(f"{url}/confirmar", json={"codigo": "AAAA-AAAA-AAAA"}, headers=admin).status_code == 409

    reloj.avanzar(minutes=10)
    assert client.post(f"{url}/confirmar", json={"codigo": codigo}, headers=admin).status_code == 409

    codigo = client.post(url, headers=admin).json()["codigo"]
    r = client.post(f"{url}/confirmar", json={"codigo": codigo}, headers=admin)
    assert r.status_code == 200 and "respaldos anteriores" in r.json()["aviso"]
    assert client.get(f"/integrantes/{primo.member_id}", headers=admin).status_code == 404
    assert ingresar(client, usuario="primo.prueba").status_code == 401


def test_administrador_no_se_elimina_a_si_mismo(client, familia):
    admin = familia["cuentas"]["admin.prueba"]
    r = client.post(f"/integrantes/{admin.member_id}/eliminacion", headers=familia["t"]["admin.prueba"])
    assert r.status_code == 409


def test_la_base_rechaza_fonasa_sin_tramo(db, familia):
    from datetime import date

    from sqlalchemy.exc import IntegrityError

    from app.models import HealthCoverage

    db.add(HealthCoverage(member_id=familia["abuela"], kind="fonasa", fonasa_tier=None, start_date=date(2026, 1, 1)))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
