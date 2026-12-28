"""Registros técnicos sin datos personales: ni nombres, RUN, diagnósticos ni medicamentos."""

import logging
import re
import traceback

_RUN = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-?[\dkK]\b")
LOGGERS = ("", "uvicorn", "uvicorn.error", "uvicorn.access")


def _limpiar(valor):
    if isinstance(valor, BaseException):
        return f"[{type(valor).__name__}]"
    if isinstance(valor, str):
        return _RUN.sub("[RUN]", valor)
    return valor


class FiltroDatosPersonales(logging.Filter):
    """Las excepciones se registran con su tipo y las líneas de código, nunca con su mensaje:
    los errores de la base de datos repiten los valores que se intentaban guardar."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(_limpiar(a) for a in record.args)
        elif isinstance(record.args, dict):
            record.args = {k: _limpiar(v) for k, v in record.args.items()}
        record.msg = _limpiar(record.msg) if isinstance(record.msg, str | BaseException) else record.msg
        if record.exc_info and record.exc_info[1] is not None:
            tipo, _, tb = record.exc_info
            detalle = f" [{tipo.__name__}]\n{''.join(traceback.format_tb(tb)).rstrip()}"
            record.msg = f"{record.msg}{detalle.replace('%', '%%') if record.args else detalle}"
        record.exc_info, record.exc_text, record.stack_info = None, None, None
        return True


def configurar_registro() -> None:
    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    filtro = FiltroDatosPersonales()
    for nombre in LOGGERS:
        for handler in logging.getLogger(nombre).handlers:
            if not any(isinstance(f, FiltroDatosPersonales) for f in handler.filters):
                handler.addFilter(filtro)
