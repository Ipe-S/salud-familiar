import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app import auditoria
from app.db import get_engine
from app.familia import rutas_salud
from app.main import app
from app.models import AuditEvent, SupplementaryInsurance
from tests.conftest import dar_permiso, registrar


def historial(client, integrante, headers):
    r = client.get(f"/integrantes/{integrante}/historial", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def eventos(db) -> int:
    return db.scalar(select(func.count()).select_from(AuditEvent))


def test_cambio_registra_quien_cuando_y_valores(client, familia):
    abuela, hija = familia["abuela"], familia["t"]["hija.prueba"]
    dar_permiso(client, familia, abuela, "hija.prueba", "gestionar")
    client.patch(f"/integrantes/{abuela}", json={"nacimiento": "1946-03-11"}, headers=hija)

    cambio = historial(client, abuela, hija)[0]
    assert cambio["accion"] == "modificar" and cambio["recurso"] == "integrante"
    assert cambio["usuario"] == "hija.prueba" and cambio["fecha"]
    assert cambio["antes"] == {"birth_date": "1945-02-10"} and cambio["despues"] == {"birth_date": "1946-03-11"}

    acciones = {(ev["accion"], ev["recurso"], ev["usuario"]) for ev in historial(client, abuela, hija)}
    assert ("crear", "integrante", "admin.prueba") in acciones
    assert ("crear", "permiso", "admin.prueba") in acciones


def test_eliminacion_registra_el_valor_anterior(client, familia):
    abuela, hija = familia["abuela"], familia["t"]["hija.prueba"]
    dar_permiso(client, familia, abuela, "hija.prueba", "gestionar")
    seguro = client.post(f"/integrantes/{abuela}/seguros", json={"aseguradora": "Seguros Ficticios"}, headers=hija).json()
    client.delete(f"/integrantes/{abuela}/seguros/{seguro['id']}", headers=hija)
    ultimo = historial(client, abuela, hija)[0]
    assert (ultimo["accion"], ultimo["recurso"], ultimo["recurso_id"]) == ("eliminar", "seguro", seguro["id"])
    assert ultimo["antes"]["insurer"] == "Seguros Ficticios" and ultimo["despues"] is None


def test_titular_ve_quien_abrio_su_informacion(client, familia):
    hija = familia["cuentas"]["hija.prueba"]
    dar_permiso(client, familia, hija.member_id, "primo.prueba", "ver", como="hija.prueba")
    client.get(f"/integrantes/{hija.member_id}/prevision", headers=familia["t"]["primo.prueba"])
    abierto = historial(client, hija.member_id, familia["t"]["hija.prueba"])[0]
    assert (abierto["accion"], abierto["recurso"], abierto["usuario"]) == ("abrir", "prevision", "primo.prueba")


def test_error_al_guardar_revierte_dato_e_historial(client, familia, db):
    admin = familia["t"]["admin.prueba"]
    registrar(client, admin, nombre="Tío Ficticio", parentesco="tío", run="12.345.678-5")
    abuela = familia["abuela"]
    dar_permiso(client, familia, abuela, "hija.prueba", "gestionar")
    antes = eventos(db)

    r = client.patch(f"/integrantes/{abuela}", json={"run": "12345678-5"}, headers=familia["t"]["hija.prueba"])
    assert r.status_code == 409
    assert eventos(db) == antes
    assert client.get(f"/integrantes/{abuela}", headers=familia["t"]["hija.prueba"]).json()["run"] is None


@pytest.fixture
def cliente_500():
    return TestClient(app, raise_server_exceptions=False)


def test_error_al_registrar_el_historial_revierte_el_dato(cliente_500, familia, db, monkeypatch):
    abuela, hija = familia["abuela"], familia["t"]["hija.prueba"]
    dar_permiso(cliente_500, familia, abuela, "hija.prueba", "gestionar")
    antes = eventos(db)

    def falla(obj):
        raise RuntimeError("falla simulada del historial")

    monkeypatch.setattr(auditoria, "_columnas", falla)
    r = cliente_500.post(f"/integrantes/{abuela}/seguros", json={"aseguradora": "Seguros Ficticios"}, headers=hija)
    assert r.status_code == 500
    assert db.scalar(select(func.count()).select_from(SupplementaryInsurance)) == 0
    assert eventos(db) == antes


def test_sin_registro_de_acceso_no_se_entregan_datos(cliente_500, familia, monkeypatch):
    abuela, hija = familia["abuela"], familia["t"]["hija.prueba"]
    dar_permiso(cliente_500, familia, abuela, "hija.prueba", "gestionar")
    cliente_500.post(f"/integrantes/{abuela}/prevision", json={"tipo": "fonasa", "tramo": "B", "desde": "2020-01-01"}, headers=hija)

    def falla(*args):
        raise RuntimeError("falla simulada del historial")

    monkeypatch.setattr(rutas_salud, "registrar_acceso", falla)
    r = cliente_500.get(f"/integrantes/{abuela}/prevision", headers=hija)
    assert r.status_code == 500 and "fonasa" not in r.text


@pytest.mark.parametrize("sql", ["UPDATE audit_event SET action = 'otra'", "DELETE FROM audit_event", "TRUNCATE audit_event"])
def test_historial_no_se_puede_modificar(familia, sql):
    with pytest.raises(DBAPIError, match="no se puede modificar"):
        with get_engine().begin() as connection:
            connection.execute(text(sql))


def test_la_api_no_ofrece_modificar_el_historial():
    metodos = {m for r in app.routes if isinstance(r, APIRoute) and "historial" in r.path for m in r.methods}
    assert metodos == {"GET"}


def test_historial_requiere_gestionar(client, familia):
    hija = familia["cuentas"]["hija.prueba"]
    assert client.get(f"/integrantes/{hija.member_id}/historial", headers=familia["t"]["admin.prueba"]).status_code == 404
    dar_permiso(client, familia, hija.member_id, "primo.prueba", "ver", como="hija.prueba")
    assert client.get(f"/integrantes/{hija.member_id}/historial", headers=familia["t"]["primo.prueba"]).status_code == 403
