"""Servicio aparte que solo entrega la cola de push. Es el único con salida a internet (hacia FCM);
el worker y la API siguen sin ella."""

import logging
import signal
import time

from sqlalchemy.orm import Session

from app.avisos import outbox
from app.db import get_engine, ping
from app.registro import configurar_registro

log = logging.getLogger("push")
INTERVALO = 15


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    configurar_registro()
    enviador = outbox.construir_enviador()
    if enviador is None:
        log.warning("sin credenciales de FCM: no se enviará push")
    detener = False

    def parar(*_):
        nonlocal detener
        detener = True

    signal.signal(signal.SIGTERM, parar)
    signal.signal(signal.SIGINT, parar)
    while not detener:
        if enviador is not None and ping():
            try:
                with Session(get_engine()) as db:
                    outbox.entregar(db, enviador)
            except Exception as e:
                log.error("falló la entrega de push: %s", type(e).__name__)
        for _ in range(INTERVALO):
            if detener:
                break
            time.sleep(1)


if __name__ == "__main__":
    main()
