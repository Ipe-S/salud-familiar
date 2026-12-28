# Notas para agentes

- El equipo de desarrollo es Windows sin Python, JDK ni SDK de Android: todo se compila y prueba con Docker.
- Pruebas del servidor: `bash scripts/pruebas.sh servidor` (usa `server/docker-compose.test.yml`, base desechable).
- Pruebas y compilación de Android: `bash scripts/pruebas.sh android` (imagen `android/docker/Dockerfile`, caché en el volumen `salud-familiar-gradle`).
- Stack local: `cd deploy && docker compose up -d --build --wait`, luego `curl http://127.0.0.1:8090/health`.
- La imagen del servidor tiene dos etapas: `runtime` (Compose) y `test` (pytest). Compose debe usar `target: runtime`.
- Migraciones escritas a mano; `tests/test_migrations.py` verifica que coincidan con `app/models.py`.
- No modificar la configuración de git; el hook se activa con `git config core.hooksPath .githooks` (lo hace el usuario).
- Comandos de administración de cuentas: `docker compose exec api python -m app.cli --help` (ver `docs/cuentas.md`).
- Las pruebas que dependen de la hora usan el fixture `reloj` (`tests/conftest.py`); el código debe llamar `clock.now()`, nunca `datetime.now()` directo.
- En esta terminal los heredocs de más de ~8 KB se cortan: escribir archivos grandes en partes o con la herramienta de archivos.
- Toda ruta nueva con `{integrante_id}` debe usar `acceso_integrante(...)` (alias `Basico`, `Ver`, `Gestionar`, `Admin` en `app/familia/dependencias.py`); las demás exigen `sesion_actual`. `tests/test_rutas.py` falla si no. Las rutas públicas están listadas en esa prueba.
- La decisión de acceso vive solo en `app/familia/autorizacion.py` (`authorize`); la matriz está en `tests/test_autorizacion.py`.
- El historial se registra solo (`app/auditoria.py`, evento `before_flush`) para los modelos en `AUDITADOS`; los cambios deben hacerse con el ORM (no `insert()`/`delete()` de Core) para quedar registrados. Las lecturas de datos de salud llaman `registrar_acceso` antes de responder.
- `audit_event` tiene un trigger que impide UPDATE, DELETE y TRUNCATE; el fixture `db` de las pruebas lo salta con `session_replication_role = replica`.
- Nunca registrar mensajes de excepciones ni datos de integrantes: `app/registro.py` filtra los logs y el middleware de `app/main.py` responde 500 sin detalle. En migraciones, nombrar restricciones con `op.f("...")` para que no se duplique el prefijo de la convención.
