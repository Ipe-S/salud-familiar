import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app import cli
from app.ges import avisos, catalogo
from app.models import ContactChannel, GesProblem, Notice
from tests.conftest import dar_permiso, token

SCL = ZoneInfo("America/Santiago")
ARCHIVO = Path(__file__).resolve().parents[1] / "app" / "ges" / "catalogos" / "ges-2025.json"
# Tomados de https://auge.minsal.cl/ (verificado el 29-12-2026) y de la Circular IF N°517 de la Superintendencia.
OFICIALES = {
    1: "Enfermedad renal crónica etapa 4 y 5",
    21: "Hipertensión arterial primaria o esencial en personas de 15 años y más",
    88: "Tratamiento farmacológico tras alta hospitalaria por cirrosis hepática",
    89: "Tratamiento hospitalario para personas menores de 15 años con depresión grave refractaria o psicótica con riesgo suicida",
    90: "Cesación del consumo de tabaco en personas de 25 años y más",
}


@pytest.fixture
def con_catalogo(db):
    catalogo.cargar_archivo(db, ARCHIVO)


@pytest.fixture
def caso(client, reloj, familia, con_catalogo):
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    hija = familia["t"]["hija.prueba"]
    base = f"/integrantes/{familia['abuela']}/ges"
    r = client.post(base, json={"problema": 21, "notificado": "2026-03-01", "aseguradora": "Fonasa",
                                "prestador": "CESFAM Ficticio", "inicio": "2026-03-01"}, headers=hija)
    assert r.status_code == 201, r.text
    return base, hija, r.json()


def test_catalogo_con_90_problemas_del_decreto_vigente(client, db, familia, con_catalogo):
    datos = client.get("/ges/catalogo", headers=familia["t"]["hija.prueba"]).json()
    assert len(datos["problemas"]) == 90 and [p["numero"] for p in datos["problemas"]] == list(range(1, 91))
    assert datos["decreto"].startswith("Decreto Supremo N°29, de 2025")
    nombres = {p["numero"]: p["nombre"] for p in datos["problemas"]}
    assert {n: nombres[n] for n in OFICIALES} == OFICIALES
    assert all(p["enlace"] == f"https://auge.minsal.cl/problemasdesalud/lep/{p['numero']}" for p in datos["problemas"])


def test_ningun_plazo_se_calcula(client, caso):
    base, hija, c = caso
    assert c["etapas"] == []
    sin_origen = client.post(f"{base}/{c['id']}/etapas", json={"tipo": "tratamiento", "fecha_limite": "2026-04-30"}, headers=hija)
    assert sin_origen.status_code == 400 and "de dónde sale la fecha" in sin_origen.json()["detail"]
    sin_fecha = client.post(f"{base}/{c['id']}/etapas", json={"tipo": "diagnostico"}, headers=hija).json()
    assert sin_fecha["etapas"][0]["fecha_limite"] is None
    con = client.post(f"{base}/{c['id']}/etapas", headers=hija, json={
        "tipo": "tratamiento", "fecha_limite": "2026-04-30", "origen_fecha": "constancia GES del 01-03-2026"}).json()
    etapa = next(e for e in con["etapas"] if e["tipo"] == "tratamiento")
    assert (etapa["fecha_limite"], etapa["origen_fecha"]) == ("2026-04-30", "constancia GES del 01-03-2026")
    with pytest.raises(catalogo.CatalogoInvalido, match="los plazos no se cargan"):
        datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        datos["version"] = "con-plazos"
        datos["problemas"][0]["plazo_dias"] = 30
        catalogo.validar(datos)


