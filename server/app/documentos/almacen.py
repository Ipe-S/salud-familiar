"""Archivos cifrados con AES-256-GCM y verificación de integridad (design D1, spec medical-documents).

Formato en disco: nonce de 12 bytes + texto cifrado con su etiqueta. Los datos asociados son
`documento:página`: un archivo copiado sobre otro documento no se puede descifrar."""

import base64
import hashlib
import os
import secrets
from functools import lru_cache
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class ArchivoDanado(Exception):
    """El archivo no existe, fue alterado o no corresponde a su registro."""


@lru_cache
def clave() -> bytes:
    ruta = os.environ.get("DOCUMENTOS_CLAVE_FILE")
    valor = Path(ruta).read_text().strip() if ruta else os.environ.get("DOCUMENTOS_CLAVE", "")
    datos = base64.b64decode(valor) if valor else b""
    if len(datos) != 32:
        raise RuntimeError("Falta la clave de documentos (32 bytes en base64).")
    return datos


def directorio() -> Path:
    return Path(os.environ.get("DOCUMENTOS_DIR", "/srv/documentos"))


def _ruta(nombre: str) -> Path:
    return directorio() / nombre[:2] / nombre


def huella(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


def guardar(documento_id, pagina: int, contenido: bytes) -> tuple[str, str]:
    """Devuelve el nombre aleatorio del archivo y la huella SHA-256 del contenido original."""
    nombre = secrets.token_hex(16)
    nonce = secrets.token_bytes(12)
    cifrado = AESGCM(clave()).encrypt(nonce, contenido, f"{documento_id}:{pagina}".encode())
    ruta = _ruta(nombre)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_bytes(nonce + cifrado)
    temporal.replace(ruta)
    return nombre, huella(contenido)


def leer(documento_id, pagina: int, nombre: str, huella_esperada: str) -> bytes:
    try:
        datos = _ruta(nombre).read_bytes()
        contenido = AESGCM(clave()).decrypt(datos[:12], datos[12:], f"{documento_id}:{pagina}".encode())
    except (OSError, InvalidTag, ValueError):
        raise ArchivoDanado from None
    if huella(contenido) != huella_esperada:
        raise ArchivoDanado
    return contenido


def borrar(nombre: str) -> None:
    _ruta(nombre).unlink(missing_ok=True)
