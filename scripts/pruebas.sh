#!/usr/bin/env bash
# Ejecuta las pruebas en contenedores. Uso: scripts/pruebas.sh [servidor|android|todo]
set -uo pipefail

raiz="$(cd "$(dirname "$0")/.." && pwd)"

ruta_docker() {
  if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else echo "$1"; fi
}

servidor() {
  echo "== Pruebas del servidor"
  local compose=(docker compose -f "$raiz/server/docker-compose.test.yml")
  "${compose[@]}" up --build --quiet-pull --attach tests --abort-on-container-exit --exit-code-from tests
  local estado=$?
  "${compose[@]}" down -v --remove-orphans >/dev/null 2>&1
  return $estado
}

android() {
  echo "== Pruebas de Android"
  docker build -q -t salud-familiar-android-build "$raiz/android/docker" >/dev/null || return 1
  MSYS_NO_PATHCONV=1 docker run --rm \
    -v "$(ruta_docker "$raiz/android"):/proyecto" \
    -v salud-familiar-gradle:/root/.gradle \
    salud-familiar-android-build sh ./gradlew --no-daemon -q testDebugUnitTest assembleDebug
}

case "${1:-todo}" in
  servidor) servidor ;;
  android) android ;;
  todo) servidor && android ;;
  *) echo "Uso: $0 [servidor|android|todo]" >&2; exit 2 ;;
esac
