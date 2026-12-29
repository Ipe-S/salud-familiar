from datetime import date, datetime, timezone

from alembic import command
from sqlalchemy import select, text

from app.db import get_engine
from app.models import ContactChannel
from tests.conftest import token
from tests.test_migrations import _alembic

VERIFICADOS = {
    "Salud Responde": ("600 360 7777", "https://saludresponde.minsal.cl/"),
    "Fonasa": ("600 360 3000", "https://sucursalserviciosweb.fonasa.cl/inicio/inicio"),
    "Superintendencia de Salud": ("600 836 9000", "https://www.supersalud.gob.cl/portal/w3-channel.html"),
    "SAMU": ("131", "https://saludresponde.minsal.cl/fiestas-patrias-samu/"),
    "Línea de prevención del suicidio": ("*4141",
                                         "https://portalsaluddigital.minsal.cl/teleasistencia/4141-linea-prevencion-del-suicidio/"),
}


def test_catalogo_inicial_con_fuente_y_fecha(db):
    with get_engine().connect() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
        connection.commit()
        command.upgrade(_alembic(connection), "head")
        connection.commit()
        filas = connection.execute(select(ContactChannel.name, ContactChannel.phone, ContactChannel.source_url,
                                          ContactChannel.reviewed_on)).all()
    assert {n: (p, f) for n, p, f, _ in filas} == VERIFICADOS
    assert {r for *_, r in filas} == {date(2026, 12, 29)}


def _contacto(db, revisado):
    db.add(ContactChannel(name="OIRS CESFAM Ficticio", kind="reclamo", phone="+56 2 2000 0000",
                          source_url="https://example.org/cesfam", reviewed_on=revisado,
                          updated_at=datetime.now(timezone.utc)))
    db.commit()


def test_dato_de_mas_de_12_meses_aparece_desactualizado(client, db, reloj, familia):
    _contacto(db, date(2025, 2, 28))
    _contacto(db, date(2025, 3, 2))
    lista = [c for c in client.get("/contactos", headers=familia["t"]["hija.prueba"]).json() if c["nombre"].startswith("OIRS")]
    assert sorted(c["desactualizado"] for c in lista) == [False, True]


def test_solo_un_administrador_edita_el_catalogo(client, db, reloj, familia):
    datos = {"nombre": "Farmacia comunal ficticia", "tipo": "orientacion", "telefono": "+56 2 2111 1111",
             "fuente": "https://example.org/farmacia", "revisado": "2026-03-01"}
    assert client.post("/contactos", json=datos, headers=familia["t"]["hija.prueba"]).status_code == 403
    creado = client.post("/contactos", json=datos, headers=familia["t"]["admin.prueba"])
    assert creado.status_code == 201 and creado.json()["desactualizado"] is False
    r = client.put(f"/contactos/{creado.json()['id']}", json={**datos, "telefono": "+56 2 2222 2222"},
                   headers=token(client, "admin.prueba"))
    assert r.json()["telefono"] == "+56 2 2222 2222"
