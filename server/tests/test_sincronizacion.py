
import pytest
from sqlalchemy import func, select

from app import clock
from app.atenciones import rutas as atenciones_rutas
from app.models import CareEvent, IdempotencyKey
from tests.conftest import auth, dar_permiso, ingresar, nueva_atencion, token

FECHA = "2026-03-10T08:30:00-03:00"


@pytest.fixture
def hija(client, reloj, familia):
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    dar_permiso(client, familia, familia["abuela"], "primo.prueba", "ver")
    return auth(ingresar(client, usuario="hija.prueba").json()["token_acceso"])


def eventos(db) -> int:
    return db.scalar(select(func.count()).select_from(CareEvent))


def test_reenvio_con_la_misma_clave_no_duplica(client, db, familia, hija):
    url, clave = f"/integrantes/{familia['abuela']}/atenciones", {"Idempotency-Key": "crear-control-1"}
    primera = client.post(url, json={"tipo": "control", "fecha": FECHA}, headers={**hija, **clave})
    segunda = client.post(url, json={"tipo": "control", "fecha": FECHA}, headers={**hija, **clave})
    assert primera.status_code == segunda.status_code == 201
    assert segunda.json()["id"] == primera.json()["id"] and segunda.headers["Idempotent-Replay"] == "true"
    assert eventos(db) == 1
    otra = client.post(url, json={"tipo": "control", "fecha": FECHA}, headers={**hija, "Idempotency-Key": "otra"})
    assert otra.json()["id"] != primera.json()["id"] and eventos(db) == 2


def test_corte_antes_de_terminar_permite_reintentar(client, db, familia, hija, monkeypatch):
    url, clave = f"/integrantes/{familia['abuela']}/atenciones", {"Idempotency-Key": "con-corte"}
    original = atenciones_rutas.servicio.crear

    def se_cae(*args, **kwargs):
        raise ConnectionError("el servidor se cayó a mitad de la solicitud")

    monkeypatch.setattr(atenciones_rutas.servicio, "crear", se_cae)
    from fastapi.testclient import TestClient
    from app.main import app
    assert TestClient(app, raise_server_exceptions=False).post(url, json={"tipo": "control"}, headers={**hija, **clave}).status_code == 500
    monkeypatch.setattr(atenciones_rutas.servicio, "crear", original)
    assert client.post(url, json={"tipo": "control"}, headers={**hija, **clave}).status_code == 201
    assert eventos(db) == 1


def test_solicitud_en_curso_y_reserva_abandonada(client, db, reloj, familia, hija):
    url = f"/integrantes/{familia['abuela']}/atenciones"
    device_id = db.scalar(select(IdempotencyKey.device_id).limit(1))
    assert device_id is None
    client.post(url, json={"tipo": "control"}, headers={**hija, "Idempotency-Key": "k1"})
    fila = db.scalars(select(IdempotencyKey)).one()
    db.add(IdempotencyKey(device_id=fila.device_id, key="k2", method="POST", path=url, created_at=clock.now()))
    db.commit()
    en_curso = client.post(url, json={"tipo": "control"}, headers={**hija, "Idempotency-Key": "k2"})
    assert en_curso.status_code == 409 and en_curso.headers["Retry-After"] == "5"
    reloj.avanzar(seconds=61)
    assert client.post(url, json={"tipo": "control"}, headers={**hija, "Idempotency-Key": "k2"}).status_code == 201


def test_la_misma_clave_en_otra_ruta_se_rechaza(client, familia, hija):
    base = f"/integrantes/{familia['abuela']}"
    client.post(f"{base}/atenciones", json={"tipo": "control"}, headers={**hija, "Idempotency-Key": "k"})
    r = client.post(f"{base}/series", json={"tipo": "kinesiologia", "sesiones": 10}, headers={**hija, "Idempotency-Key": "k"})
    assert r.status_code == 422


