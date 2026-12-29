"""Tarea 5.1 de documentos-y-derechos: una consulta completa, con cada vínculo y su registro en el historial."""

from tests.conftest import dar_permiso, nueva_atencion, token
from tests.test_documentos import JPEG, PDF, subir
from tests.test_exportacion import contiene
from tests.test_ges import ARCHIVO
from app.ges import catalogo


def test_consulta_completa(client, db, reloj, familia):
    catalogo.cargar_archivo(db, ARCHIVO)
    dar_permiso(client, familia, familia["abuela"], "hija.prueba", "gestionar")
    h = familia["t"]["hija.prueba"]
    base = f"/integrantes/{familia['abuela']}"

    # 1. Hora con el especialista
    control = nueva_atencion(client, h, familia["abuela"], tipo="consulta", especialidad="endocrinología",
                             fecha="2026-03-02T09:00:00-03:00").json()
    # 2. La orden de examen que entregan en la consulta, adjunta a la hora
    orden = subir(client, f"{base}/documentos", h, [("orden-1.jpg", JPEG)], titulo="Orden de hemoglobina glicosilada").json()
    assert client.post(f"{base}/documentos/{orden['id']}/vinculos", json={"tipo": "atencion", "id": control["id"]},
                       headers=h).status_code == 201
    client.post(f"{base}/atenciones/{control['id']}/cerrar", json={"notas": "Pidió examen", "proximo_control_meses": 3}, headers=h)
    # 3. El examen, con su resultado pendiente
    examen = nueva_atencion(client, h, familia["abuela"], tipo="examen", fecha="2026-03-05T08:00:00-03:00",
                            preparacion="ayuno de 8 horas").json()
    client.post(f"{base}/atenciones/{examen['id']}/cerrar", json={"resultado_esperado": "2026-03-10"}, headers=h)
    pendientes = client.get(f"{base}/atenciones", params={"pendientes": True}, headers=h).json()
    assert examen["id"] in [p["id"] for p in pendientes]
    # 4. El resultado, vinculado al examen: deja de estar pendiente
    resultado = subir(client, f"{base}/documentos", h, [("resultado.pdf", PDF)], tipo="resultado", titulo="Resultado HbA1c").json()
    client.post(f"{base}/documentos/{resultado['id']}/vinculos", json={"tipo": "atencion", "id": examen["id"]}, headers=h)
    pendientes = client.get(f"{base}/atenciones", params={"pendientes": True}, headers=h).json()
    assert examen["id"] not in [p["id"] for p in pendientes]
    # 5. Caso GES con su constancia
    caso = client.post(f"{base}/ges", json={"problema": 7, "aseguradora": "Fonasa", "notificado": "2026-03-02"}, headers=h).json()
    assert caso["problema"]["nombre"] == "Diabetes mellitus tipo 2" and caso["sin_constancia"] is True
    constancia = subir(client, f"{base}/documentos", h, [("c.pdf", PDF)], tipo="constancia_ges", titulo="Constancia GES").json()
    client.post(f"{base}/documentos/{constancia['id']}/vinculos", json={"tipo": "caso_ges", "id": caso["id"]}, headers=h)
    assert client.get(f"{base}/ges", headers=h).json()[0]["sin_constancia"] is False
    client.post(f"{base}/ges/{caso['id']}/etapas", headers=h, json={
        "tipo": "tratamiento", "fecha_limite": "2026-04-01", "origen_fecha": "constancia GES del 02-03-2026"})
    # 6. Resumen para el próximo control, una semana después del examen
    reloj.avanzar(days=11)
    h = token(client, "hija.prueba")
    pdf = client.post(f"{base}/resumen", json={"secciones": ["atenciones", "preguntas"], "preguntas": "¿Ajustar la dieta?"},
                      headers=h).content
    assert contiene(pdf, "endocrinología") and contiene(pdf, "¿Ajustar la dieta?")

    # Cada vínculo quedó guardado
    docs = {d["titulo"]: d["vinculos"] for d in client.get("/documentos", headers=h).json()}
    assert docs["Orden de hemoglobina glicosilada"] == [{"tipo": "atencion", "id": control["id"]}]
    assert docs["Resultado HbA1c"] == [{"tipo": "atencion", "id": examen["id"]}]
    assert docs["Constancia GES"] == [{"tipo": "caso_ges", "id": caso["id"]}]
    proximo = [a for a in client.get(f"{base}/atenciones", params={"pendientes": True}, headers=h).json() if a["estado"] == "por_agendar"]
    assert proximo[0]["sugerida"] == "2026-06-01"

    # Y cada paso quedó en el historial, con quién lo hizo
    historial = client.get(f"{base}/historial", params={"limite": 500}, headers=token(client, "hija.prueba")).json()
    hechos = {(e["accion"], e["recurso"]) for e in historial if e["usuario"] == "hija.prueba"}
    for esperado in [("crear", "atencion"), ("modificar", "atencion"), ("crear", "documento"), ("compartir", "resumen_pdf"),
                     ("abrir", "atenciones")]:
        assert esperado in hechos, esperado
    creados = [e for e in historial if e["accion"] == "crear" and e["recurso"] == "documento"]
    assert len(creados) == 3
    resultado_examen = next(e for e in historial if e["accion"] == "modificar" and e["recurso"] == "atencion"
                            and e["recurso_id"] == examen["id"] and "result_received_at" in (e["despues"] or {}))
    assert resultado_examen["antes"]["result_received_at"] is None
