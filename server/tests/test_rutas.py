"""Toda ruta exige sesión, salvo una lista explícita, y toda ruta con {integrante_id} pasa por la autorización."""

import uuid
from typing import Annotated

import pytest
from fastapi import Depends
from fastapi.routing import APIRoute

from app.cuentas.dependencias import SesionActual, sesion_actual
from app.main import app

PUBLICAS = {
    ("GET", "/health"),
    ("POST", "/sesiones"),
    ("POST", "/sesiones/renovar"),
    ("POST", "/recuperaciones/usar"),
    ("POST", "/invitaciones/usar"),
}


def _llamadas(dependant):
    for dep in dependant.dependencies:
        yield dep.call
        yield from _llamadas(dep)


def _rutas(aplicacion):
    for route in aplicacion.routes:
        if isinstance(route, APIRoute):
            for metodo in route.methods:
                yield metodo, route.path, set(_llamadas(route.dependant))


def problemas(aplicacion) -> list[str]:
    encontrados = []
    for metodo, ruta, llamadas in _rutas(aplicacion):
        if (metodo, ruta) in PUBLICAS:
            continue
        if sesion_actual not in llamadas:
            encontrados.append(f"{metodo} {ruta}: no exige sesión")
        elif "{integrante_id}" in ruta and not any(getattr(c, "autoriza_integrante", False) for c in llamadas):
            encontrados.append(f"{metodo} {ruta}: no autoriza por integrante")
    return encontrados


def test_todas_las_rutas_aplican_autorizacion():
    assert problemas(app) == []


def test_la_lista_de_rutas_publicas_esta_al_dia():
    existentes = {(m, r) for m, r, _ in _rutas(app)}
    assert PUBLICAS <= existentes


def test_hay_rutas_por_integrante_cubiertas():
    assert sum("{integrante_id}" in r for _, r, _ in _rutas(app)) >= 15


@pytest.fixture
def rutas_inseguras():
    originales = list(app.router.routes)

    @app.get("/integrantes/{integrante_id}/sin-autorizar")
    def sin_autorizar(integrante_id: uuid.UUID, sesion: Annotated[SesionActual, Depends(sesion_actual)]):
        return {}

    @app.get("/abierta")
    def abierta():
        return {}

    yield
    app.router.routes[:] = originales


def test_detecta_rutas_inseguras(rutas_inseguras):
    assert sorted(problemas(app)) == [
        "GET /abierta: no exige sesión",
        "GET /integrantes/{integrante_id}/sin-autorizar: no autoriza por integrante",
    ]


def test_operation_id_unicos_para_el_cliente_generado():
    ids = [op["operationId"] for ruta in app.openapi()["paths"].values() for op in ruta.values()]
    assert len(ids) == len(set(ids)), sorted({i for i in ids if ids.count(i) > 1})


def test_esquemas_sin_diccionarios_sin_tipo():
    """El cliente Kotlin generado no puede deserializar Map<String, Any>: todo diccionario debe declarar su tipo."""
    sin_tipo = []

    def revisar(nombre, esquema):
        if isinstance(esquema, dict):
            if esquema.get("type") == "object" and "properties" not in esquema and esquema.get("additionalProperties", True) in (True, {}):
                sin_tipo.append(nombre)
            for clave, valor in esquema.items():
                revisar(f"{nombre}.{clave}", valor)
        elif isinstance(esquema, list):
            for i, valor in enumerate(esquema):
                revisar(f"{nombre}[{i}]", valor)

    revisar("openapi", app.openapi()["components"]["schemas"])
    assert sin_tipo == []


def test_esquemas_con_nombres_unicos():
    """FastAPI antepone el módulo cuando dos modelos se llaman igual; el cliente Kotlin queda ilegible."""
    assert [n for n in app.openapi()["components"]["schemas"] if "__" in n] == []
