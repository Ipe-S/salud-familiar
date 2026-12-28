import os
from functools import lru_cache
from pathlib import Path

from sqlalchemy.engine import URL


@lru_cache
def database_url() -> URL:
    password_file = os.environ.get("DB_PASSWORD_FILE")
    password = Path(password_file).read_text().strip() if password_file else os.environ.get("DB_PASSWORD", "")
    return URL.create(
        "postgresql+psycopg",
        username=os.environ.get("DB_USER", "salud"),
        password=password,
        host=os.environ.get("DB_HOST", "db"),
        port=int(os.environ.get("DB_PORT", "5432")),
        database=os.environ.get("DB_NAME", "salud"),
    )
