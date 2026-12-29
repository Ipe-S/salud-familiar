import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.atenciones.rutas import _nombre_cuenta
from app.auditoria import registrar_acceso
from app.cuentas.dependencias import SesionActual, administrador, sesion_actual
from app.deps import get_db
from app.familia.dependencias import Gestionar, Ver
from app.familia.rutas_integrantes import ERRORES, error
from app.medicamentos import servicio as medicamentos
from app.models import ContactChannel, HealthCenter, Member, Pickup, Prescription, PrescriptionItem, Medication
from app.retiros import esquemas as e
from app.retiros import servicio

router = APIRouter(tags=["recetas y retiros"])
DB = Annotated[Session, Depends(get_db)]
Sesion = Annotated[SesionActual, Depends(sesion_actual)]
NO_EXISTE = HTTPException(status.HTTP_404_NOT_FOUND, "Retiro no encontrado.")
VIGENCIA_CONTACTO = timedelta(days=365)


def contacto(c: ContactChannel) -> e.Contacto:
    hoy = clock.now().date()
    return e.Contacto(id=c.id, nombre=c.name, tipo=c.kind, telefono=c.phone, url=c.url, descripcion=c.description,
                      fuente=c.source_url, revisado=c.reviewed_on, desactualizado=hoy - c.reviewed_on > VIGENCIA_CONTACTO)


def _contactos(db: Session) -> list[e.Contacto]:
    return [contacto(c) for c in db.scalars(select(ContactChannel).where(ContactChannel.kind.in_(("orientacion", "reclamo")))
                                            .order_by(ContactChannel.kind, ContactChannel.name))]


def retiro(db: Session, r: Pickup) -> e.Retiro:
    pend = servicio.pendientes(db, r)
    return e.Retiro(
        id=r.id, receta_id=r.prescription_id, integrante_id=r.member_id, numero=r.number, fecha=r.scheduled_on,
        ventana=r.time_window, lugar=r.place, centro_id=r.center_id, encargado_id=r.responsible_account_id,
        encargado=_nombre_cuenta(db, r.responsible_account_id), llevar=r.to_bring, estado=r.status,
        seguimiento=r.follow_up_on,
        items=[e.ItemRetiro(medicamento_id=m.id, nombre=m.name, esperado=i.expected, recibido=i.received)
               for i, m in servicio.items(db, r)],
        pendientes=[e.Pendiente(medicamento_id=m.id, nombre=m.name, cantidad=q,
                                dias_stock_en_casa=medicamentos.dias_restantes(m, medicamentos.stock(db, m)))
                    for m, q in pend],
        contactos=_contactos(db) if r.status == "sin_stock" else [],
        version=r.version,
    )


def receta(db: Session, p: Prescription) -> e.Receta:
    meds = db.execute(select(PrescriptionItem, Medication).join(Medication, Medication.id == PrescriptionItem.medication_id)
                      .where(PrescriptionItem.prescription_id == p.id).order_by(Medication.name)).tuples()
    retiros = db.scalars(select(Pickup).where(Pickup.prescription_id == p.id).order_by(Pickup.number))
    return e.Receta(id=p.id, tipo=p.kind, emitida=p.issued_on, vence=p.expires_on, centro_id=p.center_id,
                    entregas=p.deliveries, notas=p.notes,
                    medicamentos=[e.ItemRetiro(medicamento_id=m.id, nombre=m.name, esperado=i.quantity_per_delivery,
                                               recibido=None) for i, m in meds],
                    retiros=[retiro(db, r) for r in retiros])


def vista_encargado(db: Session, r: Pickup) -> e.RetiroEncargado:
    centro = db.get(HealthCenter, r.center_id) if r.center_id else None
    return e.RetiroEncargado(
        id=r.id, integrante=db.get(Member, r.member_id).name, fecha=r.scheduled_on, ventana=r.time_window,
        lugar=r.place, centro=e.CentroRetiro(nombre=centro.name, direccion=centro.address, telefono=centro.phone)
        if centro else None,
        medicamentos=[e.ItemRetiro(medicamento_id=m.id, nombre=m.name, esperado=i.expected, recibido=i.received)
                      for i, m in servicio.items(db, r)],
        llevar=r.to_bring, estado=r.status)


def _recibidos(datos: e.Resultado) -> dict[uuid.UUID, Decimal]:
    return {c.medicamento_id: c.cantidad for c in datos.recibidos}


@router.get("/integrantes/{integrante_id}/recetas", summary="Recetas del integrante")
def recetas(a: Ver, db: DB) -> list[e.Receta]:
    registrar_acceso(db, a.account.id, a.member.id, "recetas")
    return [receta(db, p) for p in db.scalars(select(Prescription).where(Prescription.member_id == a.member.id)
                                              .order_by(Prescription.issued_on.desc()))]


@router.post("/integrantes/{integrante_id}/recetas", status_code=201, summary="Registrar una receta y proponer sus retiros")
def crear_receta(datos: e.RecetaNueva, a: Gestionar, db: DB) -> e.Receta:
    try:
        p = servicio.crear_receta(
            db, a.member, {"kind": datos.tipo, "issued_on": datos.emitida, "expires_on": datos.vence,
                           "center_id": datos.centro_id, "deliveries": datos.entregas, "notes": datos.notas},
            {c.medicamento_id: c.cantidad for c in datos.medicamentos}, datos.lugar_retiro, datos.centro_retiro_id,
            datos.encargado_id)
    except ERRORES as exc:
        raise error(exc) from None
    return receta(db, p)


