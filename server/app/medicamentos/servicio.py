import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.encoders import jsonable_encoder
from sqlalchemy import case, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import clock
from app.familia import servicio as familia
from app.familia.servicio import Conflicto, NoEncontrado
from app.medicamentos import horarios
from app.models import Account, Dose, Medication, MedicationVersion, Member, StockMovement

VENTANA_ATRAS = timedelta(days=7)
HORIZONTE = timedelta(days=14)
VERSIONADOS = ("name", "active_ingredient", "presentation", "dose_text", "units_per_dose", "route", "critical",
               "instructions", "schedule", "timezone", "starts_on", "ends_on", "permanent", "status", "status_reason",
               "escalate_first_minutes", "escalate_next_minutes")


class VersionDistinta(Exception):
    def __init__(self, actual: Medication):
        self.actual = actual


class TomaYaConfirmada(Exception):
    def __init__(self, toma: Dose):
        self.toma = toma


def obtener(db: Session, member: Member, medicamento_id: uuid.UUID) -> Medication:
    med = db.get(Medication, medicamento_id)
    if med is None or med.member_id != member.id:
        raise NoEncontrado
    return med


def crear(db: Session, cuenta: Account, member: Member, datos: dict) -> Medication:
    datos["schedule"] = horarios.validar(datos["schedule"])
    datos["timezone"] = datos.get("timezone") or member.timezone
    familia.validar_zona(datos["timezone"])
    med = Medication(id=uuid.uuid4(), member_id=member.id, created_by=cuenta.id, status="activo", version=1,
                     updated_at=clock.now(), **{k: v for k, v in datos.items() if v is not None})
    db.add(med)
    db.commit()
    return med


def _guardar_version(db: Session, cuenta: Account, med: Medication) -> None:
    db.add(MedicationVersion(medication_id=med.id, version=med.version, changed_by=cuenta.id, changed_at=clock.now(),
                             snapshot=jsonable_encoder({c: getattr(med, c) for c in VERSIONADOS})))
    med.version += 1
    med.updated_at = clock.now()


def actualizar(db: Session, cuenta: Account, med: Medication, cambios: dict, version: int) -> Medication:
    if med.version != version:
        raise VersionDistinta(med)
    if med.status != "activo":
        raise Conflicto("Solo se puede cambiar un tratamiento activo.")
    if "schedule" in cambios:
        cambios["schedule"] = horarios.validar(cambios["schedule"])
    if "timezone" in cambios:
        familia.validar_zona(cambios["timezone"])
    _guardar_version(db, cuenta, med)
    for campo, valor in cambios.items():
        setattr(med, campo, valor)
    db.commit()
    return med


def cambiar_estado(db: Session, cuenta: Account, med: Medication, estado: str, motivo: str | None) -> Medication:
    if estado == med.status:
        raise Conflicto("El tratamiento ya está en ese estado.")
    _guardar_version(db, cuenta, med)
    med.status, med.status_reason, med.status_changed_at = estado, motivo, clock.now()
    db.commit()
    return med


# --- Stock ---

def stock(db: Session, med: Medication) -> Decimal:
    signo = case((StockMovement.kind.in_(("toma", "perdida")), -1), else_=1)
    total = db.scalar(select(func.coalesce(func.sum(StockMovement.quantity * signo), 0))
                      .where(StockMovement.medication_id == med.id))
    return Decimal(total).quantize(Decimal("0.01"))


def dias_restantes(med: Medication, cantidad: Decimal) -> int | None:
    por_dia = horarios.tomas_por_dia(med.schedule)
    if not por_dia:
        return None
    return max(0, int(cantidad / (Decimal(str(por_dia)) * Decimal(med.units_per_dose))))


