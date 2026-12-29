#!/usr/bin/env bash
# Respaldo cifrado con restic: volcado de PostgreSQL, documentos, retención 7/4/12, verificación y copia externa.
# Uso: respaldar.sh [respaldar|iniciar]   Configuración: respaldo.env junto a este script (ver respaldo.env.ejemplo).
set -uo pipefail

aqui="$(cd "$(dirname "$0")" && pwd)"
deploy="$(dirname "$aqui")"
# shellcheck disable=SC1091
source "${RESPALDO_ENV:-$aqui/respaldo.env}"

: "${RESTIC_REPOSITORY:?Falta RESTIC_REPOSITORY}"
: "${RESTIC_PASSWORD_FILE:?Falta RESTIC_PASSWORD_FILE}"
RESTIC_IMAGEN="${RESTIC_IMAGEN:-restic/restic:0.17.3}"
TEMPORAL="${TEMPORAL:-/var/tmp/salud-familiar-respaldo}"
RETENCION=(--keep-daily 7 --keep-weekly 4 --keep-monthly 12)

ruta() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else echo "$1"; fi; }
es_local() { [[ "$1" == /* || "$1" =~ ^[A-Za-z]:[\/] ]]; }
log() { echo "$(date '+%F %T') $*"; }

# restic <repositorio> [-v origen:destino ...] -- <argumentos de restic>
restic() {
  local repo="$1"; shift
  local docker=(run --rm -i --hostname salud-familiar -v salud-familiar-restic-cache:/root/.cache/restic
    -v "$(ruta "$RESTIC_PASSWORD_FILE"):/run/restic.pass:ro" -e RESTIC_PASSWORD_FILE=/run/restic.pass)
  if es_local "$repo"; then
    docker+=(-v "$(ruta "$repo"):/repo" -e RESTIC_REPOSITORY=/repo)
  else
    docker+=(-e RESTIC_REPOSITORY="$repo")
    [[ -n "${RESTIC_ENV_EXTERNO:-}" ]] && docker+=(--env-file "$RESTIC_ENV_EXTERNO")
  fi
  while [[ "$1" != "--" ]]; do docker+=("$1" "$2"); shift 2; done
  shift
  MSYS_NO_PATHCONV=1 docker "${docker[@]}" "$RESTIC_IMAGEN" "$@"
}

informar() {
  docker compose -f "$deploy/docker-compose.yml" exec -T api python -m app.cli registrar-respaldo "$@" \
    || log "No se pudo registrar el resultado en la app: $*"
}

# Cantidad de filas por tabla: permite comprobar una restauración sin guardar datos personales aparte.
SQL_CONTEOS="SELECT table_name, (xpath('/row/c/text()', query_to_xml(format('SELECT count(*) AS c FROM %I', table_name), false, true, '')))[1]::text FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE' AND table_name <> 'alembic_version' ORDER BY 1"

contar_documentos() { if [[ -n "${DOCUMENTOS:-}" && -d "$DOCUMENTOS" ]]; then find "$DOCUMENTOS" -type f | wc -l; else echo 0; fi; }

bytes_agregados() { sed -n 's/.*"message_type":"summary".*"data_added":\([0-9]*\).*/\1/p' | tail -1; }

respaldo_local() {
  local total=0 agregado
  umask 077
  mkdir -p "$TEMPORAL"
  trap 'rm -rf "$TEMPORAL"' RETURN
  log "Volcado de PostgreSQL"
  docker compose -f "$deploy/docker-compose.yml" exec -T db pg_dump -U salud -d salud -Fc > "$TEMPORAL/salud.dump" \
    || { informar --destino local --estado fallo --error volcado; return 1; }
  docker compose -f "$deploy/docker-compose.yml" exec -T db psql -U salud -d salud -tAF " " -c "$SQL_CONTEOS" > "$TEMPORAL/conteos.txt" \
    || { informar --destino local --estado fallo --error volcado; return 1; }
  echo "documentos $(contar_documentos)" >> "$TEMPORAL/conteos.txt"
  log "Respaldo del volcado"
  agregado=$(restic "$RESTIC_REPOSITORY" -v "$(ruta "$TEMPORAL"):/volcado:ro" -- backup --json --tag postgres /volcado | bytes_agregados) \
    || { informar --destino local --estado fallo --error destino_no_disponible; return 1; }
  total=$((total + ${agregado:-0}))
  if [[ -n "${DOCUMENTOS:-}" && -d "$DOCUMENTOS" ]]; then
    log "Respaldo de documentos"
    agregado=$(restic "$RESTIC_REPOSITORY" -v "$(ruta "$DOCUMENTOS"):/documentos:ro" -- backup --json --tag documentos /documentos | bytes_agregados) \
      || { informar --destino local --estado fallo --error documentos; return 1; }
    total=$((total + ${agregado:-0}))
  fi
  if [[ -n "${CLAVES:-}" && -d "$CLAVES" ]]; then
    log "Respaldo de claves (firma de la app)"
    agregado=$(restic "$RESTIC_REPOSITORY" -v "$(ruta "$CLAVES"):/claves:ro" -- backup --json --tag claves /claves | bytes_agregados) \
      || { informar --destino local --estado fallo --error claves; return 1; }
    total=$((total + ${agregado:-0}))
  fi
  log "Retención 7 diarios, 4 semanales y 12 mensuales"
  restic "$RESTIC_REPOSITORY" -- forget "${RETENCION[@]}" --group-by host,tags --prune --quiet \
    || { informar --destino local --estado fallo --error retencion; return 1; }
  log "Verificación de integridad"
  if restic "$RESTIC_REPOSITORY" -- check --read-data-subset=5%; then
    informar --destino local --estado ok --tamano "$total" --verificacion ok
  else
    informar --destino local --estado ok --tamano "$total" --verificacion fallo
    return 1
  fi
}

copia_externa() {
  [[ -z "${RESTIC_REPOSITORY_EXTERNO:-}" ]] && { log "Sin destino externo configurado"; return 0; }
  local origen=(-v "$(ruta "$RESTIC_REPOSITORY"):/origen")
  log "Copia al destino externo"
  restic "$RESTIC_REPOSITORY_EXTERNO" "${origen[@]}" -- copy --from-repo /origen --from-password-file /run/restic.pass --quiet \
    || { informar --destino externo --estado fallo --error destino_no_disponible; return 1; }
  restic "$RESTIC_REPOSITORY_EXTERNO" -- forget "${RETENCION[@]}" --group-by host,tags --prune --quiet \
    || { informar --destino externo --estado fallo --error retencion; return 1; }
  if restic "$RESTIC_REPOSITORY_EXTERNO" -- check --read-data-subset=5%; then
    informar --destino externo --estado ok --verificacion ok
  else
    informar --destino externo --estado ok --verificacion fallo
    return 1
  fi
}

iniciar() {
  restic "$RESTIC_REPOSITORY" -- init
  if [[ -n "${RESTIC_REPOSITORY_EXTERNO:-}" ]]; then
    restic "$RESTIC_REPOSITORY_EXTERNO" -v "$(ruta "$RESTIC_REPOSITORY"):/origen" -- \
      init --copy-chunker-params --from-repo /origen --from-password-file /run/restic.pass
  fi
}

case "${1:-respaldar}" in
  iniciar) iniciar ;;
  respaldar)
    estado=0
    respaldo_local || estado=1
    copia_externa || estado=1
    log "Terminado con estado $estado"
    exit $estado
    ;;
  *) echo "Uso: $0 [respaldar|iniciar]" >&2; exit 2 ;;
esac
