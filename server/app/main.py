from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.cuentas.rutas import router as cuentas
from app.db import ping

app = FastAPI(title="Salud Familiar", version="0.1.0")
app.include_router(cuentas)


@app.get("/health", include_in_schema=False)
def health() -> JSONResponse:
    if ping():
        return JSONResponse({"status": "ok"})
    return JSONResponse({"status": "db_unavailable"}, status_code=503)
