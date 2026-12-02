# api

Servicio **FastAPI** que estima el **costo médico anual** de un asegurado (USD) con el modelo ONNX del ambiente, y registra cada predicción como una línea en un archivo de texto del bucket.

- El modelo se ejecuta con `onnxruntime` en CPU. El preprocesamiento (escalado y one-hot) va dentro del ONNX: la imagen **no** incluye scikit-learn ni pandas.
- El servicio le pasa al modelo **solo las entradas que declara** (`session.get_inputs()`). Cambiar de `v1` a `v2` no requiere cambiar código. Si un modelo pide una entrada que el servicio no calcula, falla al arrancar con un mensaje claro.
- Todo acceso al bucket pasa por `almacenamiento.py`: cambiar de nube = agregar otra implementación del protocolo `Almacenamiento`.

## Estructura

| Ruta | Contenido |
|---|---|
| `src/seguro_api/config.py` | Configuración por variables de entorno (pydantic-settings, sin prefijo) |
| `src/seguro_api/schemas.py` | Entrada y salidas (Pydantic v2) |
| `src/seguro_api/caracteristicas.py` | De los 6 campos de entrada al superconjunto de características (igual que `entrenamiento/caracteristicas.py`, sin pandas) |
| `src/seguro_api/modelo.py` | Carga el `.onnx` y predice con las entradas que declara |
| `src/seguro_api/almacenamiento.py` | Único punto de acceso al bucket: `AlmacenamientoS3` (S3 o compatible) y `AlmacenamientoMemoria` (pruebas) |
| `src/seguro_api/registro.py` | Formato de cada línea del archivo de predicciones |
| `src/seguro_api/main.py` | App FastAPI (`create_app`) y endpoints |
| `tests/` | Pruebas de la API, características, almacenamiento y modelo |
| `Dockerfile` | Imagen multietapa con uv, usuario no root y HEALTHCHECK |

## Endpoints

| Método y ruta | Descripción |
|---|---|
| `GET /health` | `{"status": "ok", "ambiente": "dev", "version_modelo": "v2", "entradas_modelo": ["age", ...]}` |
| `POST /predecir` | Estima el costo y registra la predicción en el bucket |
| `GET /predicciones?limite=N` | Últimos `N` registros (1-200, por defecto 20), el más reciente primero. Lista vacía si aún no hay archivo |
| `GET /docs` | Documentación interactiva (Swagger) |

Cuerpo de `POST /predecir`:

```json
{"age": 45, "sex": "male", "bmi": 31.2, "children": 2, "smoker": "yes", "region": "southeast"}
```

| Campo | Valores |
|---|---|
| `age` | entero de 18 a 64 |
| `sex` | `male` o `female` |
| `bmi` | número de 15 a 55 |
| `children` | entero de 0 a 5 |
| `smoker` | `yes` o `no` |
| `region` | `northeast`, `northwest`, `southeast` o `southwest` |

Respuesta 200:

```json
{"id": "b2693831140f43938620a6df504f5b2c", "fecha": "2026-12-02T02:41:59.546+00:00",
 "costo_estimado": 40418.67, "version_modelo": "v2", "ambiente": "dev", "latencia_ms": 0.56}
```

- **422**: datos no válidos, con mensajes en español (por ejemplo, `«age» debe ser mayor o igual a 18.`).
- **503**: no se pudo registrar la predicción (`{"detail": "No se pudo registrar la predicción en el almacenamiento."}`). En ese caso no se devuelve el costo. `GET /predicciones` también responde 503 si no puede leer el bucket.

### Archivo de predicciones

Cada predicción agrega una línea JSON a `PREDICCIONES_CLAVE` en el bucket, con las claves en este orden y sin datos personales:

```json
{"fecha": "...", "ambiente": "dev", "version_modelo": "v2", "id": "...", "age": 45, "sex": "male", "bmi": 31.2, "children": 2, "smoker": "yes", "region": "southeast", "costo_estimado": 40418.67, "latencia_ms": 0.56}
```

