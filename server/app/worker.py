import logging
import signal
import time

from sqlalchemy.orm import Session

from app import respaldos
from app.atenciones import recordatorios
from app.avisos import contacto, escalamiento, outbox
from app.retiros import avisos as retiros_avisos
from app.emergencia import servicio as emergencia
from app.documentos import ocr
from app.ges import avisos as ges_avisos
from app.documentos import servicio as documentos
from app.cuentas import servicio
from app.db import get_engine, ping
from app.familia import permisos
from app.registro import configurar_registro
from app.sincronizacion import idempotencia

log = logging.getLogger("worker")
INTERVAL_SECONDS = 30
CLEANUP_EVERY = 120


def _tarea(nombre: str, funcion) -> None:
    try:
        with Session(get_engine()) as db:
            funcion(db)
    except Exception as e:
        log.error("falló la tarea %s: %s", nombre, type(e).__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    configurar_registro()
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    log.info("worker iniciado")
    vuelta = 0
    while not stopping:
        if not ping():
            log.warning("base de datos no disponible")
        else:
            _tarea("recordatorios", recordatorios.revisar)
            _tarea("escalamiento", escalamiento.revisar)
            _tarea("encolar_push", outbox.encolar)
            _tarea("ocr_encolar", ocr.encolar)
            _tarea("ocr_recoger", ocr.recoger)
            if vuelta % CLEANUP_EVERY == 0:
                _tarea("limpieza", servicio.cleanup)
                _tarea("idempotencia", idempotencia.limpiar)
                _tarea("cola_push", outbox.limpiar)
                _tarea("mayoria_de_edad", permisos.revisar_mayoria)
                _tarea("respaldos", respaldos.revisar)
                _tarea("avisos_de_retiros", retiros_avisos.revisar)
                _tarea("fichas_de_emergencia", emergencia.revisar)
                _tarea("papelera_de_documentos", documentos.purgar)
                _tarea("plazos_ges", ges_avisos.revisar)
                _tarea("telefonos_sin_contacto", contacto.revisar)
        vuelta += 1
        for _ in range(INTERVAL_SECONDS):
            if stopping:
                break
            time.sleep(1)
    log.info("worker detenido")


if __name__ == "__main__":
    main()
