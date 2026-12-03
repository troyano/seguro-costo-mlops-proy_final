# Registro de avances

Bitácora del equipo: Eduar Troyano Velásquez y Alexander Amador. Sigue el plan de trabajo del equipo (documento interno, fuera del repositorio) y deja aquí el estado real del proyecto, para que cualquiera de los dos pueda retomar el trabajo desde su equipo.

---

## Cómo usar este registro

1. **Antes de empezar:** `git switch dev && git pull`. Revisa "Estado actual" y la última entrada de la bitácora para saber dónde quedó tu compañero.
2. **Mientras trabajas:** crea una rama corta desde `dev` (`tipo/descripcion`, por ejemplo `feat/api-onnx`) y haz commits pequeños con **tu propia identidad git** (ver [CONTRIBUTING.md](../CONTRIBUTING.md)).
3. **Al terminar:** agrega una entrada a la bitácora (la más reciente arriba), actualiza "Estado actual" y la tabla de fases, y haz el commit del registro junto con tu trabajo. Después, PR a `dev`.
4. **Si dejas algo a medias:** escríbelo en "Siguiente paso" de tu entrada, con el archivo y la línea si hace falta, para que el otro pueda seguir.

---

## Estado actual

| Campo | Valor |
|---|---|
| Fase en curso | C5. Video |
| Último avance | Desarrollo cerrado. `dev` y `prod` están en **v1**: PR #19 y PR #22 (este último llevó el v1 de `dev` a `prod`). El pipeline corre en cada push (PR #24), la documentación incluye evidencia y monitoreo (PR #23) y el remoto solo tiene `dev` y `prod` |
| Siguiente paso | PR `dev → prod` del equipo, para que la documentación llegue a la rama principal (`prod` sigue en v1). Después, C5: grabar el video (máximo 12 minutos). En vivo, un commit lleva v2 a `dev` y un PR `dev → prod` la lleva a `prod` |
| Bloqueos | Ninguno |
| Repo remoto | https://github.com/troyano/seguro-costo-mlops-proy_final (`prod` principal y protegida: solo por PR) |
| Endpoints | Local: UI http://localhost:8501 y API http://localhost:8000/docs · Nube: ver [infraestructura-azure.md](infraestructura-azure.md#endpoints) (`dev` y `prod`, interfaz y API) |

## Fases

Tres bloques: **A. Local**, **B. GitHub** y **C. Nube**.

| Fase | Responsable | Estado | Cierre (PR o commit) |
|---|---|---|---|
| A0. Repo local y estructura base | Eduar | 🟢 Terminada | Primer commit en `dev` |
| A1. Entrenamiento | Eduar | 🟢 Terminada | PR #1 |
| Documentación de arquitectura (local y nube) | Eduar | 🟢 Terminada | PR #2 |
| A2a. API | Alexander | 🟢 Terminada | PR #4 |
| A2b. Interfaz | Eduar | 🟢 Terminada | PR #3 |
| A3. Pruebas | Alexander | 🟢 Terminada | PR #4 (junto con la API) |
| A4. Pipeline local | Alexander | 🟢 Terminada | PR `feat/a4-pipeline-local` |
| B1. GitHub | Eduar | 🟢 Remoto, ramas y protección; el workflow se hizo en C2 | |
| C1. Decisión de nube e infraestructura | Eduar · Alexander | 🟢 Azure: almacenamiento (C1a), modelos publicados (C1b) y Container Apps `dev` y `prod` (C1c) | PR #7 y `docs/infraestructura-azure` |
| C2. Pipeline completo en la nube | Alexander | 🟢 Terminada | PR #9 y #24 (cada push) |
| C3. Ensayo completo | Ambos | 🟢 Terminada | PR #12 (cerrado), #13 y #17 (`dev → prod`) |
| C4. Documentación | Alexander (README) · Eduar (`docs/`) | 🟢 Terminada | PR #15, #16, #21 y #23 |
| C5. Video | Ambos | 🟡 Ambiente y guion listos; falta grabar | PR #19 (preparación) |

