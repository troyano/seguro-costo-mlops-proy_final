#!/usr/bin/env bash
# Etapa PROMOTE del pipeline (local): reemplaza los contenedores api y ui del ambiente
# por los de las imágenes recién construidas y espera a que estén sanos.
# En la nube, este paso se reemplaza por la actualización del servicio del proveedor.
set -euo pipefail
cd "$(dirname "$0")/.."

export AMBIENTE="${AMBIENTE:-dev}"

echo "== [promote] Despliegue de api y ui (ambiente ${AMBIENTE})"
docker compose up -d --no-build --force-recreate --wait --wait-timeout 90 api ui
docker compose ps api ui --format '  {{.Service}}: {{.Status}}'
echo "== [promote] OK"
