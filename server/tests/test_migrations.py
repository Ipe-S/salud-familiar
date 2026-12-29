from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text

from app.db import get_engine
from app.models import Base

SERVER_DIR = Path(__file__).resolve().parent.parent
TABLAS = {
    "member",
    "account",
    "access_grant",
    "device",
    "audit_event",
    "login_throttle",
    "access_token",
    "refresh_token",
    "recovery_code",
    "health_coverage",
    "supplementary_insurance",
    "health_center",
    "member_health_center",
    "invitation",
    "deletion_request",
    "notice",
    "backup_run",
    "therapy_series",
    "care_event",
    "care_event_share",
    "medication",
    "medication_version",
    "dose",
    "stock_movement",
    "prescription",
    "prescription_item",
    "pickup",
    "pickup_item",
    "contact_channel",
    "notification_outbox",
    "idempotency_key",
    "emergency_card",
    "document",
    "document_page",
    "document_link",
    "ges_catalog_version",
    "ges_problem",
    "ges_case",
    "ges_stage",
    "notice_preference",
}


def _alembic(connection) -> Config:
    cfg = Config(str(SERVER_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(SERVER_DIR / "migrations"))
    cfg.attributes["connection"] = connection
    return cfg


def _tablas(connection) -> set[str]:
    return set(inspect(connection).get_table_names()) - {"alembic_version"}


@pytest.fixture
def base_vacia():
    with get_engine().connect() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
        connection.commit()
        yield connection
        connection.rollback()
        command.upgrade(_alembic(connection), "head")
        connection.commit()


def test_sube_y_baja_sobre_base_vacia(base_vacia):
    cfg = _alembic(base_vacia)
    assert _tablas(base_vacia) == set()

    command.upgrade(cfg, "head")
    base_vacia.commit()
    assert _tablas(base_vacia) == TABLAS

    command.downgrade(cfg, "base")
    base_vacia.commit()
    assert _tablas(base_vacia) == set()

    command.upgrade(cfg, "head")
    base_vacia.commit()
    assert _tablas(base_vacia) == TABLAS


def test_migraciones_coinciden_con_modelos(base_vacia):
    command.upgrade(_alembic(base_vacia), "head")
    base_vacia.commit()
    diferencias = compare_metadata(MigrationContext.configure(base_vacia), Base.metadata)
    assert diferencias == []
