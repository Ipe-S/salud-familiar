import threading
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.medicamentos import servicio
from app.models import Account, Medication, StockMovement
from tests.conftest import dar_permiso, token

TRATAMIENTO = {
    "nombre": "Losartán", "presentacion": "comprimido 50 mg", "dosis": "1 comprimido", "via": "oral",
    "indicaciones": "tomar con agua", "horario": {"tipo": "horas", "horas": ["08:00", "20:00"]},
    "inicio": "2026-03-01", "permanente": True,
}


@pytest.fixture
def med(client, reloj, familia):
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    dar_permiso(client, familia, familia["abuela"], "primo.prueba", "gestionar")
    hija = familia["t"]["hija.prueba"]
    r = client.post(f"/integrantes/{familia['abuela']}/medicamentos", json={**TRATAMIENTO, "confirmado": True}, headers=hija)
    assert r.status_code == 201, r.text
    return f"/integrantes/{familia['abuela']}/medicamentos/{r.json()['id']}", hija


def toma_de(client, url, hija, n=0):
    return client.get(f"{url}/tomas", headers=hija).json()[n]["id"]


def test_se_guarda_solo_despues_de_confirmar_el_resumen(client, reloj, familia):
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    hija, url = familia["t"]["hija.prueba"], f"/integrantes/{familia['abuela']}/medicamentos"
    resumen = client.post(f"{url}/resumen", json=TRATAMIENTO, headers=hija).json()["resumen"]
    assert "Losartán: 1 comprimido, a las 08:00 y 20:00, todos los días." in resumen
    assert "sin fecha de término" in resumen and "Revisa que coincida con la receta" in resumen
    sin_confirmar = client.post(url, json=TRATAMIENTO, headers=hija)
    assert sin_confirmar.status_code == 400 and "Revisa el resumen" in sin_confirmar.json()["detail"]
    assert client.get(url, headers=hija).json() == []


def test_stock_tras_retiro_toma_ajuste_y_perdida(client, med):
    url, hija = med
    assert client.post(f"{url}/stock", json={"tipo": "retiro", "cantidad": 30}, headers=hija).json()["stock"] == "30.00"
    client.put(f"{url}/tomas/{toma_de(client, url, hija)}", json={"estado": "tomada"}, headers=hija)
    assert client.get(f"{url}/stock", headers=hija).json()["stock"] == "29.00"
    assert client.post(f"{url}/stock", json={"tipo": "ajuste", "contada": 25}, headers=hija).json()["stock"] == "25.00"
    final = client.post(f"{url}/stock", json={"tipo": "perdida", "cantidad": 2, "nota": "se cayeron"}, headers=hija).json()
    assert final == {"stock": "23.00", "dias_restantes": 11}
    assert client.post(f"{url}/stock", json={"tipo": "ajuste"}, headers=hija).status_code == 400


def test_cambio_de_dosis_conserva_la_version_anterior(client, med):
    url, hija = med
    cambio = {**TRATAMIENTO, "dosis": "2 comprimidos", "unidades_por_toma": 2, "confirmado": True, "version": 1}
    r = client.put(url, json=cambio, headers=hija)
    assert r.status_code == 200 and r.json()["version"] == 2 and r.json()["dosis"] == "2 comprimidos"
    versiones = client.get(f"{url}/versiones", headers=hija).json()
    assert versiones[0]["version"] == 1 and versiones[0]["datos"]["dose_text"] == "1 comprimido"
    conflicto = client.put(url, json={**cambio, "dosis": "3 comprimidos"}, headers=hija)
    assert conflicto.status_code == 409 and conflicto.json()["actual"]["dosis"] == "2 comprimidos"


def test_suspension_queda_con_motivo_y_sin_tomas(client, med):
    url, hija = med
    tid = toma_de(client, url, hija)
    r = client.post(f"{url}/estado", json={"estado": "suspendido", "motivo": "indicación del médico tratante"}, headers=hija)
    assert r.json()["estado"] == "suspendido" and r.json()["motivo_estado"] == "indicación del médico tratante"
    assert client.put(f"{url}/tomas/{tid}", json={"estado": "tomada"}, headers=hija).status_code == 409
    assert client.get(url.rsplit("/", 1)[0], headers=hija).json() == []


