# scripts

Cada etapa del pipeline es un script. `make` los ejecuta en local y GitHub Actions ejecutará **los mismos**, así el pipeline se prueba en el equipo antes de subirlo.

| Script | Etapa | `make` | Qué hace |
|---|---|---|---|
| `descargar_artefactos.py` | test, build | — | Lee `config/modelo.env` y baja del bucket el `.onnx` (a `api/modelo/modelo.onnx`) y, salvo con `--solo-modelo`, los datos de prueba (a `artefactos/prueba.csv`). Ninguno de los dos está en el repositorio |
| `etapa_test.sh` | test | `make test` | Descarga los artefactos y corre Ruff, mypy y pytest de la API y de la interfaz. Las dos pruebas obligatorias del modelo (responde con entradas definidas y MAE/R² dentro de `config/umbrales.yaml`) se ejecutan con `REQUIERE_ARTEFACTOS=1`: sin modelo o sin datos, fallan |
| `etapa_build.sh` | build | `make build` | Descarga el ONNX y construye `seguro-api:<ambiente>` (con el modelo dentro y `MODELO_VERSION`) y `seguro-ui:<ambiente>`. Las etiquetan también con la versión del modelo y el commit |
| `etapa_promote.sh` | promote | `make promote` | Reemplaza los contenedores `api` y `ui` por los de las imágenes nuevas y espera a que estén sanos. En la nube, este paso es la actualización del servicio del proveedor |
| `prueba_humo.py` | smoke | `make smoke` | Verifica que `/health` reporte la versión de `config/modelo.env`, que `/predecir` responda, que la predicción quede en el TXT del bucket y que la interfaz responda |

`make pipeline` ejecuta las cuatro etapas en orden y **se detiene en la primera falla**: si el modelo no pasa la compuerta de calidad, no se construye ni se despliega nada.

## Requisitos

- Bucket local levantado y con los modelos publicados: `make bucket-up` y `make entrenar` (una sola vez).
- Docker con Compose, [uv](https://docs.astral.sh/uv/) y `python3`.
- Variables del bucket (`S3_ENDPOINT_URL`, `AWS_*`): el `Makefile` trae los valores locales por defecto.
