import re

import pytest

from app import cli
from tests.conftest import CONTRASENA, auth, ingresar

NUEVA = "contraseña-nueva-123"


@pytest.fixture
def admin_y_familiar(client, crear_cuenta):
    crear_cuenta("admin.prueba", admin=True)
    crear_cuenta("abuelo.prueba")
    return ingresar(client, usuario="admin.prueba").json()["token_acceso"]


def generar(client, token, usuario="abuelo.prueba"):
    return client.post("/recuperaciones", json={"usuario": usuario}, headers=auth(token))


def usar(client, codigo, usuario="abuelo.prueba", contrasena=NUEVA):
    return client.post("/recuperaciones/usar", json={"usuario": usuario, "codigo": codigo, "contrasena_nueva": contrasena})


def test_codigo_vigente_cambia_contrasena_y_cierra_sesiones(client, admin_y_familiar, reloj):
    sesion_vieja = ingresar(client, usuario="abuelo.prueba").json()
    r = generar(client, admin_y_familiar)
    assert r.status_code == 200
    assert re.fullmatch(r"[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}", r.json()["codigo"])

    assert usar(client, r.json()["codigo"]).status_code == 204
    assert client.get("/cuentas/yo", headers=auth(sesion_vieja["token_acceso"])).status_code == 401
    assert ingresar(client, usuario="abuelo.prueba").status_code == 401
    assert ingresar(client, usuario="abuelo.prueba", contrasena=NUEVA).status_code == 200


def test_codigo_sirve_una_sola_vez(client, admin_y_familiar):
    codigo = generar(client, admin_y_familiar).json()["codigo"]
    assert usar(client, codigo).status_code == 204
    assert usar(client, codigo, contrasena="otra-contraseña-456").status_code == 400
    assert ingresar(client, usuario="abuelo.prueba", contrasena=NUEVA).status_code == 200


def test_codigo_vence_en_una_hora(client, admin_y_familiar, reloj):
    codigo = generar(client, admin_y_familiar).json()["codigo"]
    reloj.avanzar(minutes=59, seconds=59)
    assert usar(client, codigo).status_code == 204

    codigo = generar(client, admin_y_familiar).json()["codigo"]
    reloj.avanzar(hours=1)
    assert usar(client, codigo, contrasena="otra-contraseña-456").status_code == 400


def test_codigo_acepta_minusculas_y_espacios(client, admin_y_familiar):
    codigo = generar(client, admin_y_familiar).json()["codigo"]
    assert usar(client, codigo.lower().replace("-", " ")).status_code == 204


def test_codigo_nuevo_anula_el_anterior(client, admin_y_familiar):
    anterior = generar(client, admin_y_familiar).json()["codigo"]
    nuevo = generar(client, admin_y_familiar).json()["codigo"]
    assert usar(client, anterior).status_code == 400
    assert usar(client, nuevo).status_code == 204


def test_codigo_de_otra_cuenta_no_sirve(client, admin_y_familiar, crear_cuenta):
    crear_cuenta("tia.prueba")
    codigo = generar(client, admin_y_familiar, usuario="tia.prueba").json()["codigo"]
    assert usar(client, codigo, usuario="abuelo.prueba").status_code == 400


def test_contrasena_corta_no_consume_el_codigo(client, admin_y_familiar):
    codigo = generar(client, admin_y_familiar).json()["codigo"]
    assert usar(client, codigo, contrasena="corta").status_code == 400
    assert usar(client, codigo).status_code == 204


def test_intentos_con_codigos_falsos_se_bloquean(client, admin_y_familiar):
    codigo = generar(client, admin_y_familiar).json()["codigo"]
    for _ in range(5):
        assert usar(client, "AAAA-AAAA-AAAA").status_code == 400
    assert usar(client, codigo).status_code == 429


def test_solo_un_administrador_genera_codigos(client, admin_y_familiar):
    familiar = ingresar(client, usuario="abuelo.prueba").json()["token_acceso"]
    assert generar(client, familiar, usuario="admin.prueba").status_code == 403
    assert generar(client, admin_y_familiar, usuario="admin.prueba").status_code == 400
    assert generar(client, admin_y_familiar, usuario="nadie.existe").status_code == 404
    assert client.post("/recuperaciones", json={"usuario": "abuelo.prueba"}).status_code == 401


def test_comando_de_emergencia(client, crear_cuenta, capsys, reloj):
    crear_cuenta("admin.prueba", admin=True)
    for _ in range(5):
        ingresar(client, usuario="admin.prueba", contrasena="olvidada-por-completo")
    assert ingresar(client, usuario="admin.prueba").status_code == 429

    assert cli.main(["codigo-recuperacion", "--usuario", "admin.prueba"]) == 0
    salida = capsys.readouterr().out
    assert "vence en 60 minutos" in salida
    codigo = re.search(r"[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}", salida).group()

    assert usar(client, codigo, usuario="admin.prueba").status_code == 204
    assert usar(client, codigo, usuario="admin.prueba", contrasena="otra-contraseña-456").status_code == 400
    assert ingresar(client, usuario="admin.prueba", contrasena=NUEVA).status_code == 200


def test_comando_de_emergencia_usuario_inexistente(db, capsys):
    assert cli.main(["codigo-recuperacion", "--usuario", "nadie.existe"]) == 1
    assert CONTRASENA not in capsys.readouterr().err
