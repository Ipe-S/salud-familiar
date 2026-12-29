
import pytest
from sqlalchemy import select

from app.documentos import servicio
from app.models import CareEvent, DocumentPage, Notice
from tests.conftest import dar_permiso, nueva_atencion, token

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
JPEG = b"\xff\xd8\xff\xe0" + b"pagina-uno" * 20 + b"\xff\xd9"
JPEG2 = b"\xff\xd8\xff\xe0" + b"pagina-dos" * 20 + b"\xff\xd9"
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 50 + b"IEND\xaeB`\x82"


@pytest.fixture
def docs(client, reloj, familia):
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    return f"/integrantes/{familia['abuela']}/documentos", familia["t"]["hija.prueba"]


def subir(client, url, headers, archivos, tipo="orden", titulo="Orden de examen", **extra):
    return client.post(url, headers=headers, data={"tipo": tipo, "titulo": titulo, **extra},
                       files=[("archivos", (nombre, contenido, "application/octet-stream")) for nombre, contenido in archivos])


def test_dos_paginas_quedan_en_el_orden_elegido_y_cifradas_en_disco(client, docs, almacen_de_documentos):
    url, hija = docs
    r = subir(client, url, hija, [("2.jpg", JPEG2), ("1.jpg", JPEG)])
    assert r.status_code == 201, r.text
    d = r.json()
    assert [p["numero"] for p in d["paginas"]] == [1, 2] and d["tamano"] == len(JPEG) + len(JPEG2)
    assert client.get(f"{url}/{d['id']}/paginas/1", headers=hija).content == JPEG2
    assert client.get(f"{url}/{d['id']}/paginas/2", headers=hija).content == JPEG
    en_disco = [p.read_bytes() for p in almacen_de_documentos.rglob("*") if p.is_file()]
    assert len(en_disco) == 2 and all(b"pagina" not in contenido for contenido in en_disco)


def test_archivo_alterado_se_detecta_y_avisa(client, db, docs, familia, almacen_de_documentos):
    url, hija = docs
    d = subir(client, url, hija, [("orden.pdf", PDF)]).json()
    archivo = next(p for p in almacen_de_documentos.rglob("*") if p.is_file())
    datos = bytearray(archivo.read_bytes())
    datos[-5] ^= 0x01
    archivo.write_bytes(bytes(datos))
    r = client.get(f"{url}/{d['id']}/paginas/1", headers=hija)
    assert r.status_code == 409 and "verificación de integridad" in r.json()["detail"]
    avisos = db.scalars(select(Notice).where(Notice.kind == servicio.DANADO)).all()
    assert [a.account_id for a in avisos] == [familia["cuentas"]["admin.prueba"].id]


def test_archivo_de_otro_documento_no_se_puede_usar(client, db, docs, almacen_de_documentos):
    url, hija = docs
    a = subir(client, url, hija, [("a.pdf", PDF)]).json()
    b = subir(client, url, hija, [("b.png", PNG)], titulo="Otra").json()
    pa = db.get(DocumentPage, (a["id"], 1))
    pb = db.get(DocumentPage, (b["id"], 1))
    pb.storage_name, pb.sha256 = pa.storage_name + "x", pa.sha256
    db.commit()
    (almacen_de_documentos / pb.storage_name[:2]).mkdir(parents=True, exist_ok=True)
    (almacen_de_documentos / pb.storage_name[:2] / pb.storage_name).write_bytes(
        (almacen_de_documentos / pa.storage_name[:2] / pa.storage_name).read_bytes())
    assert client.get(f"{url}/{b['id']}/paginas/1", headers=hija).status_code == 409


@pytest.mark.parametrize("nombre, contenido, mensaje", [
    ("receta.pdf", b"MZ\x90\x00\x03" + b"\x00" * 200, "Solo se aceptan PDF, JPEG o PNG"),
    ("vacio.pdf", b"", "vacío"),
    ("foto.jpg", b"\xff\xd8\xff\xe0 sin final", "Solo se aceptan"),
    ("orden.pdf", b"%PDF-1.4 sin cierre", "Solo se aceptan"),
])
def test_archivos_falsos_o_vacios_se_rechazan_sin_guardar(client, db, docs, nombre, contenido, mensaje, almacen_de_documentos):
    url, hija = docs
    r = subir(client, url, hija, [(nombre, contenido)])
    assert r.status_code == 400 and mensaje in r.json()["detail"]
    assert client.get("/documentos", headers=hija).json() == []
    assert not almacen_de_documentos.exists() or not any(p.is_file() for p in almacen_de_documentos.rglob("*"))


def test_mas_de_25_mb_se_rechaza(client, docs):
    url, hija = docs
    grande = b"%PDF-1.4\n" + b"0" * (25 * 1024 * 1024) + b"\n%%EOF\n"
    r = subir(client, url, hija, [("grande.pdf", grande)])
    assert r.status_code == 400 and "25 MB" in r.json()["detail"]


