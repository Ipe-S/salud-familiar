#!/usr/bin/env bash
# Exporta el contrato OpenAPI del servidor. Uso: scripts/exportar-openapi.sh [archivo]  (por defecto android/api/openapi.json)
set -euo pipefail

raiz="$(cd "$(dirname "$0")/.." && pwd)"
destino="${1:-$raiz/android/api/openapi.json}"
docker compose -f "$raiz/server/docker-compose.test.yml" build -q tests >/dev/null
docker compose -f "$raiz/server/docker-compose.test.yml" run --rm --no-deps -T tests \
  python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2, ensure_ascii=False))" \
  | tr -d '\r' > "$destino"
echo "Contrato exportado en $destino"
