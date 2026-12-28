import io
import logging
import logging.config
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from uvicorn.config import LOGGING_CONFIG

from app.familia import servicio
from app.main import app
from app.models import HealthCoverage, Member
from app.registro import FiltroDatosPersonales, configurar_registro
from tests.conftest import dar_permiso, registrar

RUN = "10.000.013-K"
RUN_NORMALIZADO = "10000013-K"
MEDICAMENTO = "Losartán 50 mg"


def sin_datos(texto: str) -> bool:
    return all(d not in texto for d in (RUN, RUN_NORMALIZADO, "10000013", MEDICAMENTO, "Losartán"))


@pytest.fixture
def salida():
    flujo = io.StringIO()
    handler = logging.StreamHandler(flujo)
    handler.addFilter(FiltroDatosPersonales())
    logger = logging.getLogger("prueba.registros")
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    yield logger, flujo
    logger.removeHandler(handler)


def test_filtro_oculta_run_y_mensajes_de_excepcion(salida):
    logger, flujo = salida
    logger.info("ingreso de %s", RUN)
    logger.info(f"RUN {RUN_NORMALIZADO} en el texto")
    try:
        raise ValueError(f"Failing row contains ({MEDICAMENTO}, {RUN_NORMALIZADO})")
    except ValueError as exc:
        logger.exception("falló al guardar")
        logger.error("detalle: %s", exc)
    texto = flujo.getvalue()
    assert sin_datos(texto), texto
    assert "[RUN]" in texto and "falló al guardar [ValueError]" in texto and "detalle: [ValueError]" in texto


def test_registros_de_uvicorn_no_contienen_datos(capsys):
    logging.config.dictConfig(LOGGING_CONFIG)
    configurar_registro()
    try:
        try:
            raise IntegrityError("INSERT ...", {"detail": MEDICAMENTO}, Exception(f"Key (run)=({RUN_NORMALIZADO}) already exists"))
        except IntegrityError:
            logging.getLogger("uvicorn.error").exception("Exception in ASGI application")
        logging.getLogger("uvicorn.access").info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:5000", "GET", "/health", "1.1", 200)
    finally:
        for nombre in ("uvicorn", "uvicorn.access"):
            logging.getLogger(nombre).handlers.clear()
    salida = capsys.readouterr()
    texto = salida.out + salida.err
    assert sin_datos(texto), texto
    assert "IntegrityError" in texto and "GET /health" in texto


@pytest.fixture
def con_run(client, familia):
    abuela, hija = familia["abuela"], familia["t"]["hija.prueba"]
    dar_permiso(client, familia, abuela, "hija.prueba", "gestionar")
    registrar(client, familia["t"]["admin.prueba"], nombre="Tío Ficticio", parentesco="tío", run=RUN)
    return abuela, hija


def _prevision_invalida(db, member, **datos):
    db.add(HealthCoverage(member_id=member.id, kind="fonasa", fonasa_tier="Z", detail=MEDICAMENTO,
                          start_date=date(2026, 1, 1)))
    db.commit()


def _run_repetido(db, member, ctx, cambios):
    db.add(Member(name="Copia Ficticia", relationship="tío", birth_date=date(1960, 1, 1), run=RUN_NORMALIZADO))
    db.commit()


@pytest.mark.parametrize("funcion, falla, ruta, metodo, cuerpo", [
    ("agregar_prevision", _prevision_invalida, "prevision", "post", {"tipo": "fonasa", "tramo": "A", "desde": "2026-01-01"}),
    ("actualizar", _run_repetido, "", "patch", {"parentesco": "abuela"}),
])
def test_errores_de_base_de_datos_no_filtran_datos(con_run, db, monkeypatch, caplog, capsys, funcion, falla, ruta, metodo, cuerpo):
    abuela, hija = con_run
    with pytest.raises(IntegrityError) as original:
        falla(db, db.get(Member, abuela), None, {}) if funcion == "actualizar" else falla(db, db.get(Member, abuela))
    db.rollback()
    assert not sin_datos(str(original.value)), "la prueba debe provocar un error que sí contenga los datos"

    monkeypatch.setattr(servicio, funcion, falla)
    caplog.set_level(logging.DEBUG)
    cliente = TestClient(app, raise_server_exceptions=False)
    r = getattr(cliente, metodo)(f"/integrantes/{abuela}/{ruta}".rstrip("/"), json=cuerpo, headers=hija)

    assert r.status_code == 500 and r.json() == {"detail": "Ocurrió un error interno. Intenta de nuevo."}
    salida = capsys.readouterr()
    for texto in (r.text, caplog.text, salida.out, salida.err):
        assert sin_datos(texto), texto
    assert "error interno IntegrityError" in caplog.text