@router.get("/integrantes/{integrante_id}/retiros", summary="Retiros del integrante, con pendientes")
def retiros(a: Ver, db: DB) -> list[e.Retiro]:
    registrar_acceso(db, a.account.id, a.member.id, "retiros")
    return [retiro(db, r) for r in db.scalars(select(Pickup).where(Pickup.member_id == a.member.id)
                                              .order_by(Pickup.scheduled_on))]


@router.patch("/integrantes/{integrante_id}/retiros/{retiro_id}", summary="Ajustar fecha, lugar o encargado")
def modificar_retiro(retiro_id: uuid.UUID, datos: e.RetiroCambios, a: Gestionar, db: DB):
    mapa = {"fecha": "scheduled_on", "ventana": "time_window", "lugar": "place", "centro_id": "center_id",
            "encargado_id": "responsible_account_id", "llevar": "to_bring"}
    cambios = {mapa[k]: v for k, v in datos.model_dump(exclude_unset=True).items() if k in mapa}
    try:
        r = servicio.actualizar_retiro(db, servicio.retiro_de(db, a.member, retiro_id), cambios, datos.version)
    except servicio.VersionDistinta as exc:
        db.rollback()
        return JSONResponse(status_code=409, content=jsonable_encoder({
            "detail": "Otra persona cambió este retiro mientras lo editabas.", "actual": retiro(db, db.get(Pickup, exc.actual.id))}))
    except ERRORES as exc:
        raise error(exc) from None
    return retiro(db, r)


@router.post("/integrantes/{integrante_id}/retiros/{retiro_id}/resultado", summary="Registrar el resultado del retiro")
def resultado(retiro_id: uuid.UUID, datos: e.Resultado, a: Gestionar, db: DB) -> e.Retiro:
    try:
        r = servicio.registrar_resultado(db, a.account, servicio.retiro_de(db, a.member, retiro_id), datos.estado,
                                         _recibidos(datos), datos.seguimiento)
    except ERRORES as exc:
        raise error(exc) from None
    return retiro(db, r)


@router.get("/retiros/asignados", summary="Retiros que me tocan como encargado")
def asignados(sesion: Sesion, db: DB) -> list[e.RetiroEncargado]:
    return [vista_encargado(db, r) for r in servicio.asignados(db, sesion.account)]


@router.get("/retiros/{retiro_id}", summary="Lo necesario para hacer un retiro (encargado)")
def ver_como_encargado(retiro_id: uuid.UUID, sesion: Sesion, db: DB) -> e.RetiroEncargado:
    try:
        return vista_encargado(db, servicio.retiro_como_encargado(db, sesion.account, retiro_id, "ver"))
    except servicio.NoEncontrado:
        raise NO_EXISTE from None


@router.post("/retiros/{retiro_id}/resultado", summary="El encargado registra cómo le fue")
def resultado_encargado(retiro_id: uuid.UUID, datos: e.Resultado, sesion: Sesion, db: DB) -> e.RetiroEncargado:
    try:
        r = servicio.retiro_como_encargado(db, sesion.account, retiro_id, "gestionar")
        servicio.exigir_gestion(db, sesion.account, r)
        r = servicio.registrar_resultado(db, sesion.account, r, datos.estado, _recibidos(datos), datos.seguimiento)
    except servicio.NoEncontrado:
        raise NO_EXISTE from None
    except ERRORES as exc:
        raise error(exc) from None
    return vista_encargado(db, r)


@router.get("/contactos", summary="Teléfonos de orientación, reclamo y urgencia")
def contactos(_: Sesion, db: DB) -> list[e.Contacto]:
    return [contacto(c) for c in db.scalars(select(ContactChannel).order_by(ContactChannel.kind, ContactChannel.name))]


def _guardar_contacto(c: ContactChannel, datos: e.ContactoDatos) -> None:
    c.name, c.kind, c.phone, c.description = datos.nombre, datos.tipo, datos.telefono, datos.descripcion
    c.url = str(datos.url) if datos.url else None
    c.source_url, c.reviewed_on, c.updated_at = str(datos.fuente), datos.revisado, clock.now()


@router.post("/contactos", status_code=201, summary="Agregar un contacto (administrador)")
def crear_contacto(datos: e.ContactoDatos, _: Annotated[SesionActual, Depends(administrador)], db: DB) -> e.Contacto:
    c = ContactChannel(id=uuid.uuid4())
    _guardar_contacto(c, datos)
    db.add(c)
    db.commit()
    return contacto(c)


@router.put("/contactos/{contacto_id}", summary="Actualizar un contacto tras revisarlo (administrador)")
def actualizar_contacto(contacto_id: uuid.UUID, datos: e.ContactoDatos,
                        _: Annotated[SesionActual, Depends(administrador)], db: DB) -> e.Contacto:
    c = db.get(ContactChannel, contacto_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contacto no encontrado.")
    _guardar_contacto(c, datos)
    db.commit()
    return contacto(c)