Estados: ⚪ Pendiente · 🟡 En curso · 🟢 Terminada · 🔴 Bloqueada

## Decisiones tomadas

| Fecha | Decisión | Quién |
|---|---|---|
| 2026-12-01 | Modelo: regresión del costo del seguro médico, reentrenada desde el dataset de Kaggle con el enfoque de RiskGuard, exportada a ONNX | Eduar |
| 2026-12-01 | Versiones v1 (prod), v2 (nueva) y v3-mala (bloqueada). Umbral MAE ≤ 2.600 y R² ≥ 0,88 | Eduar |
| 2026-12-01 | Fases repartidas entre los dos, con commits de cada uno y este registro en el repo | Eduar |
| 2026-12-01 | Local primero: bucket compatible con S3 en Docker, Docker Compose y el pipeline como scripts con `make`. Después GitHub y, al final, la nube | Eduar |
| 2026-12-01 | Bucket local: **RustFS 1.0.7** (Apache 2.0) en lugar de MinIO, cuyas imágenes ya no se publican en Docker Hub ni en Quay. Se probaron RustFS, SeaweedFS y VersityGW: los tres soportan escritura condicional `If-Match` (412 si el objeto cambió), que necesita el registro de predicciones. Se eligió RustFS por su consola web | Eduar |
| 2026-12-01 | Flujo con remoto: cada fase en una rama de feature con PR a `dev`. Los PR de Eduar los aprueba Alexander y viceversa. `prod` solo recibe el PR final, cuando todo funcione en local | Eduar y Alexander |
| 2026-12-01 | En local, un solo ambiente (`dev`) con 2 contenedores: `api` y `ui` | Eduar |
| 2026-12-01 | El dataset queda fuera del repo (`../insurance.csv`), porque de él salen los datos de prueba, que no pueden estar en el repositorio. Su fuente se documenta en `entrenamiento/README.md` | Eduar |
| 2026-12-01 | Publicación en el bucket con Python y `boto3` (`publicar.py`) en lugar de `publicar.sh`, porque el equipo no tiene AWS CLI instalado y es el mismo SDK que usa la API | Eduar |
| 2026-12-01 | Aprobación cruzada desde el equipo de Eduar con las dos cuentas en `gh`. El token de grano fino de Alexander no podía aprobar en un repo ajeno y se reemplazó por uno clásico (`repo`, `workflow`, `read:org`). Los PR #1 y #2 se fusionaron sin revisión registrada; desde el #3 cada PR tiene autor y aprobador distintos | Eduar y Alexander |
| 2026-12-01 | API: si la predicción no se puede registrar en el TXT, responde 503 y no devuelve el costo (el enunciado exige una línea por llamada). Hasta 5 reintentos ante 412/409 | Alexander |
| 2026-12-01 | Interfaz con el tema, la paleta y la cabecera de la interfaz de la Unidad 2. Costo en formato español (`USD 12.345,60`) | Eduar |
| 2026-12-01 | Descarga de artefactos en el pipeline con Python y `boto3` (`scripts/descargar_artefactos.py`), el mismo SDK de la API | Alexander |
| 2026-12-01 | **Nube: Azure** (suscripción Azure for Students de Alexander, región Brazil South): Blob Storage `stsegurocosto1218` (contenedor `seguro-costo`) y Container Apps. Imágenes en **GHCR** para cuidar los créditos. GitHub Actions entra por OIDC (app `github-seguro-costo`, credenciales federadas para push a `dev` y `prod`) | Eduar y Alexander |
| 2026-12-01 | `config/modelo.env` pasa de `MODELO_URI=s3://…` a `MODELO_CLAVE=modelos/…`: la referencia al modelo ya no depende del proveedor y el mismo archivo sirve en local (S3) y en Azure | Alexander |
| 2026-12-01 | Predicciones en Azure con **append blob**: agregar una línea es atómico y no necesita la escritura condicional de S3 | Alexander |
| 2026-12-01 | Container Apps: un par `api` + `ui` por rama (Azure publica un solo puerto por app), con escala a cero, 0,25 vCPU y 0,5 GiB. Acceso al blob con la identidad administrada `id-seguro-costo-apps` (sin claves). Las dos ramas tienen endpoint, como exige el enunciado | Eduar y Alexander |
| 2026-12-01 | Puertos del bucket local: 9100 (API S3) y 9101 (consola), para no chocar con otros servicios en 9000/9001 | Eduar |

