from datetime import timedelta

from sqlalchemy import select, update

from app.avisos import contacto
from app.models import Device, Notice
from tests.conftest import dar_permiso, token


def test_telefono_sin_contacto_24_horas_avisa_al_cuidador_principal(client, db, reloj, familia):
    yo = familia["cuentas"]["hija.prueba"]
    dar_permiso(client, familia, yo.member_id, "primo.prueba", "gestionar", como="hija.prueba")
    client.post(f"/integrantes/{yo.member_id}/medicamentos", headers=familia["t"]["hija.prueba"], json={
        "nombre": "Insulina", "dosis": "10 unidades", "critico": True, "inicio": "2026-03-01",
        "horario": {"tipo": "horas", "horas": ["08:00"]}, "confirmado": True})
    ultimo = db.scalar(select(Device.last_used_at).where(Device.account_id == yo.id))

    reloj.actual = ultimo + timedelta(hours=23)
    assert contacto.revisar(db) == 0
    reloj.actual = ultimo + timedelta(hours=25)
    assert contacto.revisar(db) == 1
    assert contacto.revisar(db) == 0
    aviso = db.scalars(select(Notice).where(Notice.kind == contacto.SIN_CONTACTO)).one()
    assert aviso.account_id == familia["cuentas"]["primo.prueba"].id

    primo = token(client, "primo.prueba")
    texto = client.get("/avisos", headers=primo).json()[0]["mensaje"]
    assert "más de 24 horas sin sincronizar" in texto
    integrante = next(i for i in client.get("/sincronizacion", headers=primo).json()["integrantes"] if i["id"] == str(yo.member_id))
    assert integrante["ultimo_contacto"] is not None


def test_sin_medicamentos_criticos_no_avisa(client, db, reloj, familia):
    db.execute(update(Device).values(last_used_at=reloj.actual - timedelta(days=3)))
    db.commit()
    assert contacto.revisar(db) == 0
