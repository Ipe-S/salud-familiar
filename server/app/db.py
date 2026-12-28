from functools import lru_cache

from sqlalchemy import Engine, create_engine, text

import app.auditoria  # noqa: F401  (registra el historial en toda sesión)
from app.config import database_url


@lru_cache
def get_engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True, hide_parameters=True)


def ping() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