S3 no permite agregar al final de un objeto: `AlmacenamientoS3` lee el objeto con su ETag y lo reescribe con `If-Match` (o `If-None-Match: *` si no existe). Si otra réplica escribió entre tanto, el bucket responde 412/409 y se reintenta hasta 5 veces con una espera corta creciente; así no se pierden líneas con escrituras simultáneas.

`latencia_ms` mide el cálculo de características y la inferencia del modelo (sin incluir la escritura en el bucket).

## Variables de entorno

| Variable | Por defecto | Uso |
|---|---|---|
| `AMBIENTE` | `dev` | Ambiente que se informa y se registra |
| `MODELO_PATH` | `/app/modelo/modelo.onnx` | Ruta del `.onnx` |
| `MODELO_VERSION` | `desconocida` | Versión que se informa y se registra (la imagen la recibe como `ARG`) |
| `S3_BUCKET` | `seguro-costo` | Bucket de las predicciones |
| `S3_ENDPOINT_URL` | vacío | Vacío = endpoint del proveedor de nube; local: `http://localhost:9100` |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` | — | Credenciales del bucket (las lee boto3) |
| `PREDICCIONES_CLAVE` | `predicciones/predicciones_{AMBIENTE}.txt` | Clave del archivo de predicciones |

## Desarrollo y pruebas

Requisitos: [uv](https://docs.astral.sh/uv/). Desde `api/`:

```bash
uv sync
uv run ruff check . && uv run ruff format --check .
uv run mypy src tests
uv run pytest
```

Sin más variables, las pruebas de la API usan un almacenamiento en memoria y un modelo falso; las que necesitan artefactos o el bucket se **omiten**.

**Pruebas obligatorias del modelo** (`tests/test_modelo.py`), con el ONNX real y los datos de prueba descargados del bucket:

- `test_modelo_responde_con_entradas_definidas`: con entradas fijas, el costo es finito y positivo; un fumador cuesta más que un no fumador con el mismo perfil, y el costo crece con la edad.
- `test_metrica_dentro_del_umbral`: MAE y R² sobre `prueba.csv`, comparados con [`config/umbrales.yaml`](../config/umbrales.yaml).

```bash
MODELO_PATH=/ruta/modelo.onnx DATOS_PRUEBA_PATH=/ruta/prueba.csv REQUIERE_ARTEFACTOS=1 \
  uv run pytest tests/test_modelo.py
```

- `UMBRALES_PATH` cambia la ruta de los umbrales (por defecto `../config/umbrales.yaml`).
- Si faltan `MODELO_PATH` o `DATOS_PRUEBA_PATH` (o sus archivos), las pruebas se omiten. Con `REQUIERE_ARTEFACTOS=1` **fallan**: así el pipeline nunca pasa en silencio sin artefactos.

**Integración con el bucket** (marca `integracion`): se ejecutan si `S3_ENDPOINT_URL` responde. Usan una clave temporal en `pruebas-integracion/` y la borran al terminar.

```bash
make bucket-up   # desde la raíz del repositorio
S3_ENDPOINT_URL=http://localhost:9100 AWS_ACCESS_KEY_ID=seguroadmin \
  AWS_SECRET_ACCESS_KEY=seguro-local-123 AWS_DEFAULT_REGION=us-east-1 \
  uv run pytest -m integracion
```

## Imagen Docker

El `.onnx` no está en el repositorio: el pipeline lo descarga del bucket a `api/modelo/modelo.onnx` antes de construir (la carpeta `modelo/` está en `.gitignore`).

```bash
docker build --build-arg MODELO_VERSION=v1 -t seguro-api:v1 api/
docker run --rm -p 8000:8000 \
  -e AMBIENTE=dev -e S3_ENDPOINT_URL=http://host.docker.internal:9100 \
  --add-host host.docker.internal:host-gateway \
  -e AWS_ACCESS_KEY_ID=seguroadmin -e AWS_SECRET_ACCESS_KEY=seguro-local-123 \
  -e AWS_DEFAULT_REGION=us-east-1 \
  seguro-api:v1
curl localhost:8000/health
```

La imagen corre con un usuario sin privilegios, expone el puerto 8000 y revisa `/health` con un `HEALTHCHECK`. Si el modelo no carga, el contenedor no arranca.
