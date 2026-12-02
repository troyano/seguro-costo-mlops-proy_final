#!/usr/bin/env bash
# Etapa TEST del pipeline: descarga el modelo y los datos de prueba del bucket y corre
# la calidad de código y las pruebas de la API y de la interfaz.
# Las pruebas obligatorias del modelo (responde con entradas definidas y métrica dentro
# del umbral) se ejecutan con REQUIERE_ARTEFACTOS=1: si falta el modelo o los datos, FALLAN.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== [test] Descarga de artefactos desde el bucket"
uv run --quiet --project api python scripts/descargar_artefactos.py

echo "== [test] API: lint, tipos y pruebas"
(
  cd api
  uv sync --quiet --locked
  uv run ruff check .
  uv run ruff format --check .
  uv run mypy src tests
  REQUIERE_ARTEFACTOS=1 \
  MODELO_PATH="$PWD/modelo/modelo.onnx" \
  DATOS_PRUEBA_PATH="$PWD/../artefactos/prueba.csv" \
  UMBRALES_PATH="$PWD/../config/umbrales.yaml" \
    uv run pytest -p no:cacheprovider
)

echo "== [test] Interfaz: lint, tipos y pruebas"
(
  cd app
  uv sync --quiet --locked
  uv run ruff check .
  uv run ruff format --check .
  uv run mypy src tests
  uv run pytest -p no:cacheprovider
)

echo "== [test] OK"
