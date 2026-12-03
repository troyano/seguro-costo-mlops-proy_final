# seguro-costo-mlops-proy_final

Sistema de **despliegue automático** de un modelo de machine learning en formato **ONNX**. Cada vez que cambia el modelo (o el código) en las ramas `dev` o `prod`, un pipeline de CI/CD lo prueba, construye un contenedor con el modelo nuevo y actualiza el endpoint de ese ambiente. Cada predicción queda registrada en un archivo de texto en un bucket, para monitoreo posterior.

Proyecto final de MLOps (Maestría en Inteligencia Artificial Aplicada, Universidad Icesi, 2026-II).

## Endpoints

La solución corre en **Azure Container Apps** (Brazil South). Cada rama tiene su propio par de servicios:

| Rama | Interfaz (Streamlit) | API (FastAPI, Swagger en `/docs`) |
|---|---|---|
| `dev` | https://ca-seguro-ui-dev.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io | https://ca-seguro-api-dev.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io/docs |
| `prod` | https://ca-seguro-ui-prod.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io | https://ca-seguro-api-prod.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io/docs |

Los servicios escalan a cero cuando no hay tráfico: la primera petición después de un rato tarda unos segundos. `GET /health` muestra el ambiente y la versión del modelo desplegada.

## Cómo funciona

```mermaid
flowchart LR
    PR["PR fusionado o push<br/>a dev o prod"] --> T["test<br/>baja el ONNX y prueba.csv del blob<br/>pruebas del modelo y del código"]
    T -- "pasa" --> B["build/promote<br/>imagen con el ONNX, push a GHCR<br/>y actualización de la Container App de la rama"]
    B --> S["smoke<br/>versión, predicción, línea en el TXT<br/>e interfaz"]
    T -- "falla" --> X["se detiene:<br/>el endpoint sigue con el modelo anterior"]
```

1. **Cambiar de modelo es cambiar una línea.** [config/modelo.env](config/modelo.env) dice qué ONNX usa la rama (`MODELO_VERSION` y `MODELO_CLAVE`). El archivo `.onnx` está en el blob, no en el repositorio.
2. **`test`** descarga ese modelo y los datos de prueba, y corre las pruebas. Si el modelo no cumple los umbrales de [config/umbrales.yaml](config/umbrales.yaml), el pipeline se detiene y no se despliega nada.
3. **`build/promote`** construye la imagen de la API con el modelo dentro, la publica en GHCR y actualiza las Container Apps de la rama (`dev` o `prod`).
4. **`smoke`** verifica el endpoint desplegado: versión correcta, predicción y línea nueva en `predicciones_<rama>.txt`.
5. Cada predicción agrega una línea JSON al TXT de su rama en el blob (`predicciones/predicciones_dev.txt` o `predicciones/predicciones_prod.txt`).

Detalle de la arquitectura en [docs/arquitectura.md](docs/arquitectura.md) y de los recursos en [docs/infraestructura-azure.md](docs/infraestructura-azure.md).

### Pipeline ([.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml))

| Evento | Qué corre |
|---|---|
| push a `dev` o `prod` | `test` → `build/promote` → `smoke`, y despliegue en el endpoint de esa rama |
| pull request hacia `dev` o `prod` | Solo `test`: el modelo se valida antes de entrar a la rama |
| Ejecución manual (`workflow_dispatch`) | El pipeline completo sobre `dev` o `prod` |
| push que solo cambia documentación (`**.md`, `docs/**`) | No corre: no hay nada que desplegar |

Los jobs ejecutan los mismos scripts de [scripts/](scripts/) que `make` en local. GitHub Actions entra a Azure por OIDC, sin claves guardadas.

### Desplegar un modelo nuevo

1. Entrenar y publicar la versión en el blob (`entrenamiento/`, fuera del pipeline).
2. En una rama de feature, cambiar `MODELO_VERSION` y `MODELO_CLAVE` en `config/modelo.env`.
3. PR hacia `dev`: corre `test`. Al fusionarlo, se despliega en `dev`.
4. PR `dev → prod`: al fusionarlo, se despliega en `prod`.

Así se probó: `v3-mala` quedó bloqueada en `test` (PR #12) y `v2` se desplegó en `dev` sin tocar código (PR #13).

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
| [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) | Pipeline de CI/CD: `test`, `build/promote` y `smoke` |
| [`infra/`](infra/) | Notas de la infraestructura en la nube (Azure) |
| [`docs/`](docs/) | Documentación y registro de avances |
| [`docs/arquitectura.md`](docs/arquitectura.md) | Arquitectura local y en la nube, con diagramas |
| [`docs/infraestructura-azure.md`](docs/infraestructura-azure.md) | Recursos, permisos y secretos de Azure (nube elegida) |
| `docker-compose.yml` | Entorno local (un solo ambiente, `dev`): bucket compatible con S3 y los contenedores `api` y `ui` |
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

## Requisitos del proyecto

| Requisito | Dónde se cumple |
|---|---|
| Repositorio en GitHub con CI/CD en GitHub Actions | [.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml) |
| Ramas `dev` y `prod`, cada una con su endpoint | Sección [Endpoints](#endpoints): Container Apps `ca-seguro-*-dev` y `ca-seguro-*-prod` |
| Etapas `test` y `build/promote` (más las que hagan falta) | Jobs `test`, `build/promote` y `smoke` |
| El pipeline corre en cada push a `dev` o `prod` | `on.push.branches: [dev, prod]` (se omiten los cambios solo de documentación) |
| Cada predicción agrega una línea a `predicciones_dev.txt` o `predicciones_prod.txt` en un bucket | *Append blobs* en `predicciones/` del contenedor `seguro-costo` (Azure Blob Storage). Se consultan con `GET /predicciones` |
| El `.onnx` no está en el repositorio, solo una referencia | [config/modelo.env](config/modelo.env) y [.gitignore](.gitignore). Lo descarga [scripts/descargar_artefactos.py](scripts/descargar_artefactos.py) |
| Datos de prueba desde un bucket, no en el repositorio | `datos-prueba/v1/prueba.csv` en el blob, descargado en `test` |
| Prueba: el modelo responde con entradas definidas | `test_modelo_responde_con_entradas_definidas` en [api/tests/test_modelo.py](api/tests/test_modelo.py) |
| Prueba: la métrica no cambia significativamente | `test_metrica_dentro_del_umbral` (MAE ≤ 2.600 y R² ≥ 0,88) en [api/tests/test_modelo.py](api/tests/test_modelo.py) |
| `Dockerfile` con una aplicación para predecir | [api/Dockerfile](api/Dockerfile) (FastAPI, con el ONNX dentro) y [app/Dockerfile](app/Dockerfile) (Streamlit) |
| `build/promote` obtiene el ONNX del bucket y actualiza el endpoint | [scripts/etapa_build.sh](scripts/etapa_build.sh) y `az containerapp update` en el workflow |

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
