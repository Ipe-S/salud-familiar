from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app.emergencia import servicio
from app.models import Notice
from tests.conftest import dar_permiso, token

SCL = ZoneInfo("America/Santiago")


@pytest.fixture
def abuela(client, reloj, familia):
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    dar_permiso(client, familia, familia["abuela"], "primo.prueba", "ver")
    return f"/integrantes/{familia['abuela']}/ficha-emergencia", familia["t"]["hija.prueba"]


def valores(ficha) -> dict:
    return {c["clave"]: c["valor"] for c in ficha["campos"]}


def test_campo_vacio_dice_sin_informacion_y_no_que_no_tiene(client, abuela):
    url, hija = abuela
    v = valores(client.get(url, headers=hija).json())
    assert v["alergias"] == v["grupo_sanguineo"] == v["condiciones"] == v["dispositivos"] == "Sin información"
    assert v["medicamentos"] == "Sin información"
    assert "sin alergias" not in str(v).lower()
    assert v["edad"].endswith("años")


def test_datos_registrados_y_medicamentos_al_dia(client, abuela, familia):
    url, hija = abuela
    base = f"/integrantes/{familia['abuela']}"
    client.post(f"{base}/prevision", json={"tipo": "fonasa", "tramo": "B", "desde": "2020-01-01"}, headers=hija)
    med = client.post(f"{base}/medicamentos", headers=hija, json={
        "nombre": "Losartán", "dosis": "1 comprimido", "horario": {"tipo": "horas", "horas": ["08:00"]},
        "inicio": "2026-03-01", "confirmado": True}).json()
    r = client.put(url, headers=hija, json={"grupo_sanguineo": "O+", "alergias": "Penicilina", "version": 1,
                                             "contactos": [{"nombre": "Hija Ficticia", "telefono": "+56 9 1234 5678"}]})
    v = valores(r.json())
    assert (v["grupo_sanguineo"], v["alergias"], v["prevision"]) == ("O+", "Penicilina", "Fonasa tramo B")
    assert v["medicamentos"] == "Losartán (1 comprimido)"
    client.post(f"{base}/medicamentos/{med['id']}/estado", json={"estado": "suspendido"}, headers=hija)
    sync = client.get("/sincronizacion", headers=token(client, "hija.prueba")).json()
    ficha = next(f for f in sync["fichas"] if f["integrante_id"] == familia["abuela"])
    assert valores(ficha)["medicamentos"] == "Sin información"
    malo = client.put(url, headers=hija, json={"version": 2, "contactos": [{"nombre": "X", "telefono": "llamar"}]})
    assert malo.status_code == 400


def test_revision_cada_seis_meses(client, db, reloj, familia, abuela):
    url, hija = abuela
    assert client.get(url, headers=hija).json()["sin_revisar"] is True
    assert client.post(f"{url}/confirmar", headers=hija).json()["sin_revisar"] is False
    reloj.actual = reloj.actual + timedelta(days=181)
    servicio.revisar(db)
    assert db.scalars(select(Notice).where(Notice.kind == servicio.SIN_REVISAR)).all() == []
    reloj.actual = reloj.actual + timedelta(days=2)
    servicio.revisar(db)
    servicio.revisar(db)
    avisados = {n.account_id for n in db.scalars(select(Notice).where(Notice.kind == servicio.SIN_REVISAR))}
    assert avisados == {familia["cuentas"]["hija.prueba"].id}
    hija = token(client, "hija.prueba")
    assert client.get(url, headers=hija).json()["sin_revisar"] is True
    assert any("más de 6 meses sin revisión" in a["mensaje"] for a in client.get("/avisos", headers=hija).json())


def test_version_reducida_desactivada_por_defecto_y_solo_con_campos_elegidos(client, abuela, familia):
    url, hija = abuela
    ficha = client.get(url, headers=hija).json()
    assert ficha["pantalla_bloqueada"] is False and ficha["puede_cambiar_pantalla_bloqueada"] is True
    sync = client.get("/sincronizacion", headers=hija).json()
    assert sync["fichas_pantalla_bloqueada"] == []
    client.put(url, headers=hija, json={"alergias": "Penicilina", "condiciones": "Diabetes", "version": 1,
                                         "contactos": [{"nombre": "Hija", "telefono": "+56 9 1111 1111"}]})
    r = client.put(f"{url}/pantalla-bloqueada", json={"activa": True, "campos": ["alergias"]}, headers=hija)
    assert r.json()["pantalla_bloqueada"] is True
    reducida = client.get("/sincronizacion", headers=hija).json()["fichas_pantalla_bloqueada"][0]
    assert [c["clave"] for c in reducida["campos"]] == ["alergias"] and reducida["contactos"][0]["nombre"] == "Hija"
    primo = token(client, "primo.prueba")
    assert client.put(f"{url}/pantalla-bloqueada", json={"activa": False}, headers=primo).status_code == 403


def test_adulto_con_cuenta_decide_su_propia_pantalla_bloqueada(client, familia):
    yo = familia["cuentas"]["hija.prueba"].member_id
    dar_permiso(client, familia, yo, "primo.prueba", "gestionar", como="hija.prueba")
    url = f"/integrantes/{yo}/ficha-emergencia"
    primo = token(client, "primo.prueba")
    assert client.get(url, headers=primo).json()["puede_cambiar_pantalla_bloqueada"] is False
    assert client.put(f"{url}/pantalla-bloqueada", json={"activa": True, "campos": ["alergias"]}, headers=primo).status_code == 403
    r = client.put(f"{url}/pantalla-bloqueada", json={"activa": True, "campos": ["alergias"]}, headers=token(client, "hija.prueba"))
    assert r.status_code == 200
