"""Carga de versiones del catálogo GES desde un archivo (design D3, docs/ges.md)."""

import json
from datetime import date
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import GesCatalogVersion, GesProblem


class CatalogoInvalido(ValueError):
    pass


def validar(datos: dict) -> None:
    for campo in ("version", "decreto", "vigente_desde", "fuente", "verificado", "problemas"):
        if not datos.get(campo):
            raise CatalogoInvalido(f"Falta el campo «{campo}».")
    if not str(datos["fuente"]).startswith("https://"):
        raise CatalogoInvalido("La fuente debe ser una dirección https oficial.")
    try:
        date.fromisoformat(datos["vigente_desde"])
        date.fromisoformat(datos["verificado"])
    except ValueError:
        raise CatalogoInvalido("Las fechas van como AAAA-MM-DD.") from None
    numeros = [p.get("numero") for p in datos["problemas"]]
    if numeros != list(range(1, len(numeros) + 1)):
        raise CatalogoInvalido("Los problemas deben ir numerados desde 1, sin saltos ni repetidos.")
    for p in datos["problemas"]:
        if not str(p.get("nombre", "")).strip() or not str(p.get("enlace", "")).startswith("https://"):
            raise CatalogoInvalido(f"El problema {p.get('numero')} necesita nombre y enlace oficial.")
        if set(p) - {"numero", "nombre", "enlace"}:
            raise CatalogoInvalido("El catálogo solo lleva número, nombre y enlace: los plazos no se cargan.")


def cargar(db: Session, datos: dict, activar: bool = True) -> GesCatalogVersion:
    validar(datos)
    if db.get(GesCatalogVersion, datos["version"]) is not None:
        raise CatalogoInvalido(f"La versión {datos['version']} ya está cargada.")
    if activar:
        db.execute(update(GesCatalogVersion).values(active=False))
    version = GesCatalogVersion(version=datos["version"], decree=datos["decreto"],
                                valid_from=date.fromisoformat(datos["vigente_desde"]), source=datos["fuente"],
                                verified_on=date.fromisoformat(datos["verificado"]), active=activar)
    db.add(version)
    db.flush()
    db.add_all(GesProblem(version=datos["version"], number=p["numero"], name=p["nombre"].strip(), link=p["enlace"])
               for p in datos["problemas"])
    db.commit()
    return version


def cargar_archivo(db: Session, ruta: Path, activar: bool = True) -> GesCatalogVersion:
    return cargar(db, json.loads(ruta.read_text(encoding="utf-8")), activar)


def activa(db: Session) -> GesCatalogVersion | None:
    return db.scalar(select(GesCatalogVersion).where(GesCatalogVersion.active.is_(True)))
