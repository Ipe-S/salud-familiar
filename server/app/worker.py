import logging
import signal
import time

from sqlalchemy.orm import Session

from app.cuentas import servicio
from app import respaldos
from app.familia import permisos
from app.db import get_engine, ping
from app.registro import configurar_registro

log = logging.getLogger("worker")
INTERVAL_SECONDS = 30
CLEANUP_EVERY = 120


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
        elif vuelta % CLEANUP_EVERY == 0:
            try:
                with Session(get_engine()) as db:
                    servicio.cleanup(db)
                    permisos.revisar_mayoria(db)
                    respaldos.revisar(db)
            except Exception as e:
                log.error("falló el mantenimiento periódico: %s", type(e).__name__)
        vuelta += 1
        for _ in range(INTERVAL_SECONDS):
            if stopping:
                break
            time.sleep(1)
    log.info("worker detenido")


if __name__ == "__main__":
    main()
