#!/usr/bin/env bash
# Etapa BUILD del pipeline: descarga del bucket el ONNX del ambiente y construye las
# imágenes de la API (con el modelo dentro) y de la interfaz.
#   Etiquetas: seguro-api:<AMBIENTE> y seguro-api:<MODELO_VERSION>-<commit>
#              seguro-ui:<AMBIENTE>  y seguro-ui:<commit>
set -euo pipefail
cd "$(dirname "$0")/.."

AMBIENTE="${AMBIENTE:-dev}"
# shellcheck disable=SC1091
source config/modelo.env
COMMIT="$(git rev-parse --short HEAD 2>/dev/null || echo local)"

echo "== [build] Descarga del modelo ${MODELO_VERSION} desde el bucket"
uv run --quiet --project api python scripts/descargar_artefactos.py --solo-modelo

echo "== [build] Imagen de la API (modelo ${MODELO_VERSION})"
docker build --quiet \
  --build-arg MODELO_VERSION="${MODELO_VERSION}" \
  -t "seguro-api:${AMBIENTE}" \
  -t "seguro-api:${MODELO_VERSION}-${COMMIT}" \
  api

echo "== [build] Imagen de la interfaz"
docker build --quiet -t "seguro-ui:${AMBIENTE}" -t "seguro-ui:${COMMIT}" app

for imagen in "seguro-api:${AMBIENTE}" "seguro-api:${MODELO_VERSION}-${COMMIT}" "seguro-ui:${AMBIENTE}"; do
  docker image ls "${imagen}" --format '  {{.Repository}}:{{.Tag}}  {{.Size}}'
done
echo "== [build] OK"
