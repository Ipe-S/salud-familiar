import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.atenciones.reglas import sumar_meses
from app.familia import edad
from app.familia import servicio as familia
from app.familia.autorizacion import authorize
from app.familia.servicio import Conflicto, NoEncontrado, Prohibido
from app.models import Account, Medication, Member, Pickup, PickupItem, Prescription, PrescriptionItem, StockMovement

SEGUIMIENTO = timedelta(days=7)
RESULTADOS = ("completo", "parcial", "sin_stock", "no_realizado")


class VersionDistinta(Exception):
    def __init__(self, actual: Pickup):
        self.actual = actual


def _medicamentos(db: Session, member: Member, items: dict[uuid.UUID, Decimal]) -> None:
    if not items:
        raise ValueError("La receta debe incluir al menos un medicamento.")
    for med_id, cantidad in items.items():
        med = db.get(Medication, med_id)
        if med is None or med.member_id != member.id:
            raise NoEncontrado
        if cantidad <= 0:
            raise ValueError("Cada medicamento necesita una cantidad mayor que cero por entrega.")


def _validar_encargado(db: Session, cuenta_id: uuid.UUID | None) -> None:
    if cuenta_id is not None:
        cuenta = db.get(Account, cuenta_id)
        if cuenta is None or cuenta.status != "activa":
            raise NoEncontrado


def crear_receta(db: Session, member: Member, datos: dict, items: dict[uuid.UUID, Decimal], lugar: str | None,
                 centro_id: uuid.UUID | None, encargado: uuid.UUID | None) -> Prescription:
    _medicamentos(db, member, items)
    if datos["expires_on"] < datos["issued_on"]:
        raise ValueError("El vencimiento no puede ser anterior a la emisión.")
    _validar_encargado(db, encargado)
    receta = Prescription(id=uuid.uuid4(), member_id=member.id, version=1, updated_at=clock.now(), **datos)
    db.add(receta)
    db.flush()
    db.add_all(PrescriptionItem(prescription_id=receta.id, medication_id=m, quantity_per_delivery=q) for m, q in items.items())
    if lugar:
        # Entregas mensuales propuestas desde la emisión; cada fecha se ajusta según lo que diga el centro.
        for n in range(receta.deliveries):
            retiro = Pickup(id=uuid.uuid4(), prescription_id=receta.id, member_id=member.id, number=n + 1,
                            scheduled_on=sumar_meses(receta.issued_on, n), place=lugar,
                            center_id=centro_id or receta.center_id, responsible_account_id=encargado,
                            status="programado", version=1, updated_at=clock.now())
            db.add(retiro)
            db.flush()
            db.add_all(PickupItem(pickup_id=retiro.id, medication_id=m, expected=q) for m, q in items.items())
    db.commit()
    return receta


def retiro_de(db: Session, member: Member, retiro_id: uuid.UUID) -> Pickup:
    retiro = db.get(Pickup, retiro_id)
    if retiro is None or retiro.member_id != member.id:
        raise NoEncontrado
    return retiro


def retiro_como_encargado(db: Session, cuenta: Account, retiro_id: uuid.UUID, accion: str) -> Pickup:
    """El encargado ve y registra su retiro aunque no tenga acceso a la ficha (spec medication-pickups)."""
    retiro = db.get(Pickup, retiro_id)
    if retiro is None:
        raise NoEncontrado
    if retiro.responsible_account_id == cuenta.id:
        return retiro
    if not authorize(familia.contexto(db, cuenta, db.get(Member, retiro.member_id)), accion):
        raise NoEncontrado
    return retiro


def actualizar_retiro(db: Session, retiro: Pickup, cambios: dict, version: int) -> Pickup:
    if retiro.version != version:
        raise VersionDistinta(retiro)
    if retiro.status != "programado":
        raise Conflicto("Este retiro ya tiene resultado.")
    _validar_encargado(db, cambios.get("responsible_account_id"))
    for campo, valor in cambios.items():
        setattr(retiro, campo, valor)
    retiro.version += 1
    retiro.updated_at = clock.now()
    db.commit()
    return retiro


def items(db: Session, retiro: Pickup) -> list[tuple[PickupItem, Medication]]:
    return list(db.execute(select(PickupItem, Medication).join(Medication, Medication.id == PickupItem.medication_id)
                           .where(PickupItem.pickup_id == retiro.id).order_by(Medication.name)).tuples())


def registrar_resultado(db: Session, cuenta: Account, retiro: Pickup, estado: str,
                        recibidos: dict[uuid.UUID, Decimal], seguimiento: date | None) -> Pickup:
    if estado not in RESULTADOS:
        raise ValueError("Resultado no reconocido.")
    if retiro.status != "programado":
        raise Conflicto("Este retiro ya tiene resultado.")
    t = clock.now()
    for item, med in items(db, retiro):
        if estado == "completo":
            item.received = item.expected
        elif estado == "parcial":
            recibido = recibidos.get(med.id)
            if recibido is None or not 0 <= recibido <= Decimal(item.expected):
                raise ValueError(f"Indica cuánto se recibió de {med.name}, entre 0 y {item.expected}.")
            item.received = recibido
        else:
            item.received = Decimal(0)
        if item.received > 0:
            mov = StockMovement(id=uuid.uuid4(), medication_id=med.id, kind="retiro", quantity=item.received,
                                note="Retiro", occurred_at=t, created_by=cuenta.id)
            db.add(mov)
            db.flush()
            item.stock_movement_id = mov.id
            med.updated_at = t
    if estado == "parcial" and all(Decimal(i.received) == Decimal(i.expected) for i, _ in items(db, retiro)):
        estado = "completo"
    retiro.status, retiro.resolved_at = estado, t
    if estado != "completo":
        hoy = edad.hoy_en(db.get(Member, retiro.member_id).timezone, t)
        retiro.follow_up_on = seguimiento or hoy + SEGUIMIENTO
    retiro.version += 1
    retiro.updated_at = t
    db.commit()
    return retiro


def pendientes(db: Session, retiro: Pickup) -> list[tuple[Medication, Decimal]]:
    if retiro.status in ("programado", "completo"):
        return []
    return [(med, Decimal(i.expected) - Decimal(i.received or 0)) for i, med in items(db, retiro)
            if Decimal(i.received or 0) < Decimal(i.expected)]


def asignados(db: Session, cuenta: Account) -> list[Pickup]:
    return list(db.scalars(select(Pickup).where(Pickup.responsible_account_id == cuenta.id, Pickup.status == "programado")
                           .order_by(Pickup.scheduled_on)))


def exigir_gestion(db: Session, cuenta: Account, retiro: Pickup) -> None:
    if retiro.responsible_account_id != cuenta.id and not authorize(
            familia.contexto(db, cuenta, db.get(Member, retiro.member_id)), "gestionar"):
        raise Prohibido
