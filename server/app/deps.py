from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.db import get_engine


def get_db() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
