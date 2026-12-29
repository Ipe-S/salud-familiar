from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import clock
from app.cuentas import servicio
from app.db import get_engine
from app.main import app

SERVER_DIR = Path(__file__).resolve().parent.parent
CONTRASENA = "contraseña-de-prueba-1"


@pytest.fixture(scope="session")
def migrada():
    with get_engine().connect() as connection:
        cfg = Config(str(SERVER_DIR / "alembic.ini"))
        cfg.set_main_option("script_location", str(SERVER_DIR / "migrations"))
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
        connection.commit()


@pytest.fixture
def db(migrada):
    with Session(get_engine()) as session:
        yield session
    with get_engine().begin() as connection:
        connection.execute(text("SET LOCAL session_replication_role = replica"))  # el historial bloquea TRUNCATE
        tablas = connection.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'alembic_version'")
        ).scalars()
        connection.execute(text(f"TRUNCATE {', '.join(tablas)} CASCADE"))


class Reloj:
    def __init__(self) -> None:
        self.actual = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.actual

    def avanzar(self, **kwargs) -> None:
        self.actual += timedelta(**kwargs)


@pytest.fixture
def reloj(monkeypatch) -> Reloj:
    r = Reloj()
    monkeypatch.setattr(clock, "now", r)
    return r


@pytest.fixture
def client(db) -> TestClient:
    return TestClient(app)


@pytest.fixture
def crear_cuenta(db):
    def crear(usuario: str = "ana.prueba", admin: bool = False, contrasena: str = CONTRASENA, nacimiento: date = date(1980, 5, 17)):
        return servicio.create_account(
            db, username=usuario, password=contrasena, name=f"Integrante ficticio {usuario}",
            birth_date=nacimiento, relationship="titular", is_admin=admin,
        )

    return crear


def ingresar(client: TestClient, usuario: str = "ana.prueba", contrasena: str = CONTRASENA, dispositivo: str = "Teléfono de prueba"):
    return client.post("/sesiones", json={"usuario": usuario, "contrasena": contrasena, "dispositivo": dispositivo})


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def token(client: TestClient, usuario: str) -> dict[str, str]:
    r = ingresar(client, usuario=usuario)
    assert r.status_code == 200, r.text
    return auth(r.json()["token_acceso"])


def registrar(client: TestClient, admin: dict, **datos):
    datos = {"nombre": "Abuela Ficticia", "nacimiento": "1945-02-10", "parentesco": "abuela", **datos}
    return client.post("/integrantes", json=datos, headers=admin)


@pytest.fixture
def familia(client, crear_cuenta):
    """Admin, una hija y un primo con cuenta; la abuela es integrante gestionada sin cuenta."""
    cuentas = {u: crear_cuenta(u, admin=(u == "admin.prueba")) for u in ("admin.prueba", "hija.prueba", "primo.prueba")}
    tokens = {u: token(client, u) for u in cuentas}
    abuela = registrar(client, tokens["admin.prueba"]).json()["id"]
    return {"cuentas": cuentas, "t": tokens, "abuela": abuela}


def dar_permiso(client, familia, integrante_id, usuario, nivel, como="admin.prueba"):
    cuenta_id = familia["cuentas"][usuario].id
    return client.put(f"/integrantes/{integrante_id}/permisos/{cuenta_id}", json={"nivel": nivel},
                      headers=familia["t"][como])


def nueva_atencion(client, headers, integrante, **datos):
    datos = {"tipo": "control", **datos}
    return client.post(f"/integrantes/{integrante}/atenciones", json=datos, headers=headers)


@pytest.fixture(autouse=True)
def almacen_de_documentos(tmp_path, monkeypatch):
    """Cada prueba usa su propia carpeta y una clave de prueba (nunca la real)."""
    from app.documentos import almacen

    monkeypatch.setenv("DOCUMENTOS_DIR", str(tmp_path / "documentos"))
    monkeypatch.setenv("DOCUMENTOS_CLAVE", "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=")
    monkeypatch.delenv("DOCUMENTOS_CLAVE_FILE", raising=False)
    almacen.clave.cache_clear()
    yield tmp_path / "documentos"
    almacen.clave.cache_clear()