def test_avisos_de_plazo_y_vencimiento_con_canal_de_reclamo(client, db, reloj, familia, caso):
    base, hija, c = caso
    db.add(ContactChannel(name="Superintendencia de Salud", kind="reclamo", phone="600 836 9000",
                          source_url="https://www.supersalud.gob.cl/", reviewed_on=datetime(2026, 1, 1).date(), updated_at=reloj()))
    db.add(ContactChannel(name="Fonasa", kind="orientacion", phone="600 360 3000", source_url="https://www.fonasa.cl/",
                          reviewed_on=datetime(2026, 1, 1).date(), updated_at=reloj()))
    db.commit()
    client.post(f"{base}/{c['id']}/etapas", headers=hija, json={
        "tipo": "tratamiento", "fecha_limite": "2026-03-20", "origen_fecha": "constancia GES"})
    vistos = []
    for dia in (9, 10, 15, 19, 20, 21, 22):
        reloj.actual = datetime(2026, 3, dia, 10, tzinfo=SCL)
        avisos.revisar(db)
        vistos.append(sorted(n.kind for n in db.scalars(select(Notice))))
    assert vistos == [[], ["ges_plazo"], ["ges_plazo"], ["ges_plazo"] * 2, ["ges_plazo"] * 2,
                      ["ges_plazo", "ges_plazo", "ges_vencido"], ["ges_plazo", "ges_plazo", "ges_vencido"]]
    mensajes = [a["mensaje"] for a in client.get("/avisos", headers=token(client, "hija.prueba")).json()]
    assert any("es el 20-03-2026, según constancia GES" in m for m in mensajes)
    assert any("no está registrada como cumplida" in m and "Fonasa (600 360 3000)" in m and "600 836 9000" in m
               for m in mensajes)


def test_etapa_cumplida_no_avisa(client, db, reloj, caso):
    base, hija, c = caso
    r = client.post(f"{base}/{c['id']}/etapas", headers=hija, json={
        "tipo": "tratamiento", "fecha_limite": "2026-03-20", "origen_fecha": "constancia GES"}).json()
    client.patch(f"{base}/{c['id']}/etapas/{r['etapas'][0]['id']}", json={"cumplida": "2026-03-10"}, headers=hija)
    reloj.actual = datetime(2026, 3, 25, 10, tzinfo=SCL)
    avisos.revisar(db)
    assert db.scalars(select(Notice)).all() == []


def test_cargar_una_version_de_prueba_desde_la_linea_de_comandos(client, db, caso, tmp_path, capsys):
    base, hija, c = caso
    prueba = {"version": "2028-prueba", "decreto": "Decreto de prueba", "vigente_desde": "2028-01-01",
              "fuente": "https://auge.minsal.cl/", "verificado": "2027-12-15",
              "problemas": [{"numero": 1, "nombre": "Problema ficticio uno", "enlace": "https://auge.minsal.cl/x/1"},
                            {"numero": 2, "nombre": "Problema ficticio dos", "enlace": "https://auge.minsal.cl/x/2"}]}
    archivo = tmp_path / "ges-prueba.json"
    archivo.write_text(json.dumps(prueba), encoding="utf-8")
    assert cli.main(["cargar-catalogo-ges", str(archivo)]) == 0
    assert "2 problemas, ahora vigente" in capsys.readouterr().out
    assert [p["nombre"] for p in client.get("/ges/catalogo", headers=hija).json()["problemas"]] == [
        "Problema ficticio uno", "Problema ficticio dos"]
    antiguo = client.get(base, headers=hija).json()[0]
    assert antiguo["version_catalogo"] == "2025-12" and antiguo["problema"]["numero"] == 21
    assert cli.main(["cargar-catalogo-ges", str(archivo)]) == 1
    prueba["problemas"][1]["numero"] = 5
    archivo.write_text(json.dumps({**prueba, "version": "mala"}), encoding="utf-8")
    assert cli.main(["cargar-catalogo-ges", str(archivo)]) == 1
    assert db.get(GesProblem, ("mala", 1)) is None


def test_caso_sin_constancia_queda_pendiente_y_con_advertencia(client, caso):
    from tests.test_documentos import PDF, subir

    base, hija, c = caso
    assert c["sin_constancia"] is True and c["aseguradora"] == "Fonasa" and c["prestador"] == "CESFAM Ficticio"
    assert "orientativa" in c["advertencia"] and "Superintendencia de Salud" in c["advertencia"]
    assert c["problema"]["enlace"].startswith("https://auge.minsal.cl/")
    docs = base.replace("/ges", "/documentos")
    d = subir(client, docs, hija, [("c.pdf", PDF)], tipo="constancia_ges", titulo="Constancia GES").json()
    client.post(f"{docs}/{d['id']}/vinculos", json={"tipo": "caso_ges", "id": c["id"]}, headers=hija)
    assert client.get(base, headers=hija).json()[0]["sin_constancia"] is False
    sospecha = client.post(f"{base}/{c['id']}/etapas", json={"tipo": "sospecha"}, headers=hija)
    assert sospecha.status_code == 201
