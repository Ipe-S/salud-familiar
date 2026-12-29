"""Validación por contenido real, no por la extensión (spec medical-documents)."""

MAXIMO = 25 * 1024 * 1024
MAXIMO_PAGINAS = 30


class FormatoInvalido(ValueError):
    pass


def tipo(contenido: bytes) -> str:
    if not contenido:
        raise FormatoInvalido("El archivo está vacío.")
    if contenido.startswith(b"%PDF-") and b"%%EOF" in contenido[-2048:]:
        return "application/pdf"
    if contenido.startswith(b"\xff\xd8\xff") and contenido.rstrip(b"\x00").endswith(b"\xff\xd9"):
        return "image/jpeg"
    if contenido.startswith(b"\x89PNG\r\n\x1a\n") and b"IEND" in contenido[-12:]:
        return "image/png"
    raise FormatoInvalido("Solo se aceptan PDF, JPEG o PNG.")


def validar(paginas: list[bytes]) -> list[str]:
    if not paginas:
        raise FormatoInvalido("Adjunta al menos un archivo.")
    if sum(len(p) for p in paginas) > MAXIMO:
        raise FormatoInvalido("El documento supera los 25 MB.")
    tipos = [tipo(p) for p in paginas]
    if "application/pdf" in tipos and len(tipos) > 1:
        raise FormatoInvalido("Un PDF se sube solo; las fotos de varias páginas van juntas.")
    return tipos