def test_sincronizacion_completa_e_incremental(client, db, reloj, familia, hija):
    base = f"/integrantes/{familia['abuela']}"
    nueva_atencion(client, hija, familia["abuela"], fecha=FECHA)
    med = client.post(f"{base}/medicamentos", headers=hija, json={
        "nombre": "Losartán", "dosis": "1 comprimido", "horario": {"tipo": "horas", "horas": ["08:00"]},
        "inicio": "2026-03-01", "confirmado": True}).json()
    completa = client.get("/sincronizacion", headers=hija).json()
    assert completa["completa"] is True and {i["nombre"] for i in completa["integrantes"]} >= {"Abuela Ficticia"}
    assert len(completa["atenciones"]) == 1 and [m["nombre"] for m in completa["medicamentos"]] == ["Losartán"]

    reloj.avanzar(minutes=10)
    hija = token(client, "hija.prueba")
    solapada = client.get("/sincronizacion", params={"desde": completa["cursor"]}, headers=hija).json()
    assert len(solapada["atenciones"]) == 1  # el cursor retrocede 2 minutos: puede repetir, nunca pierde
    cursor = solapada["cursor"]
    assert client.get("/sincronizacion", params={"desde": cursor}, headers=hija).json()["atenciones"] == []
    client.post(f"{base}/medicamentos/{med['id']}/stock", json={"tipo": "retiro", "cantidad": 30}, headers=hija)
    client.put(f"{base}/medicamentos/{med['id']}/tomas/{med['id']}:2026-03-01T08:00", json={"estado": "tomada"}, headers=hija)
    cambios = client.get("/sincronizacion", params={"desde": cursor}, headers=hija).json()
    assert [m["stock"] for m in cambios["medicamentos"]] == ["29.00"]
    assert [t["estado"] for t in cambios["tomas"]] == ["tomada"]


def test_registro_que_deja_de_ser_visible_y_permiso_revocado(client, db, reloj, familia, hija):
    yo = familia["cuentas"]["hija.prueba"].member_id
    primo_id = familia["cuentas"]["primo.prueba"].id
    dar_permiso(client, familia, yo, "primo.prueba", "ver", como="hija.prueba")
    privada = nueva_atencion(client, hija, yo, fecha=FECHA).json()
    primo = token(client, "primo.prueba")
    cursor = client.get("/sincronizacion", headers=primo).json()["cursor"]
    reloj.avanzar(minutes=10)
    client.put(f"/integrantes/{yo}/atenciones/{privada['id']}/privacidad", json={"privado": True},
               headers=token(client, "hija.prueba"))
    primo = token(client, "primo.prueba")
    assert client.get("/sincronizacion", params={"desde": cursor}, headers=primo).json()["atenciones_ocultas"] == [privada["id"]]

    client.delete(f"/integrantes/{yo}/permisos/{primo_id}", headers=token(client, "hija.prueba"))
    nombres = {i["nombre"] for i in client.get("/sincronizacion", headers=primo).json()["integrantes"]}
    assert "Integrante ficticio hija.prueba" not in nombres and "Abuela Ficticia" in nombres


def test_la_sincronizacion_trae_los_avisos_sin_leer(client, db, reloj, familia, hija):
    from app.models import Notice

    cuenta = familia["cuentas"]["hija.prueba"].id
    db.add_all([Notice(account_id=cuenta, member_id=familia["abuela"], kind="stock_bajo", resource_id="00000000-0000-4000-8000-0000000000aa:stock_bajo:2026-10", created_at=reloj.actual),
                Notice(account_id=cuenta, member_id=None, kind="respaldo_fallido", read_at=reloj.actual, created_at=reloj.actual)])
    db.commit()
    avisos = client.get("/sincronizacion", headers=hija).json()["avisos"]
    assert [(a["tipo"], a["critico"]) for a in avisos] == [("stock_bajo", False)]
    client.post(f"/avisos/{avisos[0]['id']}/leido", headers=hija)
    assert client.get("/sincronizacion", headers=hija).json()["avisos"] == []


def test_la_sincronizacion_trae_el_catalogo_de_contactos(client, db, reloj, hija):
    from app.models import ContactChannel

    db.add(ContactChannel(name="Salud Responde", kind="orientacion", phone="600 360 7777", source_url="https://saludresponde.minsal.cl/",
                          reviewed_on=reloj.actual.date(), updated_at=reloj.actual))
    db.commit()
    contactos = client.get("/sincronizacion", headers=hija).json()["contactos"]
    assert [(c["nombre"], c["telefono"]) for c in contactos] == [("Salud Responde", "600 360 7777")]
