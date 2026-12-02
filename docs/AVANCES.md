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
| Fase en curso | A1. Entrenamiento |
| Último avance | A0 terminada: repo local con `dev` y `prod`, estructura base y bucket local (RustFS) funcionando con `make bucket-up` |
| Siguiente paso | A1: llevar los scripts de verificación ONNX a `entrenamiento/`, publicar v1, v2, v3-mala y `prueba.csv` en el bucket local |
| Bloqueos | Ninguno |
| Repo remoto | Aún no existe (se crea en B1, o antes si Alexander necesita empezar A2a) |
| Endpoints | Local: por definir en A4 (prod 8000/8501, dev 8001/8502) · Nube: por definir en C1 |

## Fases

Tres bloques: **A. Local**, **B. GitHub** y **C. Nube**.

| Fase | Responsable | Estado | Cierre (PR o commit) |
|---|---|---|---|
| A0. Repo local y estructura base | Eduar | 🟢 Terminada | Primer commit en `dev` |
| A1. Entrenamiento | Eduar | 🟡 En curso | |
| A2a. API | Alexander | ⚪ Pendiente | |
| A2b. Interfaz | Eduar | ⚪ Pendiente | |
| A3. Pruebas | Alexander | ⚪ Pendiente | |
| A4. Pipeline local | Alexander | ⚪ Pendiente | |
| B1. GitHub | Eduar | ⚪ Pendiente | |
| C1. Decisión de nube e infraestructura | Eduar · Alexander | ⚪ Pendiente | |
| C2. Pipeline completo en la nube | Alexander | ⚪ Pendiente | |
| C3. Ensayo completo | Ambos | ⚪ Pendiente | |
| C4. Documentación | Alexander (README) · Eduar (`docs/`) | ⚪ Pendiente | |
| C5. Video | Ambos | ⚪ Pendiente | |

Estados: ⚪ Pendiente · 🟡 En curso · 🟢 Terminada · 🔴 Bloqueada

## Decisiones tomadas

| Fecha | Decisión | Quién |
|---|---|---|
| 2026-12-01 | Modelo: regresión del costo del seguro médico, reentrenada desde el dataset de Kaggle con el enfoque de RiskGuard, exportada a ONNX | Eduar |
| 2026-12-01 | Versiones v1 (prod), v2 (nueva) y v3-mala (bloqueada). Umbral MAE ≤ 2.600 y R² ≥ 0,88 | Eduar |
| 2026-12-01 | Fases repartidas entre los dos, con commits de cada uno y este registro en el repo | Eduar |
| 2026-12-01 | Local primero: bucket compatible con S3 en Docker, dos ambientes con Docker Compose y el pipeline como scripts con `make`. Después GitHub y, al final, la nube | Eduar |
| 2026-12-01 | Bucket local: **RustFS 1.0.7** (Apache 2.0) en lugar de MinIO, cuyas imágenes ya no se publican en Docker Hub ni en Quay. Se probaron RustFS, SeaweedFS y VersityGW: los tres soportan escritura condicional `If-Match` (412 si el objeto cambió), que necesita el registro de predicciones. Se eligió RustFS por su consola web | Eduar |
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