---

## Bitácora

Plantilla para cada entrada (copiar arriba de la última):

```markdown
### AAAA-MM-DD · Nombre · Fase
- **Hecho:** …
- **Commits / PR:** …
- **Verificación:** qué se probó y con qué resultado
- **Siguiente paso:** …
- **Bloqueos o dudas:** …
```

### 2026-12-02 · Eduar · Cierre del desarrollo

- **Hecho:** estado corregido. El PR #22 (`dev → prod`) llevó a `prod` el `config/modelo.env` en v1 de la preparación del video, y el pipeline desplegó v1 en `prod`. Se decidió mantenerlo así: los dos ambientes parten de v1, el "modelo en producción", y en el video v2 llega primero a `dev` y luego a `prod`. Se descartó corregir `prod` con una rama directa, porque rompería el flujo feature → `dev` → `prod` y dejaría las ramas distintas.
- **Verificación:** `/health` reporta v1 en `dev` y en `prod`. El último pipeline de `dev` (PR #24) pasó.
- **Siguiente paso:** PR `dev → prod` del equipo para publicar la documentación en la rama principal, y después el video.

### 2026-12-02 · Alexander · C2. El pipeline corre en cada push

- **Hecho:** se quitó `paths-ignore` del evento `push` en `ci-cd.yml`. Ahora todo push a `dev` o `prod` ejecuta `test` → `build/promote` → `smoke`, también si solo cambia documentación, como pide el enunciado. En los pull request se mantiene: un PR que solo cambia documentación no corre `test`. README e infraestructura actualizados. También se borraron del remoto las ramas de feature ya fusionadas o cerradas; su historia queda en los PR.
- **Motivo:** una revisión externa señaló que el enunciado pide ejecutar el pipeline "cada vez que se hace push" y que la excepción podía leerse como un incumplimiento.
- **Verificación:** actionlint sin errores, `test` en el PR y pipeline completo al fusionar en `dev`.

### 2026-12-02 · Alexander y Eduar · C4. Evidencia, comparación con la práctica de clase y monitoreo

- **Hecho:** revisión del tutorial de DataCamp (práctica de la sesión 4, con el mismo dataset y Azure), de la guía de README de freeCodeCamp y de las diapositivas del curso. A partir de esa revisión:
  - Alexander: en el `README.md`, insignias del workflow para `dev` y `prod`, la sección *Qué agrega este proyecto frente al tutorial de clase* (comparación con el tutorial) y la sección *Evidencia* con capturas.
  - Eduar: `docs/img/` con 6 capturas (interfaz de `dev` y `prod`, pipeline en verde, PR de v3-mala bloqueado y el blob en Azure) y los 5 diagramas Mermaid exportados como PNG. También `docs/monitoreo.md`: qué permite el TXT, deriva de covariables y de predicción (KS, Chi², PSI), límites (sin costo real no hay desempeño en producción) y acciones ante alertas. Es un diseño, no está implementado.
- **Verificación:** las capturas públicas se tomaron con Playwright y las del portal de Azure con el navegador, recortando el encabezado con la cuenta. Los enlaces e imágenes del README existen y las insignias responden.

### 2026-12-02 · Alexander y Eduar · C4. README reestructurado y diagrama de Azure

- **Hecho:**
  - Alexander: `README.md` reorganizado con la estructura del README de la Unidad 3. Tiene la solución en una página, un diagrama general del flujo (entrenamiento, pipeline, servicio y registro de predicciones), las etapas con sus tecnologías, por qué Azure, la tabla de requisitos, el contenido del repositorio, la documentación y las referencias. Enlaza `docs/arquitectura.md` y `docs/infraestructura-azure.md`.
  - Eduar: `docs/infraestructura-azure.md` con un diagrama equivalente al de la solución local y una tabla de local frente a Azure. Se agregan los motivos de la elección de Azure: conocimiento previo de la plataforma por materias de la maestría, créditos académicos para todo el proceso y mayor confianza conceptual entre las tres nubes con las que ha trabajado el equipo.
- **Verificación:** los diagramas Mermaid se generan sin errores con `mermaid-cli`. Los enlaces locales del README existen y los externos responden 200.

### 2026-12-02 · Eduar y Alexander · C5. Preparación del video

- **Hecho:**
  - PR #19 (Alexander, aprobado por Eduar): `config/modelo.env` de `dev` vuelve a v1. En el video, un commit llevará v2 a `dev` y se verá el cambio de versión en el endpoint.
  - Guion del video con tiempos por parte de la rúbrica (documento de trabajo del equipo, fuera del repositorio).
- **Verificación:**
  - El pipeline desplegó v1 en `dev` (b3ace40) y todas las etapas pasaron. `/health` reporta `dev` v1 y `prod` v2, y las dos interfaces responden.
  - El equipo entró a la interfaz de los dos ambientes. Sus predicciones quedaron registradas: en `dev`, con v1 (20.241,38 USD para 25 años, 5 hijos, fumador, northeast), y en `prod`, con v2 (5.666,03 USD para 30 años, 1 hijo, no fumador, northeast).
- **Siguiente paso:** grabar el video.

### 2026-12-02 · Eduar y Alexander · C3. Paso a `prod`

- **Hecho:** PR #17 `dev → prod`, abierto por Eduar, aprobado y fusionado por Alexander.
- **Verificación:**
  - En el PR corrió solo `test` y pasó.
  - El push a `prod` (8c9cd64) pasó por `test`, `build/promote` y `smoke`. `ca-seguro-api-prod` quedó con `ghcr.io/troyano/seguro-costo-api:v2-8c9cd64`, construida por el pipeline.
  - Prueba de humo en `prod`: v2, 40.418,67 USD y la línea registrada en `predicciones_prod.txt`; la interfaz responde.
  - Los dos ambientes reportan v2 en `/health`.
- **Siguiente paso:** C5 (video).

### 2026-12-02 · Alexander y Eduar · C4. Documentación final

- **Hecho:**
  - Eduar (PR #15): `docs/arquitectura.md` con el diagrama de la nube en Azure (Container Apps por rama, Blob Storage, GHCR, OIDC e identidad administrada), los servicios usados marcados en la tabla por proveedor y el resultado de cada criterio de D3.
  - Alexander: `README.md` sin la nota de "en construcción", con los endpoints de `dev` y `prod`, el flujo del pipeline, cómo desplegar un modelo nuevo y la tabla de requisitos del enunciado con dónde se cumple cada uno.
- **Verificación:** los diagramas Mermaid se generan sin errores con `mermaid-cli`. Los PR solo cambian archivos `.md` y no dispararon el pipeline.
- **Siguiente paso:** PR `dev → prod` (equipo) y video (C5).

### 2026-12-02 · Alexander · C3. Ensayo completo en `dev`

- **Hecho:**
  - PR #12 (Alexander): `config/modelo.env` con v3-mala. La etapa `test` falló en las dos pruebas obligatorias: MAE 9.546,18 > 2.600 y el modelo no distingue fumador de no fumador. `build/promote` y `smoke` no corrieron. Se cerró sin fusionar.
  - PR #13 (Eduar): `config/modelo.env` con v2, sin cambios de código. `test` pasó en el PR. Al fusionar, el push a `dev` construyó la imagen con v2 y actualizó `ca-seguro-api-dev`.
- **Verificación:**
  - Mientras el PR #12 estaba abierto, `dev` siguió respondiendo con v1.
  - Despliegue de v2 (3772d9a): prueba de humo en verde, con predicción de 40.418,67 USD con v2 (v1 daba 42.757,45 para la misma entrada), línea en `predicciones_dev.txt` e interfaz respondiendo. `/health` de `dev` reporta v2 con las entradas nuevas (`age2`, `bmi_smoker`). `prod` sigue con v1.
  - Este PR solo cambia `docs/AVANCES.md`: verifica que `paths-ignore` no dispara el pipeline.
- **Siguiente paso:** PR `dev → prod` hecho por el equipo; al fusionarlo, el pipeline despliega v2 en `prod`.

### 2026-12-02 · Alexander · C2. Pipeline de CI/CD en GitHub Actions

- **Hecho:**
  - `.github/workflows/ci-cd.yml`: push a `dev`/`prod` → test, build/promote y smoke; pull request → solo test; `workflow_dispatch`; `paths-ignore` para cambios solo de documentación.
  - Login en Azure por OIDC, imágenes en GHCR con `GITHUB_TOKEN` y `az containerapp update` de las apps de la rama.
  - Las credenciales federadas se cambiaron al formato inmutable de *subject* que usa el repo (`repo:troyano@6925256/…@1480119810:…`). Con el formato por nombre, Azure rechazaba el login (`AADSTS700213`).
- **Commits / PR:** PR #9 (`feat/c2-ci-cd`).
- **Verificación:**
  - Pull request: la etapa test pasa (65 pruebas de la API con las dos obligatorias del modelo, 23 de la interfaz y 8 de integración omitidas).
  - Push a `dev` (4b1ddf1): test, build/promote y smoke en verde. `ca-seguro-api-dev` quedó con `ghcr.io/troyano/seguro-costo-api:v1-4b1ddf1`, construida por el pipeline. `prod` no cambió.
  - El PR #10 (este registro) arrastró por error dos archivos vacíos en `entrenamiento/` y por eso disparó el pipeline, que volvió a desplegar v1 en `dev` sin problemas. Se quitaron en el PR #11. La prueba de `paths-ignore` queda para el siguiente cambio solo de documentación.
- **Siguiente paso:** C3 (ensayo completo).

### 2026-12-01 · Eduar · C1b y C1c. Modelos en Azure y Container Apps

- **Hecho:**
  - C1b: v1, v2, v3-mala y `prueba.csv` publicados en `stsegurocosto1218` con `publicar.py` (`ALMACENAMIENTO=azure`).
  - C1c: entorno `cae-seguro-costo` y las apps `ca-seguro-api-dev`, `ca-seguro-ui-dev`, `ca-seguro-api-prod` y `ca-seguro-ui-prod` (Brazil South), con las imágenes iniciales en GHCR (API con v1).
  - Alexander creó la credencial federada `github-pr`, la identidad `id-seguro-costo-apps` con su rol y el presupuesto (20 USD/mes, alertas al 50 % y 80 %).
  - Documentación en `docs/infraestructura-azure.md`.
- **Verificación:**
  - `make test` contra Azure real: 68 pruebas de la API y 23 de la interfaz. El modelo bajado de Azure tiene el mismo SHA-256 que el local.
  - Prueba de humo en la nube, en `dev` y en `prod`: `/health` con v1, predicción de 42.757,45 USD, línea en `predicciones_<rama>.txt` (append blob) e interfaz respondiendo.
- **Siguiente paso:** C2 (`ci-cd.yml`).

### 2026-12-01 · Alexander · C1a. Almacenamiento en Azure

- **Hecho:** `AlmacenamientoAzure` (append blob para el TXT; autenticación con cadena de conexión o `DefaultAzureCredential`) y fábrica `crear_almacenamiento` con `ALMACENAMIENTO=s3|azure`. `descargar_artefactos.py` usa el módulo de la API (único punto de acceso al bucket también en el pipeline). `publicar.py` publica en S3 o en Azure. `MODELO_CLAVE` independiente del proveedor.
- **Commits / PR:** rama `feat/c1a-almacenamiento-azure`, PR a `dev`.
- **Verificación:**
  - ruff y mypy estricto. 63 pruebas sin variables. Integración con RustFS y Azurite, incluidas 20 escrituras concurrentes que dejan 20 líneas.
  - `make test` contra RustFS: sin regresiones. Con `ALMACENAMIENTO=azure` contra Azurite: 73 de 73.
  - **Contra Azure real** (`stsegurocosto1218`, con la sesión `az` de Eduar): crear el append blob, agregar 3 líneas, leer y descargar. Blob de prueba borrado.
  - Imagen de la API: 371 MB (+29 MB por `azure-identity`), sin scikit-learn.
- **Siguiente paso:** C1b y C1c.

### 2026-12-01 · Eduar · B1. GitHub (preparación)

- **Hecho:**
  - Remoto creado: `prod` es la rama principal y está protegida (solo por PR, también para administradores). Alexander es colaborador.
  - Aprobación cruzada funcionando: #3 aprobado por Alexander; #4 y #5 aprobados por Eduar.
  - Guía de despliegue local para el equipo (documento interno, fuera del repo): requisitos (WSL 2 en Windows), dataset con checksum, `make bucket-up` / `entrenar` / `pipeline`, rutas para probar y problemas comunes.
- **Verificación:** servicios locales arriba (`bucket`, `api` y `ui` sanos). `/health` reporta v1, lo que está en `config/modelo.env`.
- **Siguiente paso:** definir la opción de la etapa `test` en GitHub Actions (ver "Bloqueos" en el estado actual) y escribir `ci-cd.yml`.
- **Bloqueos o dudas:** la decisión anterior.

### 2026-12-01 · Alexander · A4. Pipeline local

- **Hecho:** etapas del pipeline como scripts en `scripts/`: `descargar_artefactos.py`, `etapa_test.sh`, `etapa_build.sh`, `etapa_promote.sh` y `prueba_humo.py`. Servicios `api` y `ui` en `docker-compose.yml`. Objetivos `make test`, `build`, `promote`, `smoke`, `pipeline` y `app-down`. Documentación en `scripts/README.md` y en el README.
- **Commits / PR:** rama `feat/a4-pipeline-local`, PR a `dev`.
- **Verificación:**
  - `make pipeline` con v1: `test` con 59 pruebas de la API (incluidas las obligatorias con el modelo y los datos descargados del bucket) y 23 de la interfaz. `build`: `seguro-api` de 342 MB y `seguro-ui` de 580 MB. `promote`: los dos contenedores sanos. `smoke`: versión v1, predicción de 42.757,45 USD, línea en el TXT e interfaz respondiendo.
  - Cambio a v2 en `config/modelo.env`: el pipeline completo despliega v2 (40.418,67 USD para el mismo asegurado).
  - Cambio a v3-mala: el pipeline se detiene en `test` (MAE 9.546 > 2.600 y fumador sin efecto). No se construye ni se despliega nada y el ambiente sigue en v2.
  - `config/modelo.env` restaurado a v1 y v1 redesplegado. El TXT muestra la secuencia v1 → v2 → v1.
- **Siguiente paso:** B1 (`ci-cd.yml`).
- **Bloqueos o dudas:** ninguno.

### 2026-12-01 · Alexander · A2a. API y A3. Pruebas

- **Hecho:** paquete `seguro_api`: `/health`, `/predecir` y `/predicciones`. Modelo con onnxruntime, al que se le pasan solo las entradas que declara. Características iguales a las del entrenamiento. `almacenamiento.py` como único punto de acceso al bucket (S3 y memoria) con escritura condicional. Dockerfile sin scikit-learn.
- **Commits / PR:** PR #4 (aprobado por Eduar).
- **Verificación:** ruff, mypy estricto y 59 pruebas. Pruebas obligatorias: v1 y v2 pasan, v3-mala falla. 20 escrituras concurrentes dejan 20 líneas.

### 2026-12-01 · Eduar · A2b. Interfaz y documentación de arquitectura

- **Hecho:** interfaz Streamlit de una página con el tema de la Unidad 2 (PR #3, aprobado por Alexander). `docs/arquitectura.md` con las soluciones local y en la nube, la correspondencia AWS / Google Cloud / Azure y los criterios de la decisión D3 (PR #2).
- **Verificación:** 23 pruebas de la interfaz. Los 3 diagramas Mermaid se dibujan con mermaid-cli.

### 2026-12-01 · Eduar · A1. Entrenamiento

- **Hecho:** `entrenamiento/` con `pyproject.toml` (scikit-learn 1.7.0, skl2onnx 1.20.0, onnxruntime 1.32.0, boto3), `caracteristicas.py`, `preparar_datos.py`, `entrenar.py` y `publicar.py`. Objetivo `make entrenar` (variable `DATASET`, por defecto `../insurance.csv`). README con la fuente, la licencia y el checksum del dataset.
- **Commits / PR:** rama `feat/a1-entrenamiento`, PR a `dev`.
- **Verificación:**
  - `make entrenar` sobre el bucket local: 1.338 filas, 1 duplicada eliminada, 1.069 de entrenamiento y 268 de prueba, sin filas comunes.
  - v1: MAE 2.408,06 y R² 0,9050 · v2: MAE 2.275,67 y R² 0,9076 · v3-mala: MAE 9.546,18 y R² 0,1349.
  - Diferencia máxima ONNX frente a scikit-learn: 0,0049 USD.
  - 7 objetos publicados en `s3://seguro-costo/`. Ruff en verde.
- **Siguiente paso:** A2a (API), A2b (interfaz) y documentación de la arquitectura, en paralelo.
- **Bloqueos o dudas:** ninguno.

### 2026-12-01 · Eduar · A0. Repo local y estructura base

- **Hecho:**
  - Repo local con las ramas `dev` (por defecto) y `prod`.
  - Estructura base: `api/`, `app/`, `config/`, `entrenamiento/`, `scripts/`, `infra/` y `docs/`, cada carpeta con un README de lo que contendrá.
  - `config/modelo.env` (referencia al modelo; v1 en los dos ambientes por ahora) y `config/umbrales.yaml` (compuerta de calidad).
  - `.gitignore` que bloquea modelos, datos, predicciones y `.env`. `.gitattributes` con finales de línea LF, para clonar en Windows sin problemas.
  - `docker-compose.yml` con el bucket local (RustFS) y su inicialización con AWS CLI 2.43.1.
  - `Makefile` con `help`, `bucket-up`, `bucket-down`, `bucket-ls` y `bucket-reset`, más las etapas del pipeline marcadas como pendientes.
  - README, CONTRIBUTING y este registro.
- **Commits / PR:** primer commit en `dev`. `prod` creada desde ese commit.
- **Verificación:**
  - `docker compose config` es válido.
  - `make bucket-up` crea el bucket `seguro-costo` y, si se repite, informa que ya existía.
  - Subida, listado y borrado de un archivo de prueba con `aws s3`.
  - Consola web en http://localhost:9101/rustfs/console/.
- **Siguiente paso:** A1. Crear `entrenamiento/` (con su `pyproject.toml`: scikit-learn 1.7.0, skl2onnx, onnxruntime, boto3) a partir de los scripts de verificación ya probados, y publicar en el bucket local v1, v2, v3-mala y `datos-prueba/v1/prueba.csv`.
- **Bloqueos o dudas:** ninguno.

### 2026-12-01 · Eduar · Preparación

- **Hecho:**
  - Lectura del enunciado y la rúbrica, y plan de trabajo a partir de los repos de las unidades 2 y 3 y del material de clase.
  - Análisis del repo RiskGuard. Se verificó fila por fila que su dataset es el de Kaggle `mirichoi0218/insurance` (licencia ODbL/DbCL).
  - Se adoptó el modelo de costo del seguro médico.
- **Verificación:**
  - Con el CSV de Kaggle se exportaron v1, v2 y v3-mala a ONNX (`onnx.checker` pasa) y se ejecutaron en un entorno **solo con onnxruntime y numpy**.
  - Resultados: v1 con MAE 2.408 y R² 0,9050, v2 con MAE 2.276 y R² 0,9076, v3-mala con MAE 9.546 y R² 0,1349.
  - La diferencia entre ONNX y scikit-learn es como máximo de 0,003 USD.
