from datetime import date

import pytest

from app.atenciones import reglas
from tests.conftest import dar_permiso, nueva_atencion

FECHA = "2026-03-10T08:30:00-03:00"
OTRA_FECHA = "2026-03-17T10:00:00-03:00"


@pytest.fixture
def con_cuidadora(client, reloj, familia):
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    dar_permiso(client, familia, familia["abuela"], "primo.prueba", "ver")
    return familia["abuela"], familia["t"]["hija.prueba"]


@pytest.mark.parametrize("tipo", ["control", "consulta", "terapia", "examen", "procedimiento", "dental", "vacuna", "urgencia"])
def test_todos_los_tipos_de_atencion(client, con_cuidadora, tipo):
    abuela, hija = con_cuidadora
    r = nueva_atencion(client, hija, abuela, tipo=tipo, fecha=FECHA, modalidad="telemedicina")
    assert r.status_code == 201 and r.json()["tipo"] == tipo and r.json()["modalidad"] == "telemedicina"


def test_tipo_desconocido_se_rechaza(client, con_cuidadora):
    abuela, hija = con_cuidadora
    assert nueva_atencion(client, hija, abuela, tipo="masaje").status_code == 422


def test_control_aparece_en_la_agenda_de_quienes_tienen_acceso(client, con_cuidadora, familia):
    abuela, hija = con_cuidadora
    centro = client.post("/centros", json={"nombre": "CESFAM Ficticio", "tipo": "cesfam"}, headers=hija).json()["id"]
    r = nueva_atencion(client, hija, abuela, fecha=FECHA, centro_id=centro, especialidad="medicina general")
    assert r.status_code == 201 and r.json()["estado"] == "agendada"
    rango = {"desde": "2026-03-01T00:00:00-03:00", "hasta": "2026-04-01T00:00:00-03:00"}
    for quien, ve in (("hija.prueba", True), ("primo.prueba", True), ("admin.prueba", False)):
        agenda = client.get("/agenda", params=rango, headers=familia["t"][quien]).json()
        assert [a["id"] for a in agenda] == ([r.json()["id"]] if ve else []), quien


def test_sin_fecha_queda_por_agendar_y_en_espera_cuenta_los_dias(client, con_cuidadora):
    abuela, hija = con_cuidadora
    assert nueva_atencion(client, hija, abuela).json()["estado"] == "por_agendar"
    espera = nueva_atencion(client, hija, abuela, tipo="consulta", especialidad="traumatología", en_espera=True,
                            emitida="2026-01-01").json()
    assert espera["estado"] == "lista_espera" and espera["emitida"] == "2026-01-01" and espera["dias_en_espera"] == 59
    sin_emision = nueva_atencion(client, hija, abuela, en_espera=True).json()
    assert sin_emision["emitida"] == "2026-03-01" and sin_emision["dias_en_espera"] == 0


TRANSICIONES = [
    ("por_agendar", "agendada", True), ("por_agendar", "lista_espera", True), ("por_agendar", "realizada", False),
    ("lista_espera", "agendada", True), ("lista_espera", "confirmada", False),
    ("agendada", "confirmada", True), ("agendada", "reprogramada", True), ("agendada", "inasistencia", True),
    ("confirmada", "realizada", True), ("confirmada", "agendada", False),
    ("realizada", "cancelada", False), ("cancelada", "agendada", False), ("inasistencia", "realizada", False),
]


@pytest.mark.parametrize("actual, nuevo, permitida", TRANSICIONES)
def test_transiciones(actual, nuevo, permitida):
    if permitida:
        reglas.validar_transicion(actual, nuevo, tiene_fecha=True)
    else:
        with pytest.raises(reglas.TransicionInvalida):
            reglas.validar_transicion(actual, nuevo, tiene_fecha=True)


def test_agendar_exige_fecha(client, con_cuidadora):
    abuela, hija = con_cuidadora
    a = nueva_atencion(client, hija, abuela).json()
    url = f"/integrantes/{abuela}/atenciones/{a['id']}/estado"
    assert client.post(url, json={"estado": "agendada"}, headers=hija).status_code == 400
    r = client.post(url, json={"estado": "agendada", "fecha": FECHA}, headers=hija)
    assert r.status_code == 200 and r.json()["estado"] == "agendada"


def test_reprogramacion_reemplaza_fecha_y_la_conserva_en_el_historial(client, con_cuidadora):
    abuela, hija = con_cuidadora
    a = nueva_atencion(client, hija, abuela, fecha=FECHA).json()
    r = client.post(f"/integrantes/{abuela}/atenciones/{a['id']}/estado",
                    json={"estado": "reprogramada", "fecha": OTRA_FECHA}, headers=hija).json()
    assert r["estado"] == "reprogramada" and r["fecha"] == "2026-03-17T13:00:00Z"
    cambio = next(ev for ev in client.get(f"/integrantes/{abuela}/historial", headers=hija).json()
                  if ev["recurso"] == "atencion" and ev["accion"] == "modificar")
    assert cambio["antes"]["starts_at"].startswith("2026-03-10T11:30") and cambio["antes"]["status"] == "agendada"


def test_cambiar_la_fecha_al_editar_reprograma(client, con_cuidadora):
    abuela, hija = con_cuidadora
    a = nueva_atencion(client, hija, abuela, fecha=FECHA).json()
    r = client.patch(f"/integrantes/{abuela}/atenciones/{a['id']}", json={"fecha": OTRA_FECHA, "version": 1}, headers=hija)
    assert r.json()["estado"] == "reprogramada" and r.json()["version"] == 2


def test_dos_ediciones_de_la_misma_version_generan_conflicto(client, con_cuidadora):
    abuela, hija = con_cuidadora
    a = nueva_atencion(client, hija, abuela, fecha=FECHA).json()
    url = f"/integrantes/{abuela}/atenciones/{a['id']}"
    assert client.patch(url, json={"profesional": "Dra. Ficticia", "version": 1}, headers=hija).status_code == 200
    r = client.patch(url, json={"profesional": "Dr. Otro", "version": 1}, headers=hija)
    assert r.status_code == 409
    assert r.json()["actual"]["profesional"] == "Dra. Ficticia" and r.json()["actual"]["version"] == 2


def test_permiso_de_lectura_no_registra_ni_modifica(client, con_cuidadora, familia):
    abuela, hija = con_cuidadora
    primo = familia["t"]["primo.prueba"]
    a = nueva_atencion(client, hija, abuela, fecha=FECHA).json()
    assert nueva_atencion(client, primo, abuela).status_code == 403
    assert client.patch(f"/integrantes/{abuela}/atenciones/{a['id']}", json={"version": 1}, headers=primo).status_code == 403
    assert client.get(f"/integrantes/{abuela}/atenciones/{a['id']}", headers=primo).status_code == 200


def test_sumar_meses():
    assert reglas.sumar_meses(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert reglas.sumar_meses(date(2026, 11, 15), 3) == date(2027, 2, 15)
