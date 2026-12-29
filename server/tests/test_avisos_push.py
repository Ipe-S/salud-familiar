import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app.atenciones import recordatorios
from app.avisos import escalamiento, outbox
from app.models import Device, NotificationOutbox
from tests.conftest import auth, dar_permiso, ingresar, nueva_atencion

SCL = ZoneInfo("America/Santiago")
SENSIBLES = ["Abuela Ficticia", "abuela", "Losartán", "CESFAM", "ayuno", "10000013", "10.000.013", "examen",
             "hija.prueba", "Integrante ficticio", "medicamento", "toma", "comprimido"]


class EnviadorDePrueba:
    def __init__(self, falla=None):
        self.enviados, self.falla = [], falla

    def enviar(self, mensaje):
        if self.falla:
            raise self.falla
        self.enviados.append(mensaje)


@pytest.fixture
def con_avisos(client, db, reloj, familia):
    """Avisos reales de una atención con preparación y de una toma crítica sin confirmar."""
    abuela = familia["abuela"]
    client.patch(f"/integrantes/{abuela}", json={"run": "10.000.013-K"}, headers=familia["t"]["admin.prueba"])
    dar_permiso(client, familia, abuela, "hija.prueba", "gestionar")
    sesion = ingresar(client, usuario="hija.prueba", dispositivo="Teléfono de prueba").json()
    hija = auth(sesion["token_acceso"])
    assert client.put("/dispositivos/actual/push", json={"token": "token-fcm-de-prueba-1"}, headers=hija).status_code == 204
    centro = client.post("/centros", json={"nombre": "CESFAM Ficticio Norte", "tipo": "cesfam"}, headers=hija).json()["id"]
    nueva_atencion(client, hija, abuela, tipo="examen", fecha="2026-03-02T08:30:00-03:00", centro_id=centro,
                   preparacion="ayuno desde las 22:00", preparacion_desde="2026-03-01T22:00:00-03:00",
                   acompanante_id=str(familia["cuentas"]["hija.prueba"].id))
    client.post(f"/integrantes/{abuela}/medicamentos", headers=hija, json={
        "nombre": "Losartán", "presentacion": "comprimido 50 mg", "dosis": "1 comprimido", "critico": True,
        "horario": {"tipo": "horas", "horas": ["08:00"]}, "inicio": "2026-03-01", "confirmado": True})
    reloj.actual = datetime(2026, 3, 1, 20, 0, tzinfo=SCL)
    recordatorios.revisar(db)
    reloj.actual = datetime(2026, 3, 2, 8, 31, tzinfo=SCL)
    recordatorios.revisar(db)
    escalamiento.revisar(db)
    return sesion


def test_el_push_no_contiene_datos_de_salud(db, con_avisos):
    assert outbox.encolar(db) >= 3
    enviador = EnviadorDePrueba()
    assert outbox.entregar(db, enviador) >= 3
    for m in enviador.enviados:
        texto = json.dumps(m, ensure_ascii=False)
        assert [s for s in SENSIBLES if s.lower() in texto.lower()] == [], texto
        assert m["message"]["notification"] == {"title": "Salud Familiar", "body": "Hay un aviso familiar."}
        assert set(m["message"]["data"]) == {"tipo", "ref"} and m["message"]["token"] == "token-fcm-de-prueba-1"
    prioridades = {m["message"]["android"]["priority"] for m in enviador.enviados}
    assert prioridades == {"high", "normal"}


def test_cada_aviso_se_envia_una_sola_vez(db, con_avisos):
    outbox.encolar(db)
    primera = outbox.encolar(db)
    enviador = EnviadorDePrueba()
    outbox.entregar(db, enviador)
    outbox.entregar(db, enviador)
    assert primera == 0
    assert len(enviador.enviados) == db.query(NotificationOutbox).count()


def test_reintenta_con_espera_y_limpia_tokens_invalidos(db, reloj, con_avisos):
    outbox.encolar(db)
    assert outbox.entregar(db, EnviadorDePrueba(falla=OSError("sin red"))) == 0
    entrada = db.scalars(select(NotificationOutbox)).first()
    assert entrada.status == "pendiente" and entrada.attempts == 1 and entrada.next_attempt_at > reloj.actual
    reloj.avanzar(minutes=3)
    outbox.entregar(db, EnviadorDePrueba(falla=outbox.TokenInvalido()))
    assert db.get(Device, con_avisos["dispositivo_id"]).push_token is None
    reloj.avanzar(minutes=10)
    outbox.entregar(db, EnviadorDePrueba())
    db.expire_all()
    assert {e.status for e in db.scalars(select(NotificationOutbox))} == {"sin_dispositivo"}


def test_sin_credenciales_no_se_envia_nada(db, con_avisos, monkeypatch):
    monkeypatch.delenv("FCM_PROYECTO", raising=False)
    outbox.encolar(db)
    assert outbox.construir_enviador() is None
    assert outbox.entregar(db, None) == 0


def test_sin_servicio_de_push_la_cola_se_limpia_a_los_7_dias(db, reloj, con_avisos):
    creados = outbox.encolar(db)
    assert creados >= 3 and outbox.limpiar(db) == 0
    db.query(NotificationOutbox).update({NotificationOutbox.created_at: reloj.actual - timedelta(days=8)})
    db.commit()
    assert outbox.limpiar(db) == creados
