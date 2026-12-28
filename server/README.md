# Servidor

API (FastAPI) y worker de Salud Familiar. Ambos usan la misma imagen; cambia solo el comando.

| Carpeta | Contenido |
| --- | --- |
| `app/` | Código de la API (`app.main`) y del worker (`app.worker`) |
| `tests/` | Pruebas con pytest |

## Configuración

| Variable | Uso | Valor por defecto |
| --- | --- | --- |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` | Conexión a PostgreSQL | `db`, `5432`, `salud`, `salud` |
| `DB_PASSWORD_FILE` | Archivo con la contraseña (secreto de Docker) | — |
| `DB_PASSWORD` | Contraseña directa, solo para pruebas | — |

## Pruebas

No hace falta instalar Python: las pruebas corren en contenedores, con una base PostgreSQL desechable.

```powershell
cd server
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
docker compose -f docker-compose.test.yml down -v
```

## Migraciones

Alembic, en `migrations/`. La API aplica `alembic upgrade head` al arrancar; el worker no migra.

```bash
docker compose exec api alembic current
docker compose exec api alembic downgrade -1
```

Cada migración nueva se escribe a mano a partir de `app/models.py`. La prueba `test_migraciones_coinciden_con_modelos` falla si los modelos y las migraciones no coinciden.
