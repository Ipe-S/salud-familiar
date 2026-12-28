"""Única decisión de acceso a datos de salud por integrante (design D6)."""

import uuid
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Literal

Accion = Literal["ver", "gestionar"]


class Nivel(IntEnum):
    NINGUNO = 0
    VER = 1
    GESTIONAR = 2


@dataclass(frozen=True)
class Privacidad:
    """Registro privado: visible solo para el titular y las cuentas que él elija."""

    privado: bool = False
    cuentas_permitidas: frozenset[uuid.UUID] = field(default_factory=frozenset)


@dataclass(frozen=True)
class Contexto:
    cuenta_id: uuid.UUID
    cuenta_integrante_id: uuid.UUID
    es_admin: bool
    integrante_id: uuid.UUID
    integrante_adulto: bool
    integrante_tiene_cuenta: bool
    nivel_otorgado: Nivel = Nivel.NINGUNO

    @property
    def es_titular(self) -> bool:
        return self.cuenta_integrante_id == self.integrante_id


def nivel(ctx: Contexto) -> Nivel:
    if ctx.es_titular:
        return Nivel.GESTIONAR if ctx.integrante_adulto else Nivel.VER
    return ctx.nivel_otorgado


def authorize(ctx: Contexto, accion: Accion, privacidad: Privacidad | None = None) -> bool:
    requerido = Nivel.GESTIONAR if accion == "gestionar" else Nivel.VER
    if nivel(ctx) < requerido:
        return False
    if privacidad is not None and privacidad.privado:
        return ctx.es_titular or ctx.cuenta_id in privacidad.cuentas_permitidas
    return True


def puede_ver_basico(ctx: Contexto) -> bool:
    """Nombre y parentesco: lo ve el administrador aunque no tenga acceso clínico."""
    return ctx.es_admin or nivel(ctx) >= Nivel.VER


def puede_administrar_permisos(ctx: Contexto) -> bool:
    """Un adulto con cuenta controla sus propios permisos; el administrador no puede otorgarse acceso a él.
    Para integrantes gestionados (sin cuenta o menores) deciden el administrador o quien tenga «gestionar»."""
    if ctx.integrante_tiene_cuenta and ctx.integrante_adulto:
        return ctx.es_titular
    return ctx.es_admin or nivel(ctx) >= Nivel.GESTIONAR
