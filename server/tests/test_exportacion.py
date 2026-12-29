import io
import json

import pytest
import pyzipper

from tests.conftest import dar_permiso, nueva_atencion, token
from tests.test_documentos import JPEG, PDF, subir


def contiene(pdf: bytes, texto: str) -> bool:
    return texto.encode("latin-1") in pdf


@pytest.fixture
def hija(client, reloj, familia):
    """La hija es titular adulta; el primo puede ver su información."""
    yo = familia["cuentas"]["hija.prueba"].member_id
    dar_permiso(client, familia, yo, "primo.prueba", "ver", como="hija.prueba")
    h = familia["t"]["hija.prueba"]
    base = f"/integrantes/{yo}"
    client.post(f"{base}/medicamentos", headers=h, json={"nombre": "Losartán", "dosis": "1 comprimido", "inicio": "2026-02-01",
                                                          "horario": {"tipo": "horas", "horas": ["08:00"]}, "confirmado": True})
    nueva_atencion(client, h, yo, tipo="dental", fecha="2026-02-20T10:00:00-03:00", especialidad="odontología")
    privada = nueva_atencion(client, h, yo, tipo="consulta", fecha="2026-02-21T10:00:00-03:00", especialidad="salud mental").json()
    client.put(f"{base}/atenciones/{privada['id']}/privacidad", json={"privado": True}, headers=h)
    return base, h


def test_resumen_solo_con_las_secciones_elegidas(client, hija):
    base, h = hija
    r = client.post(f"{base}/resumen", json={"secciones": ["medicamentos", "preguntas"],
                                             "preguntas": "¿Puedo hacer ejercicio?\n¿Cada cuánto el control?"}, headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF")
    pdf = r.content
    for texto in ("Medicamentos vigentes", "Losartán: 1 comprimido", "Preguntas para el profesional", "¿Puedo hacer ejercicio?",
                  "Generado el", "Datos registrados por la familia"):
        assert contiene(pdf, texto), texto
    for texto in ("Antecedentes", "Atenciones recientes", "Registro de tomas", "odontología"):
        assert not contiene(pdf, texto), texto


def test_resumen_no_incluye_ni_menciona_registros_privados(client, hija):
    base, _ = hija
    for quien in ("primo.prueba", "hija.prueba"):
        pdf = client.post(f"{base}/resumen", json={"secciones": ["atenciones", "antecedentes", "adherencia"]},
                          headers=token(client, quien)).content
        assert contiene(pdf, "odontología") and not contiene(pdf, "salud mental") and not contiene(pdf, "privad")
        assert contiene(pdf, "sin confirmación")


def test_el_titular_ve_en_su_historial_lo_compartido(client, hija):
    base, h = hija
    client.post(f"{base}/resumen", json={"secciones": ["preguntas", "medicamentos"]}, headers=token(client, "primo.prueba"))
    eventos = client.get(f"{base}/historial", headers=h).json()
    compartido = next(e for e in eventos if e["accion"] == "compartir")
    assert compartido["recurso"] == "resumen_pdf" and compartido["usuario"] == "primo.prueba"
    assert json.loads(compartido["despues"]["secciones"]) == ["medicamentos", "preguntas"]


def test_exportacion_cifrada_con_cantidades_y_documentos(client, db, hija):
    base, h = hija
    subir(client, f"{base}/documentos", h, [("a.jpg", JPEG)], titulo="Receta de prueba")
    subir(client, f"{base}/documentos", h, [("b.pdf", PDF)], tipo="resultado", titulo="Resultado de prueba")
    r = client.post(f"{base}/exportacion", json={"contrasena": "una contraseña larga"}, headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    if salida := __import__("os").environ.get("EXPORTACION_SALIDA"):
        __import__("pathlib").Path(salida).write_bytes(r.content)
    with pyzipper.AESZipFile(io.BytesIO(r.content)) as z:
        with pytest.raises(RuntimeError):
            z.read("datos.json")
        z.setpassword("una contraseña larga".encode())
        datos = json.loads(z.read("datos.json"))
        nombres = z.namelist()
        assert datos["cantidades"]["atenciones"] == 2 and datos["cantidades"]["medicamentos"] == 1
        assert datos["cantidades"]["documentos"] == 2 and len(datos["atenciones"]) == 2
        documentos = sorted(n for n in nombres if n.startswith("documentos/"))
        assert len(documentos) == 2 and {z.read(n) for n in documentos} == {JPEG, PDF}
        assert "csv/atenciones.csv" in nombres and z.read("csv/atenciones.csv").decode().count("\n") == 3
        assert "archivos de documentos: 2" in z.read("LEEME.txt").decode()
    assert client.post(f"{base}/exportacion", json={"contrasena": "corta"}, headers=h).status_code == 422


def test_solo_el_titular_o_su_responsable_exporta(client, familia, hija):
    base, h = hija
    yo = familia["cuentas"]["hija.prueba"].member_id
    dar_permiso(client, familia, yo, "primo.prueba", "gestionar", como="hija.prueba")
    r = client.post(f"{base}/exportacion", json={"contrasena": "una contraseña larga"}, headers=token(client, "primo.prueba"))
    assert r.status_code == 403
