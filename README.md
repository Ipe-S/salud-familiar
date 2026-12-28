# Salud Familiar

Aplicación autoalojada para coordinar la salud de una familia en Chile: controles, terapias, exámenes, procedimientos y retiro de medicamentos.

Este repositorio parte solo con las especificaciones OpenSpec. El código se genera al aplicar cada cambio.

## Orden de trabajo

| Orden | Cambio | Resultado |
| --- | --- | --- |
| 1 | `fundacion-familiar` | Servidor, familia, permisos, sesiones y respaldos |
| 2 | `atenciones-y-medicamentos` | Agenda, medicamentos, retiros y avisos |
| 3 | `documentos-y-derechos` | Documentos, ficha de emergencia, GES y exportación |

La arquitectura está en `openspec/changes/fundacion-familiar/design.md`.

## Cómo empezar

Requiere Node.js 20.19 o superior.

```bash
npm install -g @fission-ai/openspec@latest
git init
openspec init --tools claude --language es
openspec validate --all --strict
openspec view
```

Si usas otro asistente, cambia `claude` por el tuyo (`cursor`, `codex`, `github-copilot`, etc.).

Luego pide a tu asistente que aplique `fundacion-familiar`. Al terminar y probar un cambio:

```bash
openspec archive fundacion-familiar
```

Esto pasa sus requisitos a `openspec/specs/`, que queda como la descripción oficial del sistema. Archiva cada cambio antes de empezar el siguiente.

## Reglas que no se negocian

- Nada se expone a internet; el acceso es por Tailscale.
- Los avisos externos no llevan datos de salud.
- La app no recomienda dosis ni interpreta síntomas o resultados.
- No se cargan datos reales hasta haber restaurado un respaldo con éxito.

## Estructura

| Carpeta | Contenido |
| --- | --- |
| `server/` | API y worker (Python, FastAPI). Ver `server/README.md` |
| `android/` | Aplicación (Kotlin, Compose). Ver `android/README.md` |
| `deploy/` | Docker Compose y publicación con Tailscale. Ver `deploy/README.md` |
| `scripts/` | Pruebas en contenedores |

## Pruebas

Solo requieren Docker. Desde Git Bash o el servidor:

```bash
scripts/pruebas.sh            # servidor y Android
scripts/pruebas.sh servidor
```

Para que cada commit ejecute las pruebas y se detenga si alguna falla, activa el hook una vez en cada clon:

```bash
git config core.hooksPath .githooks
```

El hook siempre prueba el servidor, y prueba Android solo si el commit incluye cambios en `android/`. Al subir el repositorio a GitHub, `.github/workflows/pruebas.yml` repite las pruebas en cada push.
