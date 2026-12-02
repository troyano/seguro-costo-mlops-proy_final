# seguro-costo-mlops-proy_final

Sistema de **despliegue automático** de un modelo de machine learning en formato **ONNX**. Cada vez que cambia el modelo (o el código) en las ramas `dev` o `prod`, un pipeline de CI/CD lo prueba, construye un contenedor con el modelo nuevo y actualiza el endpoint de ese ambiente. Cada predicción queda registrada en un archivo de texto en un bucket, para monitoreo posterior.

Proyecto final de MLOps (Maestría en Inteligencia Artificial Aplicada, Universidad Icesi, 2026-II).

> **Estado:** en construcción. Por ahora el sistema corre en local; luego se conecta con GitHub Actions y, al final, con la nube. El avance está en [docs/AVANCES.md](docs/AVANCES.md).

## El modelo

Estima el **costo médico anual** de un asegurado (USD) a partir de su edad, sexo, índice de masa corporal, número de hijos, si fuma y su región. Sirve de apoyo para tarificar un seguro de salud.

| Versión | Papel | MAE (USD) | R² |
|---|---|---|---|
| `v1` | Modelo en producción | 2.408 | 0,905 |
| `v2` | Modelo nuevo a desplegar | 2.276 | 0,908 |
| `v3-mala` | Modelo defectuoso: la compuerta de calidad lo bloquea | 9.546 | 0,135 |

- Regresión lineal de scikit-learn exportada a **ONNX** con `skl2onnx`. El preprocesamiento (escalado y codificación) va dentro del ONNX y el servicio lo ejecuta con `onnxruntime`, sin scikit-learn.
- **Los archivos `.onnx` no están en el repositorio:** viven en un bucket y [config/modelo.env](config/modelo.env) indica cuál usa cada ambiente.
- Compuerta de calidad: [config/umbrales.yaml](config/umbrales.yaml) (MAE ≤ 2.600 y R² ≥ 0,88 sobre datos de prueba que también viven en el bucket).

## Estructura

| Ruta | Contenido |
|---|---|
| [`api/`](api/) | Servicio FastAPI que carga el modelo ONNX y registra cada predicción |
| [`app/`](app/) | Interfaz web en Streamlit para el usuario final |
| [`config/`](config/) | Referencia al modelo de cada ambiente y umbrales de calidad |
| [`entrenamiento/`](entrenamiento/) | Entrena, exporta a ONNX y publica cada versión en el bucket (no corre en el pipeline) |
| [`scripts/`](scripts/) | Etapas del pipeline como scripts: los usan `make` en local y GitHub Actions |
| [`infra/`](infra/) | Definiciones de la infraestructura en la nube |
| [`docs/`](docs/) | Documentación y registro de avances |
| [`docs/arquitectura.md`](docs/arquitectura.md) | Arquitectura local y en la nube, con diagramas |
| [`docs/infraestructura-azure.md`](docs/infraestructura-azure.md) | Recursos, permisos y secretos de Azure (nube elegida) |
| `docker-compose.yml` | Entorno local (un solo ambiente, `dev`): bucket compatible con S3 y, más adelante, los contenedores `api` y `ui` |
| `Makefile` | Atajos (`make help`) |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Flujo de ramas y convención de commits |

## Ejecución local

Requisitos: Docker con Compose, `make`, `python3` y [uv](https://docs.astral.sh/uv/). En local hay un solo ambiente (`dev`).

```bash
make bucket-up   # 1. levanta el bucket local (RustFS, compatible con S3) y crea el bucket
make entrenar    # 2. publica v1, v2, v3-mala y los datos de prueba en el bucket (una vez; ver entrenamiento/README.md)
make pipeline    # 3. test -> build -> promote -> smoke con el modelo de config/modelo.env
```

| Servicio | Dirección |
|---|---|
| Interfaz (Streamlit) | http://localhost:8501 |
| API (FastAPI) y Swagger | http://localhost:8000/docs |
| Bucket: API S3 | `http://localhost:9100` |
| Bucket: consola web | http://localhost:9101/rustfs/console/ (credenciales en [.env.example](.env.example)) |

Para desplegar otro modelo, cambia `MODELO_VERSION` y `MODELO_CLAVE` en [config/modelo.env](config/modelo.env) y vuelve a correr `make pipeline`. Si el modelo no cumple los umbrales (por ejemplo `v3-mala`), el pipeline se detiene en `test` y el ambiente sigue con la versión anterior. Detalle de cada etapa en [scripts/README.md](scripts/README.md). `make help` lista todos los objetivos.

## Ramas

| Rama | Papel |
|---|---|
| `prod` | Producción. Rama principal, protegida: solo recibe cambios por pull request |
| `dev` | Desarrollo. Recibe las ramas de feature por pull request |

Cada rama tiene su propio endpoint. Los cambios entran a `dev` por pull request y pasan a `prod` con un pull request `dev → prod`. Detalles en [CONTRIBUTING.md](CONTRIBUTING.md).

## Datos y créditos

- **Dataset:** [Medical Cost Personal Datasets](https://www.kaggle.com/datasets/mirichoi0218/insurance), Miri Choi (Kaggle), bajo la licencia **Open Database License (ODbL)** para la base de datos y **Database Contents License (DbCL)** para sus contenidos. Proviene del libro *Machine Learning with R* de Brett Lantz.
- **Enfoque del modelo:** inspirado en el proyecto [RiskGuard](https://github.com/faamahardika/RiskGuard). El entrenamiento se reimplementó en este repositorio; no se reutiliza su código ni sus artefactos.

## Autores

- Eduar Troyano Velásquez
- Alexander Amador
