"""Texto de los documentos para buscar (design D2). El OCR corre en un contenedor sin red ni base de datos:
el worker deja un trabajo en una carpeta compartida y recoge el texto. El texto nunca rellena dosis ni horarios."""

import json
import logging
import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.documentos import almacen
from app.models import Document, DocumentPage

log = logging.getLogger("ocr")
MAXIMO_TEXTO = 200_000


def carpeta() -> Path:
    return Path(os.environ.get("OCR_DIR", "/srv/ocr"))


def _escribir(ruta: Path, datos: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos))
    temporal.replace(ruta)


# --- Lado del worker (con base de datos) ---

def encolar(db: Session) -> int:
    pendientes = list(db.scalars(select(Document).where(Document.ocr_status == "pendiente", Document.deleted_at.is_(None))
                                 .limit(20)))
    for doc in pendientes:
        paginas = db.scalars(select(DocumentPage).where(DocumentPage.document_id == doc.id).order_by(DocumentPage.number))
        _escribir(carpeta() / "entrada" / f"{doc.id}.json", {"id": str(doc.id), "paginas": [
            {"numero": p.number, "mime": p.mime, "archivo": p.storage_name, "sha256": p.sha256} for p in paginas]})
        doc.ocr_status = "en_proceso"
    db.commit()
    return len(pendientes)


def recoger(db: Session) -> int:
    listos = sorted((carpeta() / "salida").glob("*.json")) if (carpeta() / "salida").exists() else []
    for ruta in listos:
        resultado = json.loads(ruta.read_text())
        doc = db.get(Document, resultado["id"])
        if doc is not None:
            doc.extracted_text = (resultado.get("texto") or "")[:MAXIMO_TEXTO] or None
            doc.ocr_status = "listo" if "texto" in resultado else "fallido"
            doc.updated_at = clock.now()
        ruta.unlink()
    db.commit()
    return len(listos)


# --- Lado del contenedor de OCR (sin red ni base de datos) ---

def extraer_tesseract(ruta: Path, mime: str) -> str:
    if mime == "application/pdf":
        texto = ruta.with_suffix(".txt")
        subprocess.run(["ocrmypdf", "--quiet", "--skip-text", "-l", "spa", "--sidecar", str(texto), str(ruta),
                        str(ruta.with_suffix(".ocr.pdf"))], check=True, timeout=600)
        return texto.read_text(errors="replace")
    return subprocess.run(["tesseract", str(ruta), "-", "-l", "spa"], check=True, capture_output=True, text=True,
                          timeout=300).stdout


def procesar(trabajo: dict, extraer=extraer_tesseract) -> dict:
    textos = []
    with tempfile.TemporaryDirectory() as tmp:
        for p in trabajo["paginas"]:
            contenido = almacen.leer(trabajo["id"], p["numero"], p["archivo"], p["sha256"])
            ruta = Path(tmp) / f"p{p['numero']}{'.pdf' if p['mime'] == 'application/pdf' else '.img'}"
            ruta.write_bytes(contenido)
            textos.append(extraer(ruta, p["mime"]).strip())
    return {"id": trabajo["id"], "texto": "\n\n".join(t for t in textos if t)}


def atender_uno(extraer=extraer_tesseract) -> bool:
    entrada = carpeta() / "entrada"
    trabajos = sorted(entrada.glob("*.json")) if entrada.exists() else []
    if not trabajos:
        return False
    ruta = trabajos[0]
    trabajo = json.loads(ruta.read_text())
    try:
        resultado = procesar(trabajo, extraer)
    except Exception as e:
        log.error("no se pudo extraer el texto: %s", type(e).__name__)
        resultado = {"id": trabajo["id"], "error": type(e).__name__}
    _escribir(carpeta() / "salida" / ruta.name, resultado)
    ruta.unlink()
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    detener = False

    def parar(*_):
        nonlocal detener
        detener = True

    signal.signal(signal.SIGTERM, parar)
    while not detener:
        if not atender_uno():
            time.sleep(5)


if __name__ == "__main__":
    main()
