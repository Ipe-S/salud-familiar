"""Cambios desde un cursor para la copia local del teléfono (design D4, spec offline-sync)."""

from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.atenciones import esquemas as ea
from app.atenciones import servicio as atenciones
from app.atenciones.rutas import atencion
from app.avisos import contacto
from app.avisos import preferencias
from app.avisos.rutas import PreferenciasAvisos, preferencias_de
from app.auditoria import registrar_acceso
from app.cuentas.dependencias import SesionActual, sesion_actual
from app.deps import get_db
from app.emergencia.rutas import FichaEmergencia, FichaEmergenciaReducida, ficha, reducida
from app.familia import servicio as familia
from app.familia.autorizacion import authorize
from app.familia.rutas_integrantes import _acceso
from app.familia.esquemas import Aviso
from app.familia.rutas_familia import avisos as lista_avisos
from app.retiros.rutas import contactos as lista_contactos
from app.medicamentos import esquemas as em
from app.medicamentos.rutas import toma, tratamiento
from app.models import CareEvent, Dose, Medication, Pickup
from app.retiros import esquemas as er
from app.retiros import servicio as retiros
from app.retiros.rutas import retiro, vista_encargado

router = APIRouter(tags=["sincronizacion"])
SOLAPE = timedelta(minutes=2)


class IntegranteLocal(BaseModel):
    id: str
    nombre: str
    parentesco: str
    acceso: str
    ultimo_contacto: datetime | None = None


class TomaLocal(em.Toma):
    medicamento_id: str


class Cambios(BaseModel):
    cursor: datetime
    completa: bool
    integrantes: list[IntegranteLocal]
    atenciones: list[ea.Atencion]
    atenciones_ocultas: list[str]
    medicamentos: list[em.Tratamiento]
    tomas: list[TomaLocal]
    retiros: list[er.Retiro]
    retiros_encargado: list[er.RetiroEncargado]
    fichas: list[FichaEmergencia]
    fichas_pantalla_bloqueada: list[FichaEmergenciaReducida]
    preferencias: PreferenciasAvisos
    avisos: list[Aviso] = Field(default_factory=list, description="Avisos sin leer de los últimos 30 días")
    contactos: list[er.Contacto] = Field(default_factory=list, description="Catálogo de teléfonos útiles")


@router.get("/sincronizacion", summary="Cambios desde el último cursor (sin cursor: copia completa)")
def sincronizar(sesion: Annotated[SesionActual, Depends(sesion_actual)], db: Annotated[Session, Depends(get_db)],
                desde: AwareDatetime | None = None) -> Cambios:
    inicio = clock.now()
    resultado = Cambios(cursor=inicio - SOLAPE, completa=desde is None, integrantes=[], atenciones=[],
                        atenciones_ocultas=[], medicamentos=[], tomas=[], retiros=[], retiros_encargado=[], fichas=[], fichas_pantalla_bloqueada=[],
                        preferencias=preferencias_de(preferencias.obtener(db, sesion.account.id)))
    for member, ctx in familia.listar(db, sesion.account):
        if not authorize(ctx, "ver"):
            continue
        resultado.integrantes.append(IntegranteLocal(id=str(member.id), nombre=member.name,
                                                     parentesco=member.relationship, acceso=_acceso(ctx),
                                                     ultimo_contacto=contacto.ultimo_contacto(db, member.id)))
        resultado.fichas.append(ficha(db, member, ctx))
        if (r := reducida(db, member)) is not None:
            resultado.fichas_pantalla_bloqueada.append(r)
        antes = (len(resultado.atenciones), len(resultado.medicamentos), len(resultado.tomas), len(resultado.retiros))
        q = select(CareEvent).where(CareEvent.member_id == member.id)
        for ev in db.scalars(q if desde is None else q.where(CareEvent.updated_at > desde)):
            if authorize(ctx, "ver", atenciones.privacidad(db, ev)):
                resultado.atenciones.append(atencion(db, ev, member))
            elif desde is not None:
                resultado.atenciones_ocultas.append(str(ev.id))
        q = select(Medication).where(Medication.member_id == member.id)
        meds = list(db.scalars(q if desde is None else q.where(Medication.updated_at > desde)))
        resultado.medicamentos += [tratamiento(db, m) for m in meds]
        q = select(Dose).where(Dose.member_id == member.id)
        if desde is None:
            q = q.where(Dose.scheduled_at > inicio - timedelta(days=14))
        else:
            q = q.where(Dose.updated_at > desde)
        resultado.tomas += [TomaLocal(**toma(db, None, d).model_dump(), medicamento_id=str(d.medication_id))
                            for d in db.scalars(q)]
        q = select(Pickup).where(Pickup.member_id == member.id)
        resultado.retiros += [retiro(db, p) for p in db.scalars(q if desde is None else q.where(Pickup.updated_at > desde))]
        if antes != (len(resultado.atenciones), len(resultado.medicamentos), len(resultado.tomas), len(resultado.retiros)):
            registrar_acceso(db, sesion.account.id, member.id, "sincronizacion")
    resultado.retiros_encargado = [vista_encargado(db, p) for p in retiros.asignados(db, sesion.account)]
    limite = inicio - timedelta(days=30)
    resultado.avisos = [a for a in lista_avisos(sesion, db) if not a.leido and a.creado >= limite][:50]
    resultado.contactos = lista_contactos(sesion, db)
    return resultado
