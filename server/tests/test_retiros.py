from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app.models import ContactChannel, Notice
from app.retiros import avisos
from tests.conftest import dar_permiso, token

SCL = ZoneInfo("America/Santiago")
MED = {"nombre": "Losartán", "dosis": "1 comprimido", "horario": {"tipo": "horas", "horas": ["08:00", "20:00"]},
       "inicio": "2026-03-01", "permanente": True, "confirmado": True}


@pytest.fixture
def receta(client, db, reloj, familia):
    db.add(ContactChannel(name="Superintendencia de Salud", kind="reclamo", phone="600 836 9000",
                          source_url="https://www.supersalud.gob.cl/", reviewed_on=date(2026, 1, 1), updated_at=reloj()))
    db.commit()
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    hija, base = familia["t"]["hija.prueba"], f"/integrantes/{familia['abuela']}"
    med = client.post(f"{base}/medicamentos", json=MED, headers=hija).json()
    r = client.post(f"{base}/recetas", headers=hija, json={
        "emitida": "2026-03-01", "vence": "2026-08-31", "entregas": 6, "lugar_retiro": "cesfam",
        "medicamentos": [{"medicamento_id": med["id"], "cantidad": 60}]})
    assert r.status_code == 201, r.text
    return base, hija, med, r.json()


def stock(client, base, hija, med):
    return client.get(f"{base}/medicamentos/{med['id']}/stock", headers=hija).json()["stock"]


def resultado(client, base, hija, retiro, **datos):
    return client.post(f"{base}/retiros/{retiro['id']}/resultado", json=datos, headers=hija)


def test_receta_mensual_propone_seis_fechas_ajustables(client, receta):
    base, hija, med, r = receta
    assert [x["fecha"] for x in r["retiros"]] == ["2026-03-01", "2026-04-01", "2026-05-01", "2026-06-01",
                                                  "2026-07-01", "2026-08-01"]
    cambio = client.patch(f"{base}/retiros/{r['retiros'][1]['id']}", headers=hija,
                          json={"fecha": "2026-04-03", "ventana": "08:00 a 12:00", "llevar": "carnet y receta", "version": 1})
    assert cambio.json()["fecha"] == "2026-04-03" and cambio.json()["version"] == 2


def test_retiro_completo_suma_al_stock(client, receta):
    base, hija, med, r = receta
    assert resultado(client, base, hija, r["retiros"][0], estado="completo").json()["estado"] == "completo"
    assert stock(client, base, hija, med) == "60.00"
    assert resultado(client, base, hija, r["retiros"][0], estado="completo").status_code == 409


def test_entrega_parcial_deja_pendiente_con_seguimiento(client, receta):
    base, hija, med, r = receta
    x = resultado(client, base, hija, r["retiros"][0], estado="parcial",
                  recibidos=[{"medicamento_id": med["id"], "cantidad": 30}]).json()
    assert x["estado"] == "parcial" and x["seguimiento"] == "2026-03-08"
    assert [(p["nombre"], p["cantidad"]) for p in x["pendientes"]] == [("Losartán", "30.00")]
    assert stock(client, base, hija, med) == "30.00"
    excesivo = resultado(client, base, hija, r["retiros"][1], estado="parcial",
                         recibidos=[{"medicamento_id": med["id"], "cantidad": 61}])
    assert excesivo.status_code == 400


def test_sin_stock_muestra_pendiente_dias_en_casa_y_contactos(client, receta):
    base, hija, med, r = receta
    client.post(f"{base}/medicamentos/{med['id']}/stock", json={"tipo": "compra", "cantidad": 10}, headers=hija)
    x = resultado(client, base, hija, r["retiros"][0], estado="sin_stock", seguimiento="2026-03-04").json()
    assert x["estado"] == "sin_stock" and x["seguimiento"] == "2026-03-04"
    assert x["pendientes"][0]["cantidad"] == "60.00" and x["pendientes"][0]["dias_stock_en_casa"] == 5
    assert [c["telefono"] for c in x["contactos"]] == ["600 836 9000"]
    assert stock(client, base, hija, med) == "10.00"


