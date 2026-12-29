import uuid
from datetime import date, timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.documentos import almacen, formatos
from app.familia import servicio as familia
from app.familia.autorizacion import authorize
from app.familia.servicio import Conflicto, NoEncontrado
from app.models import (
    Account, CareEvent, Document, DocumentLink, DocumentPage, HealthCenter, Member, Notice, Prescription,
)

PAPELERA = timedelta(days=30)
DANADO = "documento_danado"


def crear(db: Session, cuenta: Account, member: Member, datos: dict, paginas: list[bytes]) -> Document:
    tipos = formatos.validar(paginas)
    if datos.get("center_id") and db.get(HealthCenter, datos["center_id"]) is None:
        raise NoEncontrado
    doc = Document(id=uuid.uuid4(), member_id=member.id, uploaded_by=cuenta.id, size_bytes=sum(map(len, paginas)),
                   page_count=len(paginas), version=1, updated_at=clock.now(), **datos)
    guardados = []
    try:
        db.add(doc)
        db.flush()
        for n, (contenido, mime) in enumerate(zip(paginas, tipos), start=1):
            nombre, sha = almacen.guardar(doc.id, n, contenido)
            guardados.append(nombre)
            db.add(DocumentPage(document_id=doc.id, number=n, mime=mime, size_bytes=len(contenido), sha256=sha,
                                storage_name=nombre))
        db.commit()
    except Exception:
        db.rollback()
        for nombre in guardados:
            almacen.borrar(nombre)
        raise
    return doc


def obtener(db: Session, member: Member, documento_id: uuid.UUID, en_papelera: bool = False) -> Document:
    doc = db.get(Document, documento_id)
    if doc is None or doc.member_id != member.id or (doc.deleted_at is not None) != en_papelera:
        raise NoEncontrado
    return doc


def paginas(db: Session, doc: Document) -> list[DocumentPage]:
    return list(db.scalars(select(DocumentPage).where(DocumentPage.document_id == doc.id).order_by(DocumentPage.number)))


def leer_pagina(db: Session, doc: Document, numero: int) -> tuple[bytes, str]:
    pagina = db.get(DocumentPage, (doc.id, numero))
    if pagina is None:
        raise NoEncontrado
    try:
        return almacen.leer(doc.id, numero, pagina.storage_name, pagina.sha256), pagina.mime
    except almacen.ArchivoDanado:
        avisar_danado(db, doc)
        raise


def avisar_danado(db: Session, doc: Document) -> None:
    """Avisa a los administradores sin incluir datos del documento."""
    for admin in db.scalars(select(Account.id).where(Account.is_admin.is_(True), Account.status == "activa")):
        db.execute(insert(Notice).values(id=uuid.uuid4(), account_id=admin, member_id=None, kind=DANADO,
                                         resource_id=f"{doc.id}:{DANADO}:{clock.now().date()}").on_conflict_do_nothing())
    db.commit()


def vincular(db: Session, doc: Document, tipo: str, destino_id: uuid.UUID) -> None:
    modelo = {"atencion": CareEvent, "receta": Prescription}.get(tipo)
    if modelo is not None:
        destino = db.get(modelo, destino_id)
        if destino is None or destino.member_id != doc.member_id:
            raise NoEncontrado
        if tipo == "atencion" and doc.kind == "resultado" and destino.result_expected_on and destino.result_received_at is None:
            destino.result_received_at = clock.now()  # el resultado llegó: deja de figurar como pendiente
            destino.version += 1
            destino.updated_at = clock.now()
    db.execute(insert(DocumentLink).values(document_id=doc.id, target_kind=tipo, target_id=destino_id)
               .on_conflict_do_nothing())
    db.commit()


def vinculos(db: Session, doc: Document) -> list[DocumentLink]:
    return list(db.scalars(select(DocumentLink).where(DocumentLink.document_id == doc.id)))


def eliminar(db: Session, cuenta: Account, doc: Document) -> None:
    doc.deleted_at, doc.deleted_by, doc.updated_at = clock.now(), cuenta.id, clock.now()
    db.commit()


def restaurar(db: Session, doc: Document) -> Document:
    if doc.deleted_at < clock.now() - PAPELERA:
        raise Conflicto("Pasaron más de 30 días: el documento ya no se puede recuperar.")
    doc.deleted_at, doc.deleted_by, doc.updated_at = None, None, clock.now()
    db.commit()
    return doc


def purgar(db: Session) -> int:
    """Borra definitivamente lo que lleva más de 30 días en la papelera, con sus archivos."""
    vencidos = list(db.scalars(select(Document).where(Document.deleted_at < clock.now() - PAPELERA)))
    for doc in vencidos:
        for p in paginas(db, doc):
            almacen.borrar(p.storage_name)
        db.delete(doc)
    db.commit()
    return len(vencidos)


def buscar(db: Session, cuenta: Account, integrante_id=None, tipo=None, desde: date | None = None,
           hasta: date | None = None, centro_id=None, texto: str | None = None, en_papelera: bool = False) -> list[Document]:
    """Solo entre los integrantes accesibles: un texto de otro integrante no aparece ni se insinúa."""
    visibles = [m.id for m, ctx in familia.listar(db, cuenta) if authorize(ctx, "ver")
                and (integrante_id is None or m.id == integrante_id)]
    if not visibles:
        return []
    q = select(Document).where(Document.member_id.in_(visibles),
                               Document.deleted_at.is_not(None) if en_papelera else Document.deleted_at.is_(None))
    if tipo:
        q = q.where(Document.kind == tipo)
    if desde:
        q = q.where(Document.document_date >= desde)
    if hasta:
        q = q.where(Document.document_date <= hasta)
    if centro_id:
        q = q.where(Document.center_id == centro_id)
    if texto:
        patron = f"%{texto.strip()}%"
        q = q.where(or_(Document.title.ilike(patron), func.coalesce(Document.extracted_text, "").ilike(patron)))
    return list(db.scalars(q.order_by(Document.document_date.desc().nulls_last(), Document.created_at.desc()).limit(200)))


def quitar_vinculos_de(db: Session, tipo: str, destino_id: uuid.UUID) -> None:
    db.execute(delete(DocumentLink).where(DocumentLink.target_kind == tipo, DocumentLink.target_id == destino_id))
