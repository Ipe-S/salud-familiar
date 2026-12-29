from datetime import datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.avisos import outbox, preferencias
from app.models import Notice, NotificationOutbox
from tests.conftest import token

SCL = ZoneInfo("America/Santiago")


def local(h, m=0, dia=2):
    return datetime(2026, 3, dia, h, m, tzinfo=SCL)


def test_silencio_que_cruza_la_medianoche():
    p = preferencias.NoticePreference(
        quiet_start=time(22), quiet_end=time(7), timezone="America/Santiago", critical_in_quiet=True, disabled_kinds=[])
    assert preferencias.en_silencio(p, local(23)) and preferencias.en_silencio(p, local(6, 59))
    assert not preferencias.en_silencio(p, local(7)) and not preferencias.en_silencio(p, local(21, 59))
    assert preferencias.fin_silencio(p, local(23)) == local(7, dia=3)
    assert preferencias.entregar_desde(p, "stock_bajo", local(23)) == local(7, dia=3)
    assert preferencias.entregar_desde(p, "toma_sin_confirmacion", local(23)) == local(23)
    p.critical_in_quiet = False
    assert preferencias.entregar_desde(p, "toma_sin_confirmacion", local(23)) == local(7, dia=3)


def test_stock_bajo_en_silencio_se_entrega_al_terminar(client, db, reloj, familia):
    hija = familia["t"]["hija.prueba"]
    r = client.put("/cuentas/yo/preferencias-avisos", json={"silencio_desde": "22:00", "silencio_hasta": "07:00"}, headers=hija)
    assert r.status_code == 200 and r.json()["criticos_en_silencio"] is True
    cuenta = familia["cuentas"]["hija.prueba"].id
    reloj.actual = local(23)
    for tipo in ("stock_bajo", "toma_sin_confirmacion"):
        db.add(Notice(account_id=cuenta, member_id=familia["abuela"], kind=tipo, resource_id=f"x:{tipo}", created_at=reloj.actual))
    db.commit()
    outbox.encolar(db)
    cuando = {e.kind: e.next_attempt_at for e in db.scalars(select(NotificationOutbox))}
    assert cuando["stock_bajo"] == local(7, dia=3) and cuando["toma_sin_confirmacion"] == local(23)


def test_tipos_desactivados_y_los_que_no_se_pueden_desactivar(client, db, reloj, familia):
    hija = familia["t"]["hija.prueba"]
    malo = client.put("/cuentas/yo/preferencias-avisos", json={"tipos_desactivados": ["toma_sin_confirmacion"]}, headers=hija)
    assert malo.status_code == 400 and "no se pueden desactivar" in malo.json()["detail"]
    assert client.put("/cuentas/yo/preferencias-avisos", json={"silencio_desde": "22:00"}, headers=hija).status_code == 400
    assert client.put("/cuentas/yo/preferencias-avisos", json={"tipos_desactivados": ["stock_bajo"]}, headers=hija).status_code == 200
    cuenta = familia["cuentas"]["hija.prueba"].id
    db.add(Notice(account_id=cuenta, member_id=familia["abuela"], kind="stock_bajo", resource_id="m:stock"))
    db.commit()
    assert outbox.encolar(db) == 0
    assert [a["tipo"] for a in client.get("/avisos", headers=hija).json()] == []
    sync = client.get("/sincronizacion", headers=token(client, "hija.prueba")).json()
    assert sync["preferencias"]["tipos_desactivados"] == ["stock_bajo"]
