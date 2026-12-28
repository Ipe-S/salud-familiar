import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import clock
from app.familia import edad
from app.familia.autorizacion import Accion, Contexto, Nivel, authorize
from app.familia.run import normalizar_run
from app.models import (
    CHILE_TIMEZONES, AccessGrant, Account, HealthCenter, HealthCoverage,
    Member, MemberHealthCenter, SupplementaryInsurance,
)


class NoEncontrado(Exception):
    pass


class Prohibido(Exception):
    pass


class Conflicto(ValueError):
    pass


def es_adulto(member: Member) -> bool:
    return edad.es_adulto(member.birth_date, edad.hoy_en(member.timezone, clock.now()))


def contexto(db: Session, account: Account, member: Member) -> Contexto:
    otorgado = db.scalar(
        select(AccessGrant.level).where(AccessGrant.account_id == account.id, AccessGrant.member_id == member.id)
    )
    tiene_cuenta = db.scalar(select(Account.id).where(Account.member_id == member.id)) is not None
    return Contexto(
        cuenta_id=account.id,
        cuenta_integrante_id=account.member_id,
        es_admin=account.is_admin,
        integrante_id=member.id,
        integrante_adulto=es_adulto(member),
        integrante_tiene_cuenta=tiene_cuenta,
        nivel_otorgado={"ver": Nivel.VER, "gestionar": Nivel.GESTIONAR}.get(otorgado, Nivel.NINGUNO),
    )


def autorizar(db: Session, account: Account, member_id: uuid.UUID, accion: Accion) -> tuple[Member, Contexto]:
    """Sin permiso se responde como si el integrante no existiera."""
    member = db.get(Member, member_id)
    if member is None:
        raise NoEncontrado
    ctx = contexto(db, account, member)
    if not authorize(ctx, accion):
        raise NoEncontrado
    return member, ctx


def listar(db: Session, account: Account) -> list[tuple[Member, Contexto]]:
    members = db.scalars(select(Member).order_by(Member.name))
    return [(m, ctx) for m in members if (ctx := contexto(db, account, m)).es_admin or authorize(ctx, "ver")]


def validar_zona(zona: str) -> str:
    if zona not in CHILE_TIMEZONES:
        raise ValueError("Zona horaria no reconocida.")
    return zona


def _guardar(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflicto("Ya existe un integrante con ese RUN.") from None


def crear(
    db: Session, *, name: str, birth_date: date, relationship: str,
    run: str | None = None, timezone: str = "America/Santiago",
) -> Member:
    member = Member(
        name=name.strip(), birth_date=birth_date, relationship=relationship.strip(),
        run=normalizar_run(run) if run else None, timezone=validar_zona(timezone),
    )
    db.add(member)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise Conflicto("Ya existe un integrante con ese RUN.") from None
    return member


def actualizar(db: Session, member: Member, ctx: Contexto, cambios: dict) -> Member:
    basicos = {"name", "relationship"}
    if set(cambios) - basicos and not authorize(ctx, "gestionar"):
        raise NoEncontrado
    if set(cambios) & basicos and not (ctx.es_admin or authorize(ctx, "gestionar")):
        raise NoEncontrado
    if "run" in cambios:
        cambios["run"] = normalizar_run(cambios["run"]) if cambios["run"] else None
    if "timezone" in cambios:
        validar_zona(cambios["timezone"])
    for campo, valor in cambios.items():
        setattr(member, campo, valor.strip() if isinstance(valor, str) and campo in basicos else valor)
    _guardar(db)
    return member


# --- Previsión y seguros ---

def agregar_prevision(db: Session, member: Member, **datos) -> HealthCoverage:
    tipo = datos["kind"]
    if tipo == "fonasa" and datos.get("fonasa_tier") not in ("A", "B", "C", "D"):
        raise ValueError("Para Fonasa indica el tramo: A, B, C o D.")
    if tipo == "isapre" and not datos.get("isapre_name"):
        raise ValueError("Para Isapre indica el nombre de la Isapre.")
    if tipo == "otra" and not datos.get("detail"):
        raise ValueError("Describe la previsión en el detalle.")
    if tipo != "fonasa":
        datos["fonasa_tier"] = None
    if tipo != "isapre":
        datos["isapre_name"] = None
    cobertura = HealthCoverage(member_id=member.id, **datos)
    db.add(cobertura)
    db.commit()
    return cobertura


def historial_prevision(db: Session, member: Member) -> list[HealthCoverage]:
    return list(db.scalars(
        select(HealthCoverage).where(HealthCoverage.member_id == member.id)
        .order_by(HealthCoverage.start_date.desc(), HealthCoverage.created_at.desc())
    ))


def seguros(db: Session, member: Member) -> list[SupplementaryInsurance]:
    return list(db.scalars(
        select(SupplementaryInsurance).where(SupplementaryInsurance.member_id == member.id)
        .order_by(SupplementaryInsurance.created_at)
    ))


def agregar_seguro(db: Session, member: Member, insurer: str, plan: str | None) -> SupplementaryInsurance:
    seguro = SupplementaryInsurance(member_id=member.id, insurer=insurer.strip(), plan=plan)
    db.add(seguro)
    db.commit()
    return seguro


def quitar_seguro(db: Session, member: Member, seguro_id: uuid.UUID) -> None:
    seguro = db.get(SupplementaryInsurance, seguro_id)
    if seguro is None or seguro.member_id != member.id:
        raise NoEncontrado
    db.delete(seguro)
    db.commit()


# --- Centros de salud (catálogo compartido por la familia) ---

def centros(db: Session) -> list[HealthCenter]:
    return list(db.scalars(select(HealthCenter).order_by(HealthCenter.name)))


def centro(db: Session, centro_id: uuid.UUID) -> HealthCenter:
    c = db.get(HealthCenter, centro_id)
    if c is None:
        raise NoEncontrado
    return c


def guardar_centro(db: Session, c: HealthCenter) -> HealthCenter:
    db.add(c)
    db.commit()
    return c


def centros_de(db: Session, member: Member) -> list[HealthCenter]:
    return list(db.scalars(
        select(HealthCenter).join(MemberHealthCenter, MemberHealthCenter.center_id == HealthCenter.id)
        .where(MemberHealthCenter.member_id == member.id).order_by(HealthCenter.name)
    ))


def asociar_centro(db: Session, member: Member, centro_id: uuid.UUID) -> None:
    centro(db, centro_id)
    if db.get(MemberHealthCenter, (member.id, centro_id)) is None:
        db.add(MemberHealthCenter(member_id=member.id, center_id=centro_id))
        db.commit()


def desasociar_centro(db: Session, member: Member, centro_id: uuid.UUID) -> None:
    vinculo = db.get(MemberHealthCenter, (member.id, centro_id))
    if vinculo is None:
        raise NoEncontrado
    db.delete(vinculo)
    db.commit()
