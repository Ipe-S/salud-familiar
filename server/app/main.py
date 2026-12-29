import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.atenciones.rutas import router as atenciones
from app.medicamentos.rutas import router as medicamentos
from app.retiros.rutas import router as retiros
from app.sincronizacion.rutas import router as sincronizacion
from app.emergencia.rutas import router as emergencia
from app.documentos.rutas import router as documentos
from app.ges.rutas import router as ges
from app.exportacion.rutas import router as exportacion
from app.avisos.rutas import router as avisos
from app.cuentas.rutas import router as cuentas
from app.db import ping
from app.familia.rutas_familia import router as familia
from app.familia.rutas_integrantes import router as integrantes
from app.familia.rutas_salud import router as salud
from app.registro import configurar_registro
from app.sincronizacion import idempotencia

configurar_registro()
log = logging.getLogger("app")

app = FastAPI(title="Salud Familiar", version="0.1.0", generate_unique_id_function=lambda route: route.name)
for router in (cuentas, integrantes, salud, familia, atenciones, medicamentos, retiros, sincronizacion, emergencia, documentos, ges,
               exportacion, avisos):
    app.include_router(router)


app.middleware("http")(idempotencia.middleware)


@app.middleware("http")
async def errores_sin_datos(request: Request, call_next):
    """Un error inesperado se registra solo con su tipo y la ruta, sin el mensaje ni los datos."""
    try:
        return await call_next(request)
    except Exception as exc:
        ruta = getattr(request.scope.get("route"), "path", request.url.path)
        log.error("error interno %s en %s %s", type(exc).__name__, request.method, ruta)
        return JSONResponse({"detail": "Ocurrió un error interno. Intenta de nuevo."}, status_code=500)


@app.get("/health", include_in_schema=False)
def health() -> JSONResponse:
    if ping():
        return JSONResponse({"status": "ok"})
    return JSONResponse({"status": "db_unavailable"}, status_code=503)