def test_no_realizado(client, receta):
    base, hija, med, r = receta
    x = resultado(client, base, hija, r["retiros"][0], estado="no_realizado").json()
    assert x["estado"] == "no_realizado" and x["pendientes"][0]["cantidad"] == "60.00"
    assert stock(client, base, hija, med) == "0.00"


def tipos_de_aviso(db, cuenta):
    return sorted(n.kind for n in db.scalars(select(Notice).where(Notice.account_id == cuenta.id)))


def test_avisos_de_receta_retiro_y_stock(client, db, reloj, familia, receta):
    base, hija, med, r = receta
    hija_cuenta = familia["cuentas"]["hija.prueba"]
    resultado(client, base, hija, r["retiros"][0], estado="completo")
    reloj.actual = datetime(2026, 3, 29, 10, tzinfo=SCL)
    avisos.revisar(db)
    assert tipos_de_aviso(db, hija_cuenta) == []
    reloj.actual = datetime(2026, 3, 30, 10, tzinfo=SCL)
    avisos.revisar(db)
    assert tipos_de_aviso(db, hija_cuenta) == [avisos.RETIRO_SIN_ENCARGADO]

    client.post(f"{base}/medicamentos/{med['id']}/stock", json={"tipo": "ajuste", "contada": 10},
                headers=token(client, "hija.prueba"))
    reloj.actual = datetime(2026, 8, 1, 10, tzinfo=SCL)
    avisos.revisar(db)
    avisos.revisar(db)
    assert tipos_de_aviso(db, hija_cuenta).count(avisos.RECETA_POR_VENCER) == 1
    assert avisos.STOCK_BAJO not in tipos_de_aviso(db, hija_cuenta)

    reloj.actual = datetime(2026, 8, 2, 10, tzinfo=SCL)
    avisos.revisar(db)
    assert avisos.STOCK_BAJO in tipos_de_aviso(db, hija_cuenta)
    mensajes = [a["mensaje"] for a in client.get("/avisos", headers=token(client, "hija.prueba")).json()]
    assert any("vence el 31-08-2026" in m for m in mensajes)
    assert any("Losartán" in m and "no hay un retiro programado" in m for m in mensajes)


def test_encargado_ve_su_retiro_pero_no_la_ficha(client, receta, familia):
    base, hija, med, r = receta
    primo_id = str(familia["cuentas"]["primo.prueba"].id)
    client.patch(f"{base}/retiros/{r['retiros'][0]['id']}", headers=hija,
                 json={"encargado_id": primo_id, "ventana": "08:00 a 12:00", "llevar": "carnet de la abuela", "version": 1})
    primo = token(client, "primo.prueba")
    mios = client.get("/retiros/asignados", headers=primo).json()
    assert len(mios) == 1
    assert {k: mios[0][k] for k in ("integrante", "lugar", "ventana", "llevar")} == {
        "integrante": "Abuela Ficticia", "lugar": "cesfam", "ventana": "08:00 a 12:00", "llevar": "carnet de la abuela"}
    assert [(m["nombre"], m["esperado"]) for m in mios[0]["medicamentos"]] == [("Losartán", "60.00")]

    assert client.get(base, headers=primo).status_code == 404
    assert client.get(f"{base}/medicamentos", headers=primo).status_code == 404
    assert client.get(f"{base}/retiros", headers=primo).status_code == 404
    assert client.get(f"/retiros/{r['retiros'][1]['id']}", headers=primo).status_code == 404

    hecho = client.post(f"/retiros/{r['retiros'][0]['id']}/resultado", json={"estado": "completo"}, headers=primo)
    assert hecho.status_code == 200 and hecho.json()["estado"] == "completo"
    assert client.get("/retiros/asignados", headers=primo).json() == []
    assert stock(client, base, hija, med) == "60.00"
