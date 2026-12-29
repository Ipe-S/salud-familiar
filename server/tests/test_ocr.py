from sqlalchemy import select

from app.documentos import ocr
from app.models import Document
from tests.conftest import dar_permiso, token
from tests.test_documentos import JPEG, PDF, subir


def test_el_texto_extraido_permite_buscar_y_respeta_permisos(client, db, reloj, familia, tmp_path, monkeypatch):
    monkeypatch.setenv("OCR_DIR", str(tmp_path / "ocr"))
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    hija = familia["t"]["hija.prueba"]
    url = f"/integrantes/{familia['abuela']}/documentos"
    d = subir(client, url, hija, [("1.jpg", JPEG), ("2.pdf", PDF)][:1], titulo="Foto de receta").json()
    assert ocr.encolar(db) == 1
    assert db.get(Document, d["id"]).ocr_status == "en_proceso"
    vistos = []

    def extractor_falso(ruta, mime):
        vistos.append((ruta.read_bytes(), mime))
        return "Hemograma completo y perfil lipídico"

    assert ocr.atender_uno(extractor_falso) is True
    assert vistos == [(JPEG, "image/jpeg")]
    assert ocr.recoger(db) == 1
    db.expire_all()
    assert db.get(Document, d["id"]).ocr_status == "listo"
    encontrados = client.get("/documentos", params={"texto": "lipídico"}, headers=hija).json()
    assert [x["id"] for x in encontrados] == [d["id"]]
    assert client.get("/documentos", params={"texto": "lipídico"}, headers=token(client, "primo.prueba")).json() == []
    assert not list((tmp_path / "ocr").rglob("*.json"))


def test_un_fallo_de_ocr_no_bloquea_el_documento(client, db, reloj, familia, tmp_path, monkeypatch):
    monkeypatch.setenv("OCR_DIR", str(tmp_path / "ocr"))
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    url = f"/integrantes/{familia['abuela']}/documentos"
    d = subir(client, url, familia["t"]["hija.prueba"], [("o.pdf", PDF)]).json()
    ocr.encolar(db)

    def falla(ruta, mime):
        raise RuntimeError("tesseract no pudo")

    ocr.atender_uno(falla)
    ocr.recoger(db)
    db.expire_all()
    doc = db.scalars(select(Document)).one()
    assert (str(doc.id), doc.ocr_status, doc.extracted_text) == (d["id"], "fallido", None)
