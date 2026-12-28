from tests.conftest import auth, registrar

NUEVA = "contraseña-abuela-123"


def invitar(client, familia, integrante=None):
    integrante = integrante or familia["abuela"]
    return client.post(f"/integrantes/{integrante}/invitacion", headers=familia["t"]["admin.prueba"])


def usar(client, codigo, usuario="abuela.prueba", contrasena=NUEVA):
    return client.post("/invitaciones/usar", json={"codigo": codigo, "usuario": usuario, "contrasena": contrasena,
                                                    "dispositivo": "Teléfono de la abuela"})


def test_invitacion_vigente_crea_cuenta_vinculada(client, familia, reloj):
    codigo = invitar(client, familia).json()["codigo"]
    reloj.avanzar(hours=47, minutes=59)
    r = usar(client, codigo)
    assert r.status_code == 200
    yo = client.get("/cuentas/yo", headers=auth(r.json()["token_acceso"])).json()
    assert yo["integrante_id"] == familia["abuela"] and yo["administrador"] is False

    ficha = client.get(f"/integrantes/{familia['abuela']}", headers=auth(r.json()["token_acceso"])).json()
    assert ficha["acceso"] == "gestionar" and ficha["tiene_cuenta"] is True


def test_invitacion_vencida_a_las_48_horas(client, familia, reloj):
    codigo = invitar(client, familia).json()["codigo"]
    reloj.avanzar(hours=48)
    assert usar(client, codigo).status_code == 400


def test_invitacion_reutilizada(client, familia):
    codigo = invitar(client, familia).json()["codigo"]
    assert usar(client, codigo).status_code == 200
    assert usar(client, codigo, usuario="otra.persona").status_code == 400


def test_rechazo_no_revela_datos_de_la_familia(client, familia, reloj):
    usado = invitar(client, familia).json()["codigo"]
    usar(client, usado)
    tio = registrar(client, familia["t"]["admin.prueba"], nombre="Tío Ficticio", parentesco="tío").json()["id"]
    vencido = invitar(client, familia, tio).json()["codigo"]
    reloj.avanzar(hours=49)

    respuestas = [usar(client, c, usuario="intruso.prueba") for c in (usado, vencido, "ZZZZ-ZZZZ-ZZZZ")]
    assert {r.status_code for r in respuestas} == {400}
    assert len({r.text for r in respuestas}) == 1
    assert "Ficticia" not in respuestas[0].text and "Ficticio" not in respuestas[0].text


def test_nueva_invitacion_anula_la_anterior(client, familia):
    anterior = invitar(client, familia).json()["codigo"]
    nueva = invitar(client, familia).json()["codigo"]
    assert usar(client, anterior).status_code == 400
    assert usar(client, nueva).status_code == 200


def test_usuario_ocupado_o_contrasena_corta_no_consumen_la_invitacion(client, familia):
    codigo = invitar(client, familia).json()["codigo"]
    assert usar(client, codigo, usuario="hija.prueba").status_code == 409
    assert usar(client, codigo, contrasena="corta").status_code == 400
    assert usar(client, codigo).status_code == 200


def test_solo_el_administrador_invita_y_no_a_quien_ya_tiene_cuenta(client, familia):
    hija = familia["cuentas"]["hija.prueba"]
    assert client.post(f"/integrantes/{familia['abuela']}/invitacion", headers=familia["t"]["hija.prueba"]).status_code == 404
    assert invitar(client, familia, hija.member_id).status_code == 409


def test_integrante_archivado_no_se_invita_ni_usa_invitacion(client, familia):
    codigo = invitar(client, familia).json()["codigo"]
    client.post(f"/integrantes/{familia['abuela']}/archivar", headers=familia["t"]["admin.prueba"])
    assert usar(client, codigo).status_code == 400
    assert invitar(client, familia).status_code == 409