def mover_stock(db: Session, cuenta: Account, med: Medication, tipo: str, cantidad: Decimal | None,
                contada: Decimal | None, nota: str | None) -> StockMovement:
    if tipo == "ajuste":
        if contada is None:
            raise ValueError("Para ajustar, indica cuántas unidades contaste.")
        cantidad = contada - stock(db, med)
    elif cantidad is None or cantidad <= 0:
        raise ValueError("Indica una cantidad mayor que cero.")
    mov = StockMovement(id=uuid.uuid4(), medication_id=med.id, kind=tipo, quantity=cantidad, note=nota,
                        occurred_at=clock.now(), created_by=cuenta.id)
    med.updated_at = clock.now()
    db.add(mov)
    db.commit()
    return mov


# --- Tomas ---

def previstas(med: Medication, desde: datetime, hasta: datetime) -> list[horarios.TomaPrevista]:
    return horarios.generar(med.id, med.schedule, med.timezone, med.starts_on, med.ends_on, desde, hasta)


def tomas(db: Session, med: Medication, desde: datetime, hasta: datetime) -> list[tuple[horarios.TomaPrevista, Dose | None]]:
    lista = previstas(med, desde, hasta)
    registradas = {d.id: d for d in db.scalars(select(Dose).where(Dose.id.in_([t.id for t in lista])))}
    return [(t, registradas.get(t.id)) for t in lista]


def _descontar(db: Session, cuenta: Account, med: Medication, toma: Dose) -> None:
    db.execute(insert(StockMovement).values(
        id=uuid.uuid4(), medication_id=med.id, kind="toma", quantity=med.units_per_dose, dose_id=toma.id,
        occurred_at=clock.now(), created_by=cuenta.id).on_conflict_do_nothing())


def _registrar(db: Session, cuenta: Account, med: Medication, toma_id: str, cuando: datetime,
               estado: str, hasta: datetime | None) -> tuple[Dose, bool]:
    t = clock.now()
    creada = db.execute(insert(Dose).values(
        id=toma_id, medication_id=med.id, member_id=med.member_id, scheduled_at=cuando, status=estado,
        postponed_until=hasta, registered_by=cuenta.id, registered_at=t, version=1, updated_at=t,
    ).on_conflict_do_nothing().returning(Dose.id)).first() is not None
    toma = db.execute(select(Dose).where(Dose.id == toma_id).with_for_update()).scalar_one()
    if not creada:
        if toma.status == "tomada":
            db.rollback()
            if estado == "tomada" and toma.registered_by == cuenta.id:
                return toma, False
            raise TomaYaConfirmada(toma)
        toma.status, toma.postponed_until, toma.registered_by, toma.registered_at = estado, hasta, cuenta.id, t
        toma.version += 1
        toma.updated_at = t
    if estado == "tomada":
        _descontar(db, cuenta, med, toma)
        med.updated_at = t
    db.commit()
    return toma, creada


def registrar_toma(db: Session, cuenta: Account, med: Medication, toma_id: str, estado: str,
                   hasta: datetime | None = None) -> tuple[Dose, bool]:
    if med.status != "activo":
        raise Conflicto("El tratamiento no está activo.")
    if estado == "pospuesta" and hasta is None:
        raise ValueError("Indica hasta cuándo se pospone la toma.")
    t = clock.now()
    prevista = next((p for p in previstas(med, t - VENTANA_ATRAS, t + HORIZONTE) if p.id == toma_id), None)
    if prevista is None:
        raise NoEncontrado
    return _registrar(db, cuenta, med, toma_id, prevista.cuando, estado, hasta)


def registrar_uso(db: Session, cuenta: Account, med: Medication, cuando: datetime) -> tuple[Dose, bool]:
    if med.schedule["tipo"] != "segun_necesidad":
        raise Conflicto("Este medicamento tiene horario: registra la toma correspondiente.")
    if cuando > clock.now() + timedelta(minutes=5):
        raise ValueError("No se puede registrar un uso en el futuro.")
    toma_id = f"{med.id}:uso:{cuando.astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}"
    return _registrar(db, cuenta, med, toma_id, cuando, "tomada", None)
