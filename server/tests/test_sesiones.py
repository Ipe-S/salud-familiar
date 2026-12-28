from app.models import Device
from tests.conftest import auth, ingresar


def renovar(client, token):
    return client.post("/sesiones/renovar", json={"token_renovacion": token})


def test_acceso_vence_a_los_15_minutos_y_se_renueva(client, crear_cuenta, reloj):
    crear_cuenta()
    sesion = ingresar(client).json()
    reloj.avanzar(minutes=15)
    assert client.get("/cuentas/yo", headers=auth(sesion["token_acceso"])).status_code == 401

    nueva = renovar(client, sesion["token_renovacion"])
    assert nueva.status_code == 200
    nueva = nueva.json()
    assert nueva["token_renovacion"] != sesion["token_renovacion"]
    assert nueva["dispositivo_id"] == sesion["dispositivo_id"]
    assert client.get("/cuentas/yo", headers=auth(nueva["token_acceso"])).status_code == 200


def test_token_reutilizado_cierra_la_sesion_del_dispositivo(client, crear_cuenta, reloj, db):
    crear_cuenta()
    original = ingresar(client).json()
    rotada = renovar(client, original["token_renovacion"]).json()

    assert renovar(client, original["token_renovacion"]).status_code == 401

    assert client.get("/cuentas/yo", headers=auth(rotada["token_acceso"])).status_code == 401
    assert renovar(client, rotada["token_renovacion"]).status_code == 401
    db.expire_all()
    assert db.get(Device, rotada["dispositivo_id"]).revoked_at is not None


def test_reutilizacion_no_afecta_otros_dispositivos(client, crear_cuenta):
    crear_cuenta()
    telefono = ingresar(client, dispositivo="Teléfono").json()
    tablet = ingresar(client, dispositivo="Tablet").json()
    renovar(client, telefono["token_renovacion"])
    renovar(client, telefono["token_renovacion"])
    assert client.get("/cuentas/yo", headers=auth(tablet["token_acceso"])).status_code == 200


def test_uso_habitual_mantiene_la_sesion(client, crear_cuenta, reloj):
    crear_cuenta()
    token = ingresar(client).json()["token_renovacion"]
    for _ in range(4):
        reloj.avanzar(days=59)
        r = renovar(client, token)
        assert r.status_code == 200
        token = r.json()["token_renovacion"]


def test_sesion_vence_tras_60_dias_sin_uso(client, crear_cuenta, reloj):
    crear_cuenta()
    token = ingresar(client).json()["token_renovacion"]
    reloj.avanzar(days=60)
    assert renovar(client, token).status_code == 401


def test_listar_y_revocar_dispositivos(client, crear_cuenta):
    crear_cuenta()
    telefono = ingresar(client, dispositivo="Teléfono de Ana").json()
    perdido = ingresar(client, dispositivo="Teléfono antiguo").json()

    lista = client.get("/dispositivos", headers=auth(telefono["token_acceso"])).json()
    assert {d["nombre"]: d["actual"] for d in lista} == {"Teléfono de Ana": True, "Teléfono antiguo": False}

    r = client.delete(f"/dispositivos/{perdido['dispositivo_id']}", headers=auth(telefono["token_acceso"]))
    assert r.status_code == 204
    assert client.get("/cuentas/yo", headers=auth(perdido["token_acceso"])).status_code == 401
    assert renovar(client, perdido["token_renovacion"]).status_code == 401
    assert client.get("/cuentas/yo", headers=auth(telefono["token_acceso"])).status_code == 200
    lista = client.get("/dispositivos", headers=auth(telefono["token_acceso"])).json()
    assert [d["nombre"] for d in lista] == ["Teléfono de Ana"]


def test_no_se_puede_revocar_dispositivo_ajeno(client, crear_cuenta):
    crear_cuenta("ana.prueba")
    crear_cuenta("beto.prueba")
    ana = ingresar(client, usuario="ana.prueba").json()
    beto = ingresar(client, usuario="beto.prueba").json()
    r = client.delete(f"/dispositivos/{beto['dispositivo_id']}", headers=auth(ana["token_acceso"]))
    assert r.status_code == 404
    assert client.get("/cuentas/yo", headers=auth(beto["token_acceso"])).status_code == 200


def test_cerrar_sesion_en_este_dispositivo(client, crear_cuenta):
    crear_cuenta()
    sesion = ingresar(client).json()
    assert client.delete("/sesiones/actual", headers=auth(sesion["token_acceso"])).status_code == 204
    assert client.get("/cuentas/yo", headers=auth(sesion["token_acceso"])).status_code == 401
    assert renovar(client, sesion["token_renovacion"]).status_code == 401
