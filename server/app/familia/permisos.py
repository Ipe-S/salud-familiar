import uuid
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.cuentas import seguridad
from app.familia import edad, servicio
from app.familia.autorizacion import Contexto, puede_administrar_permisos
from app.familia.servicio import Conflicto, NoEncontrado, Prohibido
from app.models import AccessGrant, Account, DeletionRequest, Member, Notice

AVISO_MAYORIA = "mayoria_edad"
VENTANA_AVISO = timedelta(days=30)
DELETION_TTL = timedelta(minutes=10)
AVISO_RESPALDOS = (
    "Los datos y documentos del integrante ya no están disponibles. "
    "Los respaldos anteriores los conservan hasta su vencimiento, como máximo 12 meses."
)
SIN_RESPONSABLE = "Un integrante menor de 18 años necesita al menos un adulto con permiso para gestionar. Asigna otro adulto antes."


def _cuenta_adulta(db: Session, cuenta_id: uuid.UUID) -> Account:
    account = db.get(Account, cuenta_id)
    if account is None or account.status != "activa":
        raise NoEncontrado
    if not servicio.es_adulto(db.get(Member, account.member_id)):
        raise Conflicto("El responsable debe ser una persona adulta.")
    return account


def registrar(db: Session, *, responsable_id: uuid.UUID | None, **datos) -> Member:
    member = servicio.crear(db, **datos)
    if responsable_id is not None:
        _cuenta_adulta(db, responsable_id)
        db.add(AccessGrant(account_id=responsable_id, member_id=member.id, level="gestionar"))
    elif not servicio.es_adulto(member):
        raise Conflicto(SIN_RESPONSABLE)
    servicio._guardar(db)
    return member


def permisos(db: Session, member: Member) -> list[tuple[AccessGrant, Account, Member]]:
    return list(db.execute(
        select(AccessGrant, Account, Member)
        .join(Account, Account.id == AccessGrant.account_id)
        .join(Member, Member.id == Account.member_id)
        .where(AccessGrant.member_id == member.id)
        .order_by(Member.name)
    ).tuples())


def _quedaria_sin_responsable(db: Session, member: Member, sin_cuenta: uuid.UUID) -> bool:
    if servicio.es_adulto(member):
        return False
    return not any(
        account.id != sin_cuenta and account.status == "activa" and servicio.es_adulto(titular)
        for grant, account, titular in permisos(db, member) if grant.level == "gestionar"
    )


def _exigir_control(ctx: Contexto) -> None:
    if not puede_administrar_permisos(ctx):
        raise Prohibido


def otorgar(db: Session, member: Member, ctx: Contexto, cuenta_id: uuid.UUID, nivel: str) -> None:
    _exigir_control(ctx)
    account = db.get(Account, cuenta_id)
    if account is None or account.status != "activa":
        raise NoEncontrado
    if account.member_id == member.id:
        raise Conflicto("El titular ya tiene acceso a su propia información.")
    if nivel == "ver" and _quedaria_sin_responsable(db, member, cuenta_id):
        raise Conflicto(SIN_RESPONSABLE)
    grant = db.scalar(select(AccessGrant).where(AccessGrant.member_id == member.id, AccessGrant.account_id == cuenta_id))
    if grant is None:
        db.add(AccessGrant(account_id=cuenta_id, member_id=member.id, level=nivel))
    else:
        grant.level = nivel
    db.commit()


def revocar(db: Session, member: Member, ctx: Contexto, cuenta_id: uuid.UUID) -> None:
    _exigir_control(ctx)
    grant = db.scalar(select(AccessGrant).where(AccessGrant.member_id == member.id, AccessGrant.account_id == cuenta_id))
    if grant is None:
        raise NoEncontrado
    if _quedaria_sin_responsable(db, member, cuenta_id):
        raise Conflicto(SIN_RESPONSABLE)
    db.delete(grant)
    db.commit()


# --- Mayoría de edad ---

def revisar_mayoria(db: Session) -> int:
    t = clock.now()
    creados = 0
    for member in db.scalars(select(Member).where(Member.archived_at.is_(None))):
        cumple = edad.fecha_mayoria(member.birth_date)
        if not cumple <= edad.hoy_en(member.timezone, t) < cumple + VENTANA_AVISO:
            continue
        destinatarios = set(db.scalars(select(Account.id).where(Account.member_id == member.id)))
        destinatarios |= set(db.scalars(
            select(AccessGrant.account_id).where(AccessGrant.member_id == member.id, AccessGrant.level == "gestionar")
        ))
        for cuenta_id in destinatarios:
            r = db.execute(
                insert(Notice).values(id=uuid.uuid4(), account_id=cuenta_id, member_id=member.id, kind=AVISO_MAYORIA)
                .on_conflict_do_nothing().returning(Notice.id)
            )
            creados += r.first() is not None
    db.commit()
    return creados


def avisos(db: Session, account: Account) -> list[tuple[Notice, Member | None]]:
    return list(db.execute(
        select(Notice, Member).outerjoin(Member, Member.id == Notice.member_id)
        .where(Notice.account_id == account.id).order_by(Notice.created_at.desc())
    ).tuples())


def marcar_leido(db: Session, account: Account, aviso_id: uuid.UUID) -> None:
    aviso = db.get(Notice, aviso_id)
    if aviso is None or aviso.account_id != account.id:
        raise NoEncontrado
    aviso.read_at = aviso.read_at or clock.now()
    db.commit()


# --- Baja ---

def archivar(db: Session, member: Member, archivado: bool) -> None:
    member.archived_at = clock.now() if archivado else None
    db.commit()


def solicitar_eliminacion(db: Session, member: Member, admin: Account) -> str:
    if admin.member_id == member.id:
        raise Conflicto("No puedes eliminar tu propio registro.")
    codigo = seguridad.new_recovery_code()
    valores = {"code_hash": seguridad.token_hash(seguridad.normalize_code(codigo)),
               "requested_by": admin.id, "expires_at": clock.now() + DELETION_TTL}
    db.execute(insert(DeletionRequest).values(member_id=member.id, **valores)
               .on_conflict_do_update(index_elements=["member_id"], set_=valores))
    db.commit()
    return codigo


def confirmar_eliminacion(db: Session, member: Member, codigo: str) -> None:
    req = db.get(DeletionRequest, member.id)
    if (req is None or req.expires_at <= clock.now()
            or req.code_hash != seguridad.token_hash(seguridad.normalize_code(codigo))):
        raise Conflicto("El código de confirmación no es válido o ya venció. Solicita la eliminación de nuevo.")
    from app.documentos import almacen
    from app.models import Document, DocumentPage

    archivos = list(db.scalars(select(DocumentPage.storage_name).join(Document, Document.id == DocumentPage.document_id)
                               .where(Document.member_id == member.id)))
    db.execute(delete(Account).where(Account.member_id == member.id))
    db.delete(member)
    db.commit()
    for nombre in archivos:  # los documentos dejan de estar disponibles; los respaldos los conservan hasta su vencimiento
        almacen.borrar(nombre)