def test_segunda_confirmacion_muestra_quien_y_no_descuenta(client, db, med):
    url, hija = med
    tid = toma_de(client, url, hija)
    assert client.put(f"{url}/tomas/{tid}", json={"estado": "tomada"}, headers=hija).status_code == 200
    assert client.put(f"{url}/tomas/{tid}", json={"estado": "tomada"}, headers=hija).status_code == 200
    otra = client.put(f"{url}/tomas/{tid}", json={"estado": "tomada"}, headers=token(client, "primo.prueba"))
    assert otra.status_code == 409 and "ya la confirmó Integrante ficticio hija.prueba a las 09:00" in otra.json()["detail"]
    assert client.get(f"{url}/stock", headers=hija).json()["stock"] == "-1.00"


def test_dos_confirmaciones_simultaneas(db, med, familia):
    url, hija = med
    med_id = url.rsplit("/", 1)[1]
    with Session(get_engine()) as s:
        tid = servicio.previstas(s.get(Medication, med_id), *_hoy())[0].id
    resultados, barrera = [], threading.Barrier(2)

    def confirmar(usuario):
        with Session(get_engine()) as s:
            cuenta = s.get(Account, familia["cuentas"][usuario].id)
            barrera.wait()
            try:
                servicio.registrar_toma(s, cuenta, s.get(Medication, med_id), tid, "tomada")
                resultados.append("ok")
            except servicio.TomaYaConfirmada:
                resultados.append("ya confirmada")

    hilos = [threading.Thread(target=confirmar, args=(u,)) for u in ("hija.prueba", "primo.prueba")]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert sorted(resultados) == ["ok", "ya confirmada"]
    assert db.scalar(select(func.count()).select_from(StockMovement).where(StockMovement.kind == "toma")) == 1


def _hoy():
    from app import clock
    t = clock.now()
    return t.replace(hour=0, minute=0), t.replace(hour=23, minute=59)


def test_posponer_y_luego_confirmar(client, med):
    url, hija = med
    tid = toma_de(client, url, hija)
    r = client.put(f"{url}/tomas/{tid}", json={"estado": "pospuesta", "hasta": "2026-03-01T12:30:00-03:00"}, headers=hija)
    assert r.json()["toma"]["estado"] == "pospuesta"
    assert client.put(f"{url}/tomas/{tid}", json={"estado": "tomada"}, headers=hija).json()["toma"]["estado"] == "tomada"


def test_omision_muestra_indicaciones_y_sugiere_consultar_sin_proponer_dosis(client, med):
    url, hija = med
    r = client.put(f"{url}/tomas/{toma_de(client, url, hija)}", json={"estado": "omitida"}, headers=hija).json()
    assert r["indicaciones"] == "tomar con agua"
    assert "consulta al profesional tratante o al químico farmacéutico" in r["mensaje"]
    for prohibido in ("dosis doble", "duplica", "toma ahora", "salta", "siguiente dosis"):
        assert prohibido not in r["mensaje"].lower()


def test_toma_fuera_del_horario_y_uso_segun_necesidad(client, med, familia):
    url, hija = med
    assert client.put(f"{url}/tomas/{url.rsplit('/', 1)[1]}:2026-03-01T09:00", json={"estado": "tomada"},
                      headers=hija).status_code == 404
    base = f"/integrantes/{familia['abuela']}/medicamentos"
    sos = client.post(base, json={**TRATAMIENTO, "nombre": "Paracetamol", "horario": {"tipo": "segun_necesidad"},
                                  "confirmado": True}, headers=hija).json()
    assert client.get(f"{base}/{sos['id']}/tomas", headers=hija).json() == []
    uso = client.post(f"{base}/{sos['id']}/usos", json={"hora": "2026-03-01T08:40:00-03:00"}, headers=hija)
    assert uso.status_code == 201 and uso.json()["toma"]["estado"] == "tomada"
    assert Decimal(client.get(f"{base}/{sos['id']}/stock", headers=hija).json()["stock"]) == -1
    assert client.get(f"{base}/{sos['id']}", headers=hija).json()["dias_restantes"] is None
