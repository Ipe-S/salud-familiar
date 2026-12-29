import io

import pytest

from app import cli
from app.cuentas import servicio
from app.models import Account, Device
from tests.conftest import CONTRASENA, auth, ingresar


def test_contrasena_se_guarda_con_argon2id(crear_cuenta):
    cuenta = crear_cuenta()
    assert cuenta.password_hash.startswith("$argon2id$")
    assert CONTRASENA not in cuenta.password_hash


@pytest.mark.parametrize("contrasena", ["corta", "a" * 11, "a" * 129])
def test_contrasena_fuera_de_largo_se_rechaza(crear_cuenta, contrasena):
    with pytest.raises(servicio.ContrasenaInvalida):
        crear_cuenta(contrasena=contrasena)


def test_contrasena_de_12_caracteres_se_acepta(crear_cuenta):
    crear_cuenta(contrasena="a" * 12)


def test_usuario_repetido_se_rechaza(crear_cuenta):
    crear_cuenta("ana.prueba")
    with pytest.raises(servicio.UsuarioExiste):
        crear_cuenta("Ana.Prueba")


def test_credenciales_correctas_abren_sesion_del_dispositivo(client, crear_cuenta, db):
    cuenta = crear_cuenta()
    r = ingresar(client, usuario=" Ana.Prueba ", dispositivo="Teléfono de Ana")
    assert r.status_code == 200
    sesion = r.json()
    assert sesion["expira_en"] == 900
    dispositivo = db.get(Device, sesion["dispositivo_id"])
    assert dispositivo.account_id == cuenta.id and dispositivo.name == "Teléfono de Ana"

    yo = client.get("/cuentas/yo", headers=auth(sesion["token_acceso"]))
    assert yo.status_code == 200
    assert yo.json()["usuario"] == "ana.prueba"


def test_sin_token_o_con_token_falso_se_rechaza(client):
    assert client.get("/cuentas/yo").status_code == 401
    assert client.get("/cuentas/yo", headers=auth("inventado")).status_code == 401


def test_contrasena_incorrecta_y_usuario_inexistente_responden_igual(client, crear_cuenta):
    crear_cuenta()
    mala = ingresar(client, contrasena="otra-contraseña-x")
    inexistente = ingresar(client, usuario="nadie.existe")
    assert mala.status_code == inexistente.status_code == 401
    assert mala.json() == inexistente.json()


def test_cinco_fallos_bloquean_15_minutos(client, crear_cuenta, reloj):
    crear_cuenta()
    for _ in range(5):
        assert ingresar(client, contrasena="otra-contraseña-x").status_code == 401

    bloqueado = ingresar(client)
    assert bloqueado.status_code == 429

    reloj.avanzar(minutes=14, seconds=59)
    assert ingresar(client).status_code == 429

    reloj.avanzar(seconds=1)
    assert ingresar(client).status_code == 200


def test_bloqueo_no_revela_si_la_cuenta_existe(client, crear_cuenta, reloj):
    crear_cuenta()
    for usuario in ("ana.prueba", "nadie.existe"):
        for _ in range(5):
            ingresar(client, usuario=usuario, contrasena="otra-contraseña-x")
    existe = ingresar(client, usuario="ana.prueba")
    no_existe = ingresar(client, usuario="nadie.existe")
    assert existe.status_code == no_existe.status_code == 429
    assert existe.json() == no_existe.json()


def test_un_ingreso_correcto_reinicia_los_fallos(client, crear_cuenta, reloj):
    crear_cuenta()
    for _ in range(4):
        ingresar(client, contrasena="otra-contraseña-x")
    assert ingresar(client).status_code == 200
    for _ in range(4):
        assert ingresar(client, contrasena="otra-contraseña-x").status_code == 401
    assert ingresar(client).status_code == 200


def test_cuenta_desactivada_no_ingresa_y_pierde_sesiones(client, crear_cuenta, db):
    crear_cuenta()
    token = ingresar(client).json()["token_acceso"]
    servicio.set_status(db, "ana.prueba", "desactivada")
    assert client.get("/cuentas/yo", headers=auth(token)).status_code == 401
    assert ingresar(client).status_code == 401


def test_comando_crear_cuenta(db, monkeypatch, capsys, migrada):
    monkeypatch.setattr("sys.stdin", io.StringIO(CONTRASENA + "\n"))
    assert cli.main(["crear-cuenta", "--usuario", "admin.prueba", "--nombre", "Admin Ficticio",
                     "--nacimiento", "1975-01-02", "--parentesco", "madre", "--admin"]) == 0
    assert "creada" in capsys.readouterr().out
    cuenta = servicio.find_account(db, "admin.prueba")
    assert isinstance(cuenta, Account) and cuenta.is_admin


def test_guarda_la_version_de_la_app_sin_el_resto_del_agente(client, crear_cuenta):
    from app.cuentas.dependencias import version_app

    assert version_app("SaludFamiliar/0.7.0 (Android 16)") == "0.7.0 · Android 16"
    assert version_app("okhttp/4.12.0") is None and version_app(None) is None
    crear_cuenta("ana.version")
    t = client.post("/sesiones", json={"usuario": "ana.version", "contrasena": CONTRASENA, "dispositivo": "Teléfono"}).json()
    h = {"Authorization": f"Bearer {t['token_acceso']}", "User-Agent": "SaludFamiliar/0.7.0 (Android 16)"}
    assert client.get("/dispositivos", headers=h).json()[0]["version_app"] == "0.7.0 · Android 16"