def test_busqueda_solo_entre_integrantes_accesibles(client, docs, familia):
    url, hija = docs
    subir(client, url, hija, [("o.pdf", PDF)], titulo="Orden de ecografía abdominal")
    yo = familia["cuentas"]["hija.prueba"].member_id
    subir(client, f"/integrantes/{yo}/documentos", hija, [("p.pdf", PDF)], tipo="informe", titulo="Informe ecografía propia")
    primo = token(client, "primo.prueba")
    assert client.get("/documentos", params={"texto": "ecografía"}, headers=primo).json() == []
    assert len(client.get("/documentos", params={"texto": "ecografía"}, headers=hija).json()) == 2
    solo = client.get("/documentos", params={"texto": "ecografía", "tipo": "orden"}, headers=hija).json()
    assert [d["titulo"] for d in solo] == ["Orden de ecografía abdominal"]


def test_resultado_vinculado_cierra_el_pendiente(client, db, docs, familia):
    url, hija = docs
    examen = nueva_atencion(client, hija, familia["abuela"], tipo="examen", fecha="2026-03-01T08:00:00-03:00").json()
    client.post(f"/integrantes/{familia['abuela']}/atenciones/{examen['id']}/cerrar",
                json={"resultado_esperado": "2026-03-08"}, headers=hija)
    d = subir(client, url, hija, [("r.pdf", PDF)], tipo="resultado", titulo="Resultado de laboratorio").json()
    r = client.post(f"{url}/{d['id']}/vinculos", json={"tipo": "atencion", "id": examen["id"]}, headers=hija)
    assert r.json()["vinculos"] == [{"tipo": "atencion", "id": examen["id"]}]
    db.expire_all()
    assert db.get(CareEvent, examen["id"]).result_received_at is not None


def test_papelera_recupera_con_vinculos_y_borra_al_vencer(client, db, reloj, docs, familia, almacen_de_documentos):
    url, hija = docs
    examen = nueva_atencion(client, hija, familia["abuela"], fecha="2026-03-10T08:00:00-03:00").json()
    d = subir(client, url, hija, [("o.pdf", PDF)]).json()
    client.post(f"{url}/{d['id']}/vinculos", json={"tipo": "atencion", "id": examen["id"]}, headers=hija)
    assert client.delete(f"{url}/{d['id']}", headers=hija).status_code == 204
    assert client.get("/documentos", headers=hija).json() == []
    assert len(client.get("/documentos", params={"papelera": True}, headers=hija).json()) == 1
    reloj.avanzar(days=5)
    hija = token(client, "hija.prueba")
    r = client.post(f"{url}/{d['id']}/restaurar", headers=hija)
    assert r.status_code == 200 and r.json()["vinculos"] == [{"tipo": "atencion", "id": examen["id"]}]

    client.delete(f"{url}/{d['id']}", headers=hija)
    reloj.avanzar(days=29)
    assert servicio.purgar(db) == 0
    reloj.avanzar(days=2)
    assert servicio.purgar(db) == 1
    assert not any(p.is_file() for p in almacen_de_documentos.rglob("*"))
    assert client.post(f"{url}/{d['id']}/restaurar", headers=token(client, "hija.prueba")).status_code == 404


def test_comando_que_verifica_todos_los_documentos(client, db, docs, almacen_de_documentos, capsys):
    from app import cli

    url, hija = docs
    subir(client, url, hija, [("a.jpg", JPEG), ("b.jpg", JPEG2)])
    assert cli.main(["verificar-documentos"]) == 0
    assert "2 correctas, 0 dañadas" in capsys.readouterr().out
    next(p for p in almacen_de_documentos.rglob("*") if p.is_file()).write_bytes(b"alterado")
    assert cli.main(["verificar-documentos"]) == 1
    assert "1 correctas, 1 dañadas" in capsys.readouterr().out


def test_eliminacion_definitiva_borra_los_archivos_del_integrante(client, db, docs, familia, almacen_de_documentos):
    url, hija = docs
    subir(client, url, hija, [("a.jpg", JPEG), ("b.jpg", JPEG2)])
    yo = familia["cuentas"]["hija.prueba"].member_id
    subir(client, f"/integrantes/{yo}/documentos", hija, [("c.pdf", PDF)], titulo="Mío")
    admin = familia["t"]["admin.prueba"]
    codigo = client.post(f"/integrantes/{familia['abuela']}/eliminacion", headers=admin).json()["codigo"]
    assert client.post(f"/integrantes/{familia['abuela']}/eliminacion/confirmar", json={"codigo": codigo}, headers=admin).status_code == 200
    quedan = [p for p in almacen_de_documentos.rglob("*") if p.is_file()]
    assert len(quedan) == 1


def test_muchas_paginas_o_varias_que_suman_mas_de_25_mb_se_rechazan(client, docs):
    url, hija = docs
    r = subir(client, url, hija, [(f"{i}.jpg", JPEG) for i in range(31)])
    assert r.status_code == 400 and "hasta 30 páginas" in r.json()["detail"]
    grande = b"\xff\xd8\xff\xe0" + b"0" * (13 * 1024 * 1024) + b"\xff\xd9"
    r = subir(client, url, hija, [("1.jpg", grande), ("2.jpg", grande)])
    assert r.status_code == 400 and "25 MB" in r.json()["detail"]
