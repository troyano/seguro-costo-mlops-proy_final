# seguro-costo-mlops-proy_final

[![ci-cd dev](https://github.com/troyano/seguro-costo-mlops-proy_final/actions/workflows/ci-cd.yml/badge.svg?branch=dev&event=push)](https://github.com/troyano/seguro-costo-mlops-proy_final/actions/workflows/ci-cd.yml?query=branch%3Adev)
[![ci-cd prod](https://github.com/troyano/seguro-costo-mlops-proy_final/actions/workflows/ci-cd.yml/badge.svg?branch=prod&event=push)](https://github.com/troyano/seguro-costo-mlops-proy_final/actions/workflows/ci-cd.yml?query=branch%3Aprod)

Sistema de **despliegue automático** de un modelo de machine learning en formato **ONNX**. Ya hay un modelo en producción; cuando llega uno nuevo a la rama `dev` o `prod`, un pipeline de CI/CD en GitHub Actions lo prueba, construye un contenedor con él y actualiza el endpoint de esa rama en la nube. Cada predicción queda registrada en un archivo de texto en un bucket, para monitoreo posterior.

Proyecto final de MLOps (Maestría en Inteligencia Artificial Aplicada, Universidad Icesi, 2026-II).

## La solución en una página

- **El problema.** Una aseguradora de salud necesita estimar el **costo médico anual** de un asegurado (USD) a partir de su edad, sexo, índice de masa corporal, número de hijos, si fuma y su región, como apoyo para tarificar. Las versiones nuevas del modelo deben llegar a los usuarios sin pasos manuales y sin arriesgar el servicio.
- **El modelo.** Regresión lineal de scikit-learn exportada a **ONNX**, con el preprocesamiento incluido. El servicio la ejecuta con `onnxruntime`, sin scikit-learn. Hay tres versiones: `v1` (en producción), `v2` (la nueva) y `v3-mala` (defectuosa a propósito).
- **El modelo y los datos de prueba no están en el repositorio.** Viven en un bucket (Azure Blob Storage). El repositorio solo guarda la referencia en [config/modelo.env](config/modelo.env): cambiar de modelo es cambiar dos líneas.
- **Una compuerta de calidad decide.** Antes de desplegar, el pipeline prueba el modelo contra datos de prueba: si no cumple MAE ≤ 2.600 USD y R² ≥ 0,88 ([config/umbrales.yaml](config/umbrales.yaml)), se detiene y el endpoint sigue con el modelo anterior.
- **Dos ramas, dos endpoints.** `dev` y `prod` tienen cada una su API (FastAPI) y su interfaz (Streamlit) en **Azure Container Apps**. Un push a la rama despliega solo en su endpoint.
- **Cada predicción deja rastro.** Una línea JSON en `predicciones_dev.txt` o `predicciones_prod.txt`, en el mismo bucket. Qué se monitorearía con ese registro está en [docs/monitoreo.md](docs/monitoreo.md).
- **Sin claves guardadas.** GitHub Actions entra a Azure por OIDC y las apps escriben en el bucket con una identidad administrada.
- **Probado de punta a punta:** `v3-mala` quedó bloqueada en `test` (PR #12), `v2` llegó a `dev` cambiando solo `config/modelo.env` (PR #13) y luego a `prod` con un PR `dev → prod` (PR #17).

## Endpoints

| Rama | Interfaz (Streamlit) | API (FastAPI, Swagger en `/docs`) |
|---|---|---|
| `dev` | https://ca-seguro-ui-dev.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io | https://ca-seguro-api-dev.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io/docs |
| `prod` | https://ca-seguro-ui-prod.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io | https://ca-seguro-api-prod.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io/docs |

En la API, `GET /health` muestra el ambiente y la versión del modelo desplegada, y `GET /predicciones?limite=10` las últimas líneas del TXT. Los servicios escalan a cero cuando no hay tráfico: la primera petición después de un rato tarda unos segundos.

## Diagrama general

```mermaid
flowchart LR
    subgraph ENT["1. Entrenamiento (fuera del pipeline)"]
        direction TB
        DS[("Dataset de Kaggle<br/>insurance.csv")]
        TR["entrenamiento/<br/>scikit-learn → ONNX<br/>v1, v2, v3-mala"]
        DS --> TR
    end

    subgraph GH["2. GitHub"]
        direction TB
        CFG["config/modelo.env<br/>versión y clave del modelo"]
        subgraph ACT["GitHub Actions: ci-cd.yml"]
            direction TB
            T["test<br/>pruebas del modelo<br/>MAE ≤ 2600 y R² ≥ 0,88"]
            B["build/promote<br/>imagen con el ONNX"]
            S["smoke<br/>verifica el endpoint"]
            T -- "pasa" --> B --> S
        end
        REG[("GHCR<br/>imágenes api y ui")]
        CFG -- "PR fusionado o push<br/>a dev o prod" --> T
        B -- "publica" --> REG
    end

    subgraph AZ["3. Azure (Brazil South)"]
        direction TB
        BLOB[("Blob Storage<br/>modelos/ · datos-prueba/<br/>predicciones/")]
        subgraph RAMA["Container Apps de la rama (dev o prod)"]
            direction LR
            UI["ui<br/>Streamlit"]
            API["api<br/>FastAPI + onnxruntime"]
            UI -- "POST /predecir" --> API
        end
    end

    USR(["Usuario"])

    TR -- "publica los .onnx<br/>y prueba.csv" --> BLOB
    T -- "baja el modelo<br/>y prueba.csv" --> BLOB
    B -- "baja el .onnx" --> BLOB
    REG -- "az containerapp update" --> RAMA
    S -. "health, predicción<br/>y línea en el TXT" .-> API
    USR -- "datos del asegurado" --> UI
    UI -- "costo estimado" --> USR
    API -- "agrega una línea a<br/>predicciones_rama.txt" --> BLOB

    classDef etapa fill:#eef4ff,stroke:#3b5b9a,color:#111
    classDef servicio fill:#e8f6ec,stroke:#2e7d4f,color:#111
    classDef dato fill:#f4f4f4,stroke:#777,color:#111
    classDef actor fill:#fff4d6,stroke:#b07d00,color:#111
    class TR,T,B,S etapa
    class UI,API servicio
    class DS,BLOB,REG,CFG dato
    class USR actor
```

**Cómo leer el diagrama.**
- **Las tres zonas** son el entrenamiento, que corre aparte y publica los modelos en el bucket; GitHub, donde vive el código y corre el pipeline; y Azure, donde están el bucket y los servicios.
- **Los colores:**
  - Azul: etapas de entrenamiento y de CI/CD.
  - Verde: los contenedores que atienden al usuario.
  - Gris: datos y artefactos.
  - Amarillo: el usuario.
- **Despliegue.** Un cambio en `config/modelo.env` (o en el código) que llega a `dev` o `prod` dispara `test` → `build/promote` → `smoke`. El ONNX siempre se descarga del bucket, nunca del repositorio. Si `test` falla, no se construye ni se despliega nada.
- **Uso.** El usuario llena el formulario en la interfaz, la API calcula el costo con el ONNX y agrega una línea al TXT de su rama.
- **Más detalle:**
  - [docs/arquitectura.md](docs/arquitectura.md): la vista local y la de la nube, la secuencia de una predicción y la comparación entre proveedores.
  - [docs/infraestructura-azure.md](docs/infraestructura-azure.md): los recursos, permisos y secretos de Azure.

## Etapas del pipeline y tecnologías

Las etapas son scripts de [scripts/](scripts/). GitHub Actions ([.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml)) ejecuta los mismos que `make` en local, así que el pipeline se prueba en el equipo antes de subirlo.

| Etapa | Qué hace | Tecnologías | Por qué |
|---|---|---|---|
| Entrenamiento (fuera del pipeline) | Prepara los datos (80/20), entrena cada versión, la exporta a ONNX y la publica en el bucket | scikit-learn, skl2onnx, uv | El preprocesamiento queda dentro del ONNX: el servicio no necesita scikit-learn y la imagen es más liviana |
| `test` | Descarga el modelo de `config/modelo.env` y `prueba.csv` del bucket; corre lint, tipos y pruebas, incluidas las dos pruebas obligatorias del modelo | pytest, Ruff, mypy, onnxruntime | Un modelo que no responde bien o no cumple los umbrales no pasa |
| `build/promote` | Descarga el ONNX, construye las imágenes `api` (con el modelo dentro) e `ui`, las publica y actualiza las Container Apps de la rama | Docker, GHCR, Azure CLI (`az containerapp update`) | La imagen lleva el modelo exacto que se probó; GHCR es gratis y está junto al repositorio |
| `smoke` | Verifica el endpoint desplegado: versión correcta, una predicción y su línea en el TXT, e interfaz respondiendo | Python (biblioteca estándar) | Comprueba el servicio real, no solo la imagen |
| Servicio | API que carga el ONNX y registra cada predicción; interfaz web para el usuario | FastAPI, onnxruntime, Streamlit | Contrato claro (`/predecir`, `/health`, `/predicciones`) y una interfaz sin código de frontend |
| Infraestructura | Bucket, servicios por rama e identidades | Azure Blob Storage (*append blobs*), Azure Container Apps, OIDC con Entra ID, identidad administrada | Ver [Por qué Azure](#por-qué-azure) |

| Evento | Qué corre |
|---|---|
| push a `dev` o `prod` (incluye fusionar un PR) | `test` → `build/promote` → `smoke`, y despliegue en el endpoint de esa rama |
| pull request hacia `dev` o `prod` | Solo `test`: el modelo se valida antes de entrar a la rama |
| Ejecución manual (`workflow_dispatch`) | El pipeline completo sobre `dev` o `prod` |
| pull request que solo cambia documentación (`**.md`, `docs/**`) | No corre `test`: no cambia nada que probar. Al fusionarlo, el push sí ejecuta el pipeline completo |

## Por qué Azure

- **Conocimiento previo.** El equipo ya conocía la plataforma y sus recursos por materias anteriores de la maestría.
- **Créditos académicos.** La suscripción *Azure for Students* alcanza para todo el proceso. Además, Container Apps escala a cero y cabe en su capa gratuita, y hay un presupuesto con alertas.
- **Confianza.** Hemos trabajado con AWS, Google Cloud y Azure, y Azure es la nube que manejamos con mayor confianza a nivel conceptual.
- **Encaja con el diseño.** Permite OIDC desde GitHub Actions y una identidad administrada para las apps, así que no hay claves guardadas. El *append blob* registra cada predicción de forma atómica.

El enunciado sugiere AWS (ECR + ECS), pero la arquitectura es la misma: registro de imágenes, servicio de contenedores y bucket. Todo el acceso al bucket pasa por un módulo de almacenamiento con dos implementaciones, S3 y Azure, así que cambiar de nube no toca el resto del código.

- La comparación entre los tres proveedores está en [docs/arquitectura.md](docs/arquitectura.md#4-correspondencia-por-proveedor).
- Los recursos concretos están en [docs/infraestructura-azure.md](docs/infraestructura-azure.md).

## Qué agrega este proyecto frente al tutorial de clase

La práctica de la sesión 4 del curso siguió el tutorial [*Machine Learning, Pipelines, Deployment and MLOps*](https://www.datacamp.com/tutorial/tutorial-machine-learning-pipelines-mlops-deployment) de DataCamp. Ese tutorial usa el mismo dataset (*insurance* de Kaggle), una regresión lineal y Azure, pero todo el despliegue es manual. Este proyecto parte de esa base y automatiza el ciclo completo:

| | Tutorial de clase (DataCamp) | Este proyecto |
|---|---|---|
| Modelo | Pipeline de PyCaret guardado como archivo de Python, junto al código | **ONNX** con el preprocesamiento incluido, en el bucket y **fuera del repositorio** |
| Versiones del modelo | Una sola | `v1`, `v2` y `v3-mala`, elegidas con [config/modelo.env](config/modelo.env) |
| Servicio | Flask con una página HTML | **FastAPI** (API con contrato y Swagger) y **Streamlit** (interfaz), en contenedores separados |
| Pruebas | No tiene | Compuerta de calidad (MAE y R²), pruebas de la API y de la interfaz, lint y tipos |
| Registro de imágenes | Azure Container Registry, `docker push` manual | GHCR, publicado por el pipeline |
| Despliegue | Azure Web App creada y actualizada a mano | Azure Container Apps, actualizadas por el pipeline en cada push |
| Ambientes | Uno | `dev` y `prod`, cada uno con su endpoint |
| Credenciales | Usuario y clave del registro | OIDC e identidad administrada, sin claves guardadas |
| Verificación después de desplegar | Abrir la página a mano | Etapa `smoke` automática |
| Registro de predicciones | No tiene | TXT por rama en el bucket, para monitoreo |

## Cómo se cumple cada requisito del enunciado

| Requisito | Dónde se cumple |
|---|---|
| Repositorio en GitHub con CI/CD en GitHub Actions | [.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml) |
| Ramas `dev` y `prod`, cada una con su endpoint | [Endpoints](#endpoints): Container Apps `ca-seguro-*-dev` y `ca-seguro-*-prod` |
| Etapas `test` y `build/promote` (más las que hagan falta) | Jobs `test`, `build/promote` y `smoke` |
| El pipeline corre en cada push a `dev` o `prod` | `on.push.branches: [dev, prod]`, sin excepciones: cualquier push ejecuta `test` → `build/promote` → `smoke` |
| Cada predicción agrega una línea a `predicciones_dev.txt` o `predicciones_prod.txt` en un bucket | *Append blobs* en `predicciones/` del contenedor `seguro-costo` (Azure Blob Storage). Se consultan con `GET /predicciones` |
| El `.onnx` no está en el repositorio, solo una referencia | [config/modelo.env](config/modelo.env) y [.gitignore](.gitignore). Lo descarga [scripts/descargar_artefactos.py](scripts/descargar_artefactos.py) |
| Datos de prueba desde un bucket, no en el repositorio | `datos-prueba/v1/prueba.csv` en el blob, descargado en `test` |
| Prueba: el modelo responde con entradas definidas | `test_modelo_responde_con_entradas_definidas` en [api/tests/test_modelo.py](api/tests/test_modelo.py) |
| Prueba: la métrica no cambia significativamente | `test_metrica_dentro_del_umbral` (MAE ≤ 2.600 y R² ≥ 0,88) en [api/tests/test_modelo.py](api/tests/test_modelo.py) |
| `Dockerfile` con una aplicación para predecir | [api/Dockerfile](api/Dockerfile) (FastAPI, con el ONNX dentro) y [app/Dockerfile](app/Dockerfile) (Streamlit) |
| `build/promote` obtiene el ONNX del bucket y actualiza el endpoint | [scripts/etapa_build.sh](scripts/etapa_build.sh) y `az containerapp update` en el workflow |

## Evidencia

**Interfaz en la nube** (`dev` a la izquierda, `prod` a la derecha). El encabezado muestra el ambiente y la versión del modelo desplegada, y la tabla, las últimas líneas del TXT de la rama:

<p>
  <img src="docs/img/interfaz-dev.png" alt="Interfaz de dev con una predicción" width="49%">
  <img src="docs/img/interfaz-prod.png" alt="Interfaz de prod con una predicción" width="49%">
</p>

**El pipeline en GitHub Actions.** A la izquierda, un push a `prod` con las tres etapas en verde. A la derecha, el PR que intentó desplegar `v3-mala`: `test` falla por la compuerta de calidad y `build/promote` y `smoke` no corren:

<p>
  <img src="docs/img/pipeline-prod-verde.png" alt="Pipeline de prod en verde" width="49%">
  <img src="docs/img/pipeline-v3-mala-bloqueado.png" alt="Pipeline bloqueado por v3-mala" width="49%">
</p>

**El bucket en Azure Blob Storage.** A la izquierda, el contenedor `seguro-costo` con los modelos, los datos de prueba y las predicciones. A la derecha, `predicciones_dev.txt`, de tipo *append blob* (blob anexo):

<p>
  <img src="docs/img/azure-blob-contenedor.png" alt="Contenedor seguro-costo en Azure" width="49%">
  <img src="docs/img/azure-blob-predicciones-dev.png" alt="predicciones_dev.txt como blob anexo" width="49%">
</p>

Los diagramas de este README y de `docs/` también están exportados como imagen en [docs/img/](docs/img/).

## El modelo

| Versión | Papel | MAE (USD) | R² |
|---|---|---|---|
| `v1` | Modelo en producción | 2.408 | 0,905 |
| `v2` | Modelo nuevo a desplegar (agrega edad² e IMC × fumador) | 2.276 | 0,908 |
| `v3-mala` | Modelo defectuoso (no usa si fuma): la compuerta lo bloquea | 9.546 | 0,135 |

Métricas sobre los datos de prueba (268 filas, el 20 % del dataset). Cómo se entrena y publica cada versión: [entrenamiento/README.md](entrenamiento/README.md).

## Desplegar un modelo nuevo

1. Entrenar y publicar la versión en el bucket ([entrenamiento/](entrenamiento/), fuera del pipeline).
2. En una rama de feature, cambiar `MODELO_VERSION` y `MODELO_CLAVE` en [config/modelo.env](config/modelo.env).
3. PR hacia `dev`: corre `test`. Al fusionarlo, el pipeline despliega en `dev`.
4. PR `dev → prod`: al fusionarlo, despliega en `prod`.

## Ramas y flujo de trabajo

| Rama | Papel |
|---|---|
| `prod` | Producción. Rama principal, protegida: solo recibe cambios por pull request aprobado |
| `dev` | Desarrollo. Recibe las ramas de feature por pull request |

Cada PR lo aprueba el otro integrante del equipo. Convención de ramas y commits en [CONTRIBUTING.md](CONTRIBUTING.md). El registro de avances, con cada fase y sus PR, está en [docs/AVANCES.md](docs/AVANCES.md).

## Ejecución local

Todo el sistema corre también en el equipo, con un bucket compatible con S3 (RustFS) en lugar de Azure. Requisitos: Docker con Compose, `make`, `python3` y [uv](https://docs.astral.sh/uv/). En local hay un solo ambiente (`dev`).

```bash
make bucket-up   # 1. levanta el bucket local (RustFS) y crea el bucket
make entrenar    # 2. publica v1, v2, v3-mala y los datos de prueba en el bucket (una vez; ver entrenamiento/README.md)
make pipeline    # 3. test -> build -> promote -> smoke con el modelo de config/modelo.env
```

| Servicio | Dirección |
|---|---|
| Interfaz (Streamlit) | http://localhost:8501 |
| API (FastAPI) y Swagger | http://localhost:8000/docs |
| Bucket: consola web | http://localhost:9101/rustfs/console/ (credenciales en [.env.example](.env.example)) |

Detalle de cada etapa en [scripts/README.md](scripts/README.md). `make help` lista todos los objetivos.

## Contenido del repositorio

| Ruta | Contenido |
|---|---|
| [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) | Pipeline de CI/CD: `test`, `build/promote` y `smoke` |
| [`api/`](api/) | Servicio FastAPI que carga el ONNX y registra cada predicción, con sus pruebas y su `Dockerfile` |
| [`app/`](app/) | Interfaz web en Streamlit, con sus pruebas y su `Dockerfile` |
| [`config/`](config/) | `modelo.env` (modelo de cada rama) y `umbrales.yaml` (compuerta de calidad) |
| [`scripts/`](scripts/) | Etapas del pipeline como scripts: los usan `make` y GitHub Actions |
| [`entrenamiento/`](entrenamiento/) | Entrena, exporta a ONNX y publica cada versión en el bucket |
| [`infra/`](infra/) | Notas de la infraestructura en la nube |
| [`docs/`](docs/) | Arquitectura, infraestructura de Azure, monitoreo y registro de avances |
| [`docs/img/`](docs/img/) | Capturas de la solución funcionando y diagramas exportados como imagen |
| `docker-compose.yml` | Entorno local: bucket, `api` y `ui` |
| `Makefile` | Atajos (`make help`) |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Flujo de ramas y convención de commits |

## Documentación

| Documento | Para qué leerlo |
|---|---|
| [docs/arquitectura.md](docs/arquitectura.md) | Arquitectura local y en la nube con diagramas, módulo de almacenamiento, correspondencia AWS / Google Cloud / Azure, criterios de elección y secuencia de una predicción |
| [docs/infraestructura-azure.md](docs/infraestructura-azure.md) | Recursos de Azure, endpoints, permisos (RBAC), secretos, OIDC y detalle del pipeline en la nube |
| [docs/monitoreo.md](docs/monitoreo.md) | Qué permite el registro de predicciones, cómo se detectaría la deriva y qué hacer ante una alerta |
| [docs/AVANCES.md](docs/AVANCES.md) | Estado del proyecto, decisiones y bitácora por fase |
| [api/README.md](api/README.md) · [app/README.md](app/README.md) | Contrato de la API, variables de entorno y cómo correr cada servicio |
| [scripts/README.md](scripts/README.md) | Qué hace cada etapa del pipeline |
| [entrenamiento/README.md](entrenamiento/README.md) | Datos, versiones del modelo y publicación en el bucket |

## Referencias

- [Machine Learning, Pipelines, Deployment and MLOps Tutorial](https://www.datacamp.com/tutorial/tutorial-machine-learning-pipelines-mlops-deployment) (DataCamp), práctica de la sesión 4 del curso.
- [Implementing MLOps with GitHub Actions](https://dev.to/craftworkai/implementing-mlops-with-github-actions-1knm), referencia del enunciado para el pipeline.
- [Deploying a Docker container with ECS and Fargate](https://towardsdatascience.com/deploying-a-docker-container-with-ecs-and-fargate-7b0cbc9cd608/), referencia del enunciado para el despliegue en la nube.
- [ONNX](https://onnx.ai/) y [ONNX Runtime](https://onnxruntime.ai/).
- [Azure Container Apps](https://learn.microsoft.com/azure/container-apps/overview) y [append blobs de Azure Storage](https://learn.microsoft.com/rest/api/storageservices/append-block).
- [OIDC de GitHub Actions con Azure](https://docs.github.com/actions/security-for-github-actions/security-hardening-your-deployments/configuring-openid-connect-in-azure).

## Datos y créditos

- **Dataset:** [Medical Cost Personal Datasets](https://www.kaggle.com/datasets/mirichoi0218/insurance), Miri Choi (Kaggle), bajo la licencia **Open Database License (ODbL)** para la base de datos y **Database Contents License (DbCL)** para sus contenidos. Proviene del libro *Machine Learning with R* de Brett Lantz.
- **Enfoque del modelo:** inspirado en el proyecto [RiskGuard](https://github.com/faamahardika/RiskGuard). El entrenamiento se reimplementó en este repositorio; no se reutiliza su código ni sus artefactos.

## Contexto académico

Maestría en Inteligencia Artificial Aplicada, Universidad Icesi. Materia: Machine Learning Operations (MLOps), periodo 2026-II.

## Autores

- Eduar Troyano Velásquez
- Alexander Amador
