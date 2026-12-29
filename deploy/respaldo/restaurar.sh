#!/usr/bin/env bash
# Restaura el último respaldo en un equipo limpio y compara los conteos con los del respaldo.
# Uso: restaurar.sh [id-de-snapshot]   (por defecto el último). Ver docs/restauracion.md.
set -euo pipefail

aqui="$(cd "$(dirname "$0")" && pwd)"
deploy="$(dirname "$aqui")"
# shellcheck disable=SC1091
source "${RESPALDO_ENV:-$aqui/respaldo.env}"
RESTIC_IMAGEN="${RESTIC_IMAGEN:-restic/restic:0.17.3}"
TEMPORAL="${TEMPORAL:-/var/tmp/salud-familiar-restauracion}"
SNAPSHOT="${1:-latest}"
compose=(docker compose -f "$deploy/docker-compose.yml")

ruta() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else echo "$1"; fi; }
es_local() { [[ "$1" == /* || "$1" =~ ^[A-Za-z]:[\/] ]]; }
log() { echo "$(date '+%F %T') $*"; }

restic() {
  local docker=(run --rm -v "$(ruta "$RESTIC_PASSWORD_FILE"):/run/restic.pass:ro" -e RESTIC_PASSWORD_FILE=/run/restic.pass)
  if es_local "$RESTIC_REPOSITORY"; then
    docker+=(-v "$(ruta "$RESTIC_REPOSITORY"):/repo" -e RESTIC_REPOSITORY=/repo)
  else
    docker+=(-e RESTIC_REPOSITORY="$RESTIC_REPOSITORY")
    [[ -n "${RESTIC_ENV_EXTERNO:-}" ]] && docker+=(--env-file "$RESTIC_ENV_EXTERNO")
  fi
  while [[ "$1" != "--" ]]; do docker+=("$1" "$2"); shift 2; done
  shift
  MSYS_NO_PATHCONV=1 docker "${docker[@]}" "$RESTIC_IMAGEN" "$@"
}

umask 077
rm -rf "$TEMPORAL" && mkdir -p "$TEMPORAL"
trap 'rm -rf "$TEMPORAL"' EXIT

log "1/5 Iniciando PostgreSQL"
"${compose[@]}" up -d --wait db
tablas=$("${compose[@]}" exec -T db psql -U salud -d salud -tAc \
  "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'")
if [[ "$tablas" != "0" ]]; then
  echo "La base ya tiene $tablas tablas. Restaura solo sobre una instalación nueva (ver docs/restauracion.md)." >&2
  exit 1
fi

log "2/5 Recuperando el volcado ($SNAPSHOT)"
restic -v "$(ruta "$TEMPORAL"):/destino" -- restore "$SNAPSHOT" --tag postgres --target /destino
volcado="$TEMPORAL/volcado"

log "3/5 Cargando la base de datos"
"${compose[@]}" exec -T db pg_restore -U salud -d salud --no-owner --exit-on-error < "$volcado/salud.dump"
# Se cuenta antes de iniciar la app: el worker borra sesiones vencidas apenas arranca.
"${compose[@]}" exec -T db psql -U salud -d salud -tAF " " -c "$(sed -n 's/^SQL_CONTEOS="\(.*\)"$/\1/p' "$aqui/respaldar.sh")" \
  > "$TEMPORAL/conteos-restaurados.txt"

if [[ -n "${DOCUMENTOS:-}" ]]; then
  log "4/5 Recuperando documentos en $DOCUMENTOS"
  mkdir -p "$DOCUMENTOS"
  restic -v "$(ruta "$DOCUMENTOS"):/documentos" -- restore latest --tag documentos --target / \
    || log "No hay snapshot de documentos; se omite"
else
  log "4/5 Sin carpeta de documentos configurada; se omite"
fi
if [[ -n "${CLAVES:-}" ]]; then
  log "4/5 Recuperando las claves en $CLAVES"
  mkdir -p "$CLAVES"
  restic -v "$(ruta "$CLAVES"):/claves" -- restore latest --tag claves --target / || log "No hay snapshot de claves; se omite"
  # Sin la clave de documentos los archivos restaurados no se pueden abrir.
  if [[ -f "$CLAVES/documentos/documentos_clave.txt" && ! -f "$deploy/secrets/documentos_clave.txt" ]]; then
    install -m 644 "$CLAVES/documentos/documentos_clave.txt" "$deploy/secrets/documentos_clave.txt"
  fi
fi
if [[ -n "${DOCUMENTOS:-}" && -d "$DOCUMENTOS" ]]; then
  chown -R 10001:10001 "$DOCUMENTOS" 2>/dev/null || true
fi

log "5/5 Iniciando la API y comparando conteos"
"${compose[@]}" up -d --build --wait
documentos=0
[[ -n "${DOCUMENTOS:-}" && -d "$DOCUMENTOS" ]] && documentos=$(find "$DOCUMENTOS" -type f | wc -l)
echo "documentos $documentos" >> "$TEMPORAL/conteos-restaurados.txt"

if diff <(tr -d '\r' < "$volcado/conteos.txt") <(tr -d '\r' < "$TEMPORAL/conteos-restaurados.txt"); then
  log "Restauración correcta: integrantes, registros y documentos coinciden con el respaldo."
  column -t "$TEMPORAL/conteos-restaurados.txt" 2>/dev/null || cat "$TEMPORAL/conteos-restaurados.txt"
  "${compose[@]}" exec -T api python -m app.cli verificar-documentos
else
  echo "Los conteos NO coinciden con el respaldo (arriba las diferencias: < respaldo, > restaurado)." >&2
  exit 1
fi
