from sqlalchemy import select

from app import cli, respaldos
from app.models import BackupRun, Notice
from tests.conftest import token


def avisos(db, cuenta, tipo=None):
    q = select(Notice).where(Notice.account_id == cuenta.id)
    if tipo:
        q = q.where(Notice.kind == tipo)
    return list(db.scalars(q))


def test_respaldo_exitoso_registra_fecha_tamano_y_verificacion(db, reloj, familia):
    r = respaldos.registrar(db, "local", True, tamano=123_456, integridad=True)
    guardado = db.get(BackupRun, r.id)
    assert (guardado.finished_at, guardado.size_bytes, guardado.integrity_ok) == (reloj.actual, 123_456, True)
    assert avisos(db, familia["cuentas"]["admin.prueba"]) == []


def test_falla_avisa_solo_a_los_administradores_sin_repetir(db, reloj, familia):
    respaldos.registrar(db, "externo", False, error="destino_no_disponible")
    respaldos.registrar(db, "externo", False, error="destino_no_disponible")
    assert len(avisos(db, familia["cuentas"]["admin.prueba"], respaldos.AVISO_FALLO)) == 1
    assert avisos(db, familia["cuentas"]["hija.prueba"]) == []


def test_verificacion_fallida_tambien_avisa(db, reloj, familia):
    respaldos.registrar(db, "local", True, tamano=10, integridad=False)
    assert len(avisos(db, familia["cuentas"]["admin.prueba"], respaldos.AVISO_FALLO)) == 1


def test_aviso_leido_permite_un_aviso_nuevo(db, reloj, familia):
    respaldos.registrar(db, "local", False, error="volcado")
    aviso = avisos(db, familia["cuentas"]["admin.prueba"])[0]
    aviso.read_at = reloj.actual
    db.commit()
    respaldos.registrar(db, "local", False, error="volcado")
    assert len(avisos(db, familia["cuentas"]["admin.prueba"], respaldos.AVISO_FALLO)) == 2


def test_sin_respaldo_local_en_36_horas_avisa(db, reloj, familia):
    respaldos.registrar(db, "local", True, 1, True)
    respaldos.registrar(db, "externo", True, 1, True)
    reloj.avanzar(hours=36)
    assert respaldos.revisar(db) == []
    reloj.avanzar(minutes=1)
    assert respaldos.revisar(db) == [respaldos.AVISO_ATRASADO]


def test_copia_externa_de_mas_de_7_dias_avisa(db, reloj, familia):
    respaldos.registrar(db, "externo", True, 1, True)
    for _ in range(7):
        reloj.avanzar(days=1)
        respaldos.registrar(db, "local", True, 1, True)
    assert respaldos.revisar(db) == []
    reloj.avanzar(minutes=1)
    assert respaldos.revisar(db) == [respaldos.AVISO_EXTERNO]


def test_respaldo_fallido_no_cuenta_como_correcto(db, reloj, familia):
    respaldos.registrar(db, "local", True, 1, True)
    respaldos.registrar(db, "externo", True, 1, True)
    reloj.avanzar(hours=30)
    respaldos.registrar(db, "local", True, 1, integridad=False)
    reloj.avanzar(hours=7)
    assert respaldos.AVISO_ATRASADO in respaldos.revisar(db)


def test_comando_y_mensaje_en_la_app(client, db, reloj, familia, capsys):
    assert cli.main(["registrar-respaldo", "--destino", "externo", "--estado", "fallo", "--error", "destino_no_disponible"]) == 0
    assert "registrado" in capsys.readouterr().out
    lista = client.get("/avisos", headers=token(client, "admin.prueba")).json()
    assert [a["tipo"] for a in lista] == [respaldos.AVISO_FALLO]
    assert "respaldo" in lista[0]["mensaje"]
