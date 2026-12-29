from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app.atenciones import recordatorios as r
from app.models import CareEvent, Notice
from tests.conftest import dar_permiso, nueva_atencion, token

SANTIAGO = ZoneInfo("America/Santiago")


def local(*args) -> datetime:
    return datetime(*args, tzinfo=SANTIAGO)


@pytest.fixture
def cuidadores(client, reloj, familia):
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    dar_permiso(client, familia, familia["abuela"], "primo.prueba", "ver")
    return familia["abuela"], familia["t"]["hija.prueba"]


def avisos(db, cuenta, tipo):
    return list(db.scalars(select(Notice).where(Notice.account_id == cuenta.id, Notice.kind == tipo)))


def ir_a(reloj, instante: datetime) -> None:
    reloj.actual = instante


def test_examen_con_ayuno_avisa_antes_de_las_22_del_dia_anterior(client, db, reloj, familia, cuidadores):
    abuela, hija = cuidadores
    ev = nueva_atencion(client, hija, abuela, tipo="examen", fecha="2026-03-10T08:30:00-03:00",
                        preparacion="ayuno desde las 22:00", preparacion_desde="2026-03-09T22:00:00-03:00",
                        llevar="orden médica y carnet", acompanante_id=str(familia["cuentas"]["hija.prueba"].id)).json()
    plan = {x.tipo: x.cuando for x in r.planificar(db.get(CareEvent, ev["id"])) if x.tipo == r.PREPARACION}
    assert plan[r.PREPARACION] < local(2026, 3, 9, 22, 0)

    ir_a(reloj, local(2026, 3, 9, 19, 59))
    r.revisar(db)
    assert avisos(db, familia["cuentas"]["hija.prueba"], r.PREPARACION) == []
    ir_a(reloj, local(2026, 3, 9, 20, 0))
    r.revisar(db)
    r.revisar(db)
    assert len(avisos(db, familia["cuentas"]["hija.prueba"], r.PREPARACION)) == 1

    mensajes = [a["mensaje"] for a in client.get("/avisos", headers=token(client, "hija.prueba")).json()]
    assert any("ayuno desde las 22:00" in m and "09-03 a las 22:00" in m for m in mensajes)


def test_recordatorios_7_dias_1_dia_y_3_horas(db, client, cuidadores):
    abuela, hija = cuidadores
    ev = nueva_atencion(client, hija, abuela, fecha="2026-03-20T10:00:00-03:00").json()
    cuando = sorted(x.cuando for x in r.planificar(db.get(CareEvent, ev["id"])) if x.tipo == r.ATENCION)
    assert cuando == [local(2026, 3, 13, 10), local(2026, 3, 19, 10), local(2026, 3, 20, 7)]


def test_reprogramar_reemplaza_los_recordatorios(db, client, cuidadores):
    abuela, hija = cuidadores
    ev = nueva_atencion(client, hija, abuela, fecha="2026-03-20T10:00:00-03:00").json()
    client.post(f"/integrantes/{abuela}/atenciones/{ev['id']}/estado",
                json={"estado": "reprogramada", "fecha": "2026-03-27T10:00:00-03:00"}, headers=hija)
    db.expire_all()
    cuando = {x.cuando for x in r.planificar(db.get(CareEvent, ev["id"])) if x.tipo == r.ATENCION}
    assert local(2026, 3, 19, 10) not in cuando and local(2026, 3, 26, 10) in cuando


def test_procedimiento_sin_acompanante_avisa_y_se_cierra_al_aceptar(client, db, reloj, familia, cuidadores):
    abuela, hija = cuidadores
    ev = nueva_atencion(client, hija, abuela, tipo="procedimiento", fecha="2026-03-20T09:00:00-03:00",
                        requiere_acompanante=True).json()
    ir_a(reloj, local(2026, 3, 17, 9, 1))
    r.revisar(db)
    aviso = avisos(db, familia["cuentas"]["hija.prueba"], r.SIN_ACOMPANANTE)
    assert len(aviso) == 1 and aviso[0].read_at is None

    primo = token(client, "primo.prueba")
    aceptada = client.post(f"/integrantes/{abuela}/atenciones/{ev['id']}/acompanar", json={}, headers=primo).json()
    assert aceptada["acompanante"] == "Integrante ficticio primo.prueba"
    db.expire_all()
    assert avisos(db, familia["cuentas"]["hija.prueba"], r.SIN_ACOMPANANTE)[0].read_at is not None
    assert client.post(f"/integrantes/{abuela}/atenciones/{ev['id']}/acompanar", json={},
                       headers=token(client, "hija.prueba")).status_code == 409


def test_avance_de_la_serie_y_la_inasistencia(client, cuidadores):
    abuela, hija = cuidadores
    serie = client.post(f"/integrantes/{abuela}/series", json={"tipo": "kinesiologia", "sesiones": 10}, headers=hija).json()
    sesiones = [nueva_atencion(client, hija, abuela, tipo="terapia", fecha=f"2026-03-{10 + i}T10:00:00-03:00",
                               serie_id=serie["id"]).json() for i in range(5)]
    for s in sesiones[:4]:
        client.post(f"/integrantes/{abuela}/atenciones/{s['id']}/cerrar", json={}, headers=hija)
    client.post(f"/integrantes/{abuela}/atenciones/{sesiones[4]['id']}/estado", json={"estado": "inasistencia"}, headers=hija)
    avance = client.get(f"/integrantes/{abuela}/series", headers=hija).json()[0]
    assert (avance["realizadas"], avance["pendientes"]) == (4, 6)


def test_resultado_pendiente_avisa_en_la_fecha_estimada(client, db, reloj, familia, cuidadores):
    abuela, hija = cuidadores
    ev = nueva_atencion(client, hija, abuela, tipo="examen", fecha="2026-03-02T08:00:00-03:00").json()
    client.post(f"/integrantes/{abuela}/atenciones/{ev['id']}/cerrar",
                json={"notas": "Se tomó la muestra", "resultado_esperado": "2026-03-09"}, headers=hija)
    pendientes = client.get(f"/integrantes/{abuela}/atenciones", params={"pendientes": True}, headers=hija).json()
    assert [p["id"] for p in pendientes] == [ev["id"]]
    ir_a(reloj, local(2026, 3, 9, 9, 5))
    r.revisar(db)
    assert len(avisos(db, familia["cuentas"]["hija.prueba"], r.RESULTADO)) == 1

    client.post(f"/integrantes/{abuela}/atenciones/{ev['id']}/resultado-recibido", headers=token(client, "hija.prueba"))
    db.expire_all()
    assert not [x for x in r.planificar(db.get(CareEvent, ev["id"])) if x.tipo == r.RESULTADO]


def test_proximo_control_queda_por_agendar_y_avisa_30_dias_antes(client, db, reloj, familia, cuidadores):
    abuela, hija = cuidadores
    ev = nueva_atencion(client, hija, abuela, fecha="2026-03-01T09:00:00-03:00", especialidad="cardiología").json()
    cerrada = client.post(f"/integrantes/{abuela}/atenciones/{ev['id']}/cerrar",
                          json={"proximo_control_meses": 3}, headers=hija).json()
    proximo = cerrada["proximo_control"]
    assert (proximo["estado"], proximo["sugerida"], proximo["especialidad"]) == ("por_agendar", "2026-06-01", "cardiología")
    ir_a(reloj, local(2026, 5, 2, 9, 0))
    r.revisar(db)
    assert len(avisos(db, familia["cuentas"]["hija.prueba"], r.POR_AGENDAR)) == 1
