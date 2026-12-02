# Atajos del proyecto. `make help` lista los objetivos.
# Las etapas del pipeline (test, build, promote, smoke) se implementan como scripts en
# scripts/ para que GitHub Actions ejecute exactamente lo mismo que se corre en local.

export AMBIENTE ?= dev
DATASET ?= $(CURDIR)/../insurance.csv

# Valores locales por defecto (bucket RustFS). En la nube se sobrescriben por entorno.
export S3_BUCKET ?= seguro-costo
export S3_ENDPOINT_URL ?= http://localhost:9100
export AWS_ACCESS_KEY_ID ?= seguroadmin
export AWS_SECRET_ACCESS_KEY ?= seguro-local-123
export AWS_DEFAULT_REGION ?= us-east-1
AWS := docker compose run --rm --no-deps --entrypoint aws bucket-init --endpoint-url http://bucket:9000

.DEFAULT_GOAL := help
.PHONY: help bucket-up bucket-down bucket-ls bucket-reset \
        entrenar test build promote smoke pipeline app-down

help: ## Muestra esta ayuda
	@awk 'BEGIN {FS = ":.*## "; printf "Uso: make <objetivo> [AMBIENTE=dev|prod]\n\n"} \
	     /^[a-zA-Z_-]+:.*## / {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# --- Bucket local (fase A0) ---
bucket-up: ## Levanta el bucket local (RustFS) y crea el bucket del proyecto
	docker compose up -d bucket
	docker compose run --rm bucket-init
	@echo "Consola web: http://localhost:9101/rustfs/console/ (usuario y clave: AWS_ACCESS_KEY_ID y AWS_SECRET_ACCESS_KEY de .env.example)"

bucket-down: ## Detiene el bucket local (conserva los datos)
	docker compose down

bucket-ls: ## Lista el contenido del bucket local
	$(AWS) s3 ls --recursive s3://$(S3_BUCKET)

bucket-reset: ## Borra el bucket local y sus datos (pide confirmación)
	@read -p "Se borran todos los datos del bucket local. ¿Continuar? [s/N] " r; [ "$$r" = "s" ]
	docker compose down -v

# --- Modelo (fuera del pipeline: publica versiones nuevas en el bucket) ---
entrenar: ## [A1] Prepara datos, entrena v1/v2/v3-mala, exporta a ONNX y publica en el bucket (DATASET=ruta)
	@test -f "$(DATASET)" || { echo "No existe el dataset: $(DATASET) (ver entrenamiento/README.md)"; exit 1; }
	cd entrenamiento && uv sync --locked && \
	  uv run python preparar_datos.py --csv "$(DATASET)" --salida artefactos && \
	  uv run python entrenar.py --datos artefactos && \
	  uv run python publicar.py --datos artefactos

# --- Etapas del pipeline: scripts/ (las mismas que ejecutará GitHub Actions) ---
test: ## Etapa test: baja modelo y datos de prueba del bucket; lint, tipos y pruebas
	scripts/etapa_test.sh

build: ## Etapa build: baja el ONNX del bucket y construye las imágenes api y ui
	scripts/etapa_build.sh

promote: ## Etapa promote: despliega api (8000) y ui (8501) con las imágenes nuevas
	scripts/etapa_promote.sh

smoke: ## Prueba de humo: versión desplegada, predicción y línea en el TXT
	python3 scripts/prueba_humo.py --api http://localhost:8000 --ui http://localhost:8501

pipeline: ## Pipeline completo: test, build, promote y smoke (se detiene en la primera falla)
	$(MAKE) --no-print-directory test
	$(MAKE) --no-print-directory build
	$(MAKE) --no-print-directory promote
	$(MAKE) --no-print-directory smoke

app-down: ## Detiene api y ui (el bucket sigue arriba)
	docker compose stop api ui
