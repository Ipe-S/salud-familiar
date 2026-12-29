"""Historial de cambios y accesos a datos de salud.

Los cambios se registran en `before_flush`: el evento entra en la misma transacción que el dato,
así que si una de las dos escrituras falla, se revierten ambas."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

from app.models import (
    AccessGrant, AuditEvent, CareEvent, Dose, HealthCoverage, Medication, Member, MemberHealthCenter,
    SupplementaryInsurance, TherapySeries, EmergencyCard, Document,
)

AUDITADOS = {
    Member: "integrante",
    HealthCoverage: "prevision",
    SupplementaryInsurance: "seguro",
    MemberHealthCenter: "centro_integrante",
    AccessGrant: "permiso",
    CareEvent: "atencion",
    TherapySeries: "serie_terapia",
    Medication: "medicamento",
    Dose: "toma",
    EmergencyCard: "ficha_emergencia",
    Document: "documento",
}
IGNORADOS = {"created_at", "updated_at", "version", "extracted_text"}
ACTOR = "actor"


def asignar_actor(db: Session, account_id: uuid.UUID | None) -> None:
    db.info[ACTOR] = account_id


def _valor(v):
    if isinstance(v, uuid.UUID):
        return str(v)
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, date | datetime):
        return v.isoformat()
    return v


def _columnas(obj) -> dict:
    return {a.key: _valor(getattr(obj, a.key)) for a in inspect(obj).mapper.column_attrs if a.key not in IGNORADOS}


def _evento(actor, obj, accion: str, antes: dict | None, despues: dict | None) -> AuditEvent:
    member_id = obj.id if isinstance(obj, Member) else obj.member_id
    recurso_id = obj.center_id if isinstance(obj, MemberHealthCenter) else getattr(obj, "id", member_id)
    return AuditEvent(account_id=actor, member_id=member_id, action=accion, resource=AUDITADOS[type(obj)],
                      resource_id=str(recurso_id), old_values=antes, new_values=despues)


def _cambios(obj) -> tuple[dict, dict]:
    estado = inspect(obj)
    antes, despues = {}, {}
    for a in estado.mapper.column_attrs:
        historia = estado.attrs[a.key].history
        if historia.has_changes() and a.key not in IGNORADOS:
            antes[a.key] = _valor(historia.deleted[0]) if historia.deleted else None
            despues[a.key] = _valor(historia.added[0]) if historia.added else None
    return antes, despues


@event.listens_for(Session, "before_flush")
def _registrar_cambios(session: Session, flush_context, instances) -> None:
    actor = session.info.get(ACTOR)
    eventos = []
    for obj in session.new:
        if type(obj) in AUDITADOS:
            if getattr(obj, "id", False) is None:
                obj.id = uuid.uuid4()
            eventos.append(_evento(actor, obj, "crear", None, _columnas(obj)))
    for obj in session.dirty:
        if type(obj) in AUDITADOS:
            antes, despues = _cambios(obj)
            if despues:
                eventos.append(_evento(actor, obj, "modificar", antes, despues))
    for obj in session.deleted:
        if type(obj) in AUDITADOS:
            eventos.append(_evento(actor, obj, "eliminar", _columnas(obj), None))
    session.add_all(eventos)


def _sin_efecto(target, value, oldvalue, initiator):
    return value


# Carga el valor anterior antes de cada cambio, para que el historial nunca quede sin el dato previo.
for _modelo in AUDITADOS:
    for _atributo in inspect(_modelo).column_attrs:
        event.listen(getattr(_modelo, _atributo.key), "set", _sin_efecto, active_history=True, retval=True)


def registrar_acceso(db: Session, actor: uuid.UUID, member_id: uuid.UUID, recurso: str, recurso_id: str | None = None) -> None:
    """Se confirma antes de devolver los datos: si no queda registro, no se entrega la información."""
    db.add(AuditEvent(account_id=actor, member_id=member_id, action="abrir", resource=recurso, resource_id=recurso_id))
    db.commit()
