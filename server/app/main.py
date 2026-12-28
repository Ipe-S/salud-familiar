from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.cuentas.rutas import router as cuentas
from app.db import ping
from app.familia.rutas_familia import router as familia
from app.familia.rutas_integrantes import router as integrantes
from app.familia.rutas_salud import router as salud

app = FastAPI(title="Salud Familiar", version="0.1.0")
for router in (cuentas, integrantes, salud, familia):
    app.include_router(router)


@app.get("/health", include_in_schema=False)
def health() -> JSONResponse:
    if ping():
        return JSONResponse({"status": "ok"})
    return JSONResponse({"status": "db_unavailable"}, status_code=503)
