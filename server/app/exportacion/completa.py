"""Exportación completa de un integrante en formato abierto (spec data-export): JSON, CSV y documentos
originales en un ZIP cifrado con AES-256, que se abre con 7-Zip u otro programa común."""

import csv
import io
import json
import re
import uuid
from datetime import date, datetime
from decimal import Decimal

import pyzipper
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.atenciones import servicio as atenciones
from app.documentos import servicio as documentos
from app.emergencia import servicio as emergencia
from app.familia.autorizacion import Contexto
from app.models import (
    CareEvent, Document, Dose, GesCase, GesStage, HealthCoverage, Medication, MedicationVersion, Member,
    Pickup, Prescription, StockMovement, SupplementaryInsurance,
)

MINIMO_CONTRASENA = 12
EXTENSIONES = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}


def _valor(v):
    if isinstance(v, datetime | date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, uuid.UUID):
        return str(v)
    return v


def _fila(obj, excluir=()) -> dict:
    return {c.key: _valor(getattr(obj, c.key)) for c in obj.__table__.columns if c.key not in excluir}


def _csv(filas: list[dict]) -> str:
    salida = io.StringIO()
    if filas:
        escritor = csv.DictWriter(salida, fieldnames=list(filas[0]))
        escritor.writeheader()
        escritor.writerows({k: json.dumps(v, ensure_ascii=False) if isinstance(v, dict | list) else v for k, v in f.items()}
                           for f in filas)
    return salida.getvalue()


def _nombre_archivo(texto: str) -> str:
    return re.sub(r"[^A-Za-z0-9áéíóúñÁÉÍÓÚÑ._-]+", "_", texto).strip("_")[:60] or "documento"


def datos(db: Session, member: Member, ctx: Contexto) -> dict:
    def todos(modelo, *filtro, excluir=()):
        return [_fila(o, excluir) for o in db.scalars(select(modelo).where(*filtro))]

    meds = list(db.scalars(select(Medication).where(Medication.member_id == member.id)))
    ids_meds = [m.id for m in meds]
    eventos = atenciones.visibles(db, member, ctx, [])
    card = emergencia.ficha(db, member)
    resultado = {
        "integrante": _fila(member),
        "previsiones": todos(HealthCoverage, HealthCoverage.member_id == member.id),
        "seguros": todos(SupplementaryInsurance, SupplementaryInsurance.member_id == member.id),
        "ficha_emergencia": {e: v for _, e, v in emergencia.campos(db, member, card)} | {"contactos": card.contacts},
        "atenciones": [_fila(e) for e in eventos],
        "medicamentos": [_fila(m) for m in meds],
        "versiones_de_medicamentos": todos(MedicationVersion, MedicationVersion.medication_id.in_(ids_meds)),
        "tomas": todos(Dose, Dose.member_id == member.id),
        "movimientos_de_stock": todos(StockMovement, StockMovement.medication_id.in_(ids_meds)),
        "recetas": todos(Prescription, Prescription.member_id == member.id),
        "retiros": todos(Pickup, Pickup.member_id == member.id),
        "casos_ges": todos(GesCase, GesCase.member_id == member.id),
        "etapas_ges": todos(GesStage, GesStage.member_id == member.id),
        "documentos": todos(Document, Document.member_id == member.id, Document.deleted_at.is_(None), excluir=("extracted_text",)),
    }
    resultado["cantidades"] = {k: len(v) for k, v in resultado.items() if isinstance(v, list)}
    return resultado


def generar(db: Session, member: Member, ctx: Contexto, contrasena: str) -> tuple[bytes, dict]:
    if len(contrasena) < MINIMO_CONTRASENA:
        raise ValueError(f"La contraseña de la exportación debe tener al menos {MINIMO_CONTRASENA} caracteres.")
    contenido = datos(db, member, ctx)
    salida = io.BytesIO()
    with pyzipper.AESZipFile(salida, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES) as z:
        z.setpassword(contrasena.encode())
        z.setencryption(pyzipper.WZ_AES, nbits=256)
        z.writestr("datos.json", json.dumps(contenido, ensure_ascii=False, indent=1))
        for nombre in ("atenciones", "medicamentos", "tomas", "recetas", "retiros", "casos_ges", "documentos"):
            z.writestr(f"csv/{nombre}.csv", _csv(contenido[nombre]))
        archivos = 0
        for doc in db.scalars(select(Document).where(Document.member_id == member.id, Document.deleted_at.is_(None))):
            for p in documentos.paginas(db, doc):
                original, mime = documentos.leer_pagina(db, doc, p.number)
                fecha = doc.document_date.isoformat() if doc.document_date else "sin-fecha"
                z.writestr(f"documentos/{fecha}_{_nombre_archivo(doc.title)}_{str(doc.id)[:8]}_p{p.number}.{EXTENSIONES[mime]}", original)
                archivos += 1
        z.writestr("LEEME.txt", (
            f"Exportación de {member.name} desde Salud Familiar, generada el {clock.now():%d-%m-%Y %H:%M} UTC.\n\n"
            "datos.json: todos los registros, en JSON.\ncsv/: las tablas principales, para abrir en una planilla.\n"
            "documentos/: los archivos originales.\n\nCantidades:\n"
            + "\n".join(f"  {k}: {v}" for k, v in contenido["cantidades"].items())
            + f"\n  archivos de documentos: {archivos}\n"))
    return salida.getvalue(), contenido["cantidades"]
