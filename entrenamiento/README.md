# entrenamiento

Crea y publica las versiones del modelo. **No forma parte del pipeline de despliegue:** se ejecuta a mano cuando se quiere publicar una versión nueva en el bucket. scikit-learn y skl2onnx solo se instalan aquí; el servicio solo necesita `onnxruntime`.

## Dataset

| Campo | Valor |
|---|---|
| Nombre | *Medical Cost Personal Datasets* (`insurance.csv`) |
| Fuente | https://www.kaggle.com/datasets/mirichoi0218/insurance (Miri Choi, versión 1) |
| Origen | Libro *Machine Learning with R*, Brett Lantz |
| Licencia | **ODbL** (Open Database License) para la base de datos y **DbCL** (Database Contents License) para los contenidos. Se usa con atribución |
| Columnas | `age`, `sex`, `bmi`, `children`, `smoker`, `region` y `charges` (objetivo: costo médico anual en USD) |
| Tamaño | 1.338 filas, 1 duplicada |
| SHA-256 | `388eff679557d08ac19f463d025de5e0b4adc482537c8456d19934d78621fd47` |

**El CSV no se versiona.** Los datos de prueba salen de él y el enunciado exige que no estén en el repositorio. Para entrenar:

1. Descarga `insurance.csv` de Kaggle (requiere iniciar sesión).
2. Ponlo en la carpeta que contiene el repositorio (`../insurance.csv` desde la raíz del repo), o indica su ruta con `DATASET=`.
3. Comprueba el checksum: `sha256sum insurance.csv`.

El enfoque del modelo (categoría de IMC, obesidad, fumador y obeso, y regresión lineal) está inspirado en [RiskGuard](https://github.com/faamahardika/RiskGuard). El código de esta carpeta es propio.

## Uso

Con el bucket local levantado (`make bucket-up`), desde la raíz del repositorio:

```bash
make entrenar                                   # usa ../insurance.csv
make entrenar DATASET=/ruta/a/insurance.csv
```

`make entrenar` ejecuta en orden:

| Paso | Script | Resultado |
|---|---|---|
| 1 | `preparar_datos.py` | Quita duplicados y parte 80/20 (`random_state=42`): `artefactos/entrenamiento.csv` (1.069 filas) y `artefactos/prueba.csv` (268). Verifica que ninguna fila de prueba esté en entrenamiento |
| 2 | `entrenar.py` | Entrena v1, v2 y v3-mala, las exporta a ONNX, verifica que el ONNX dé lo mismo que scikit-learn (tolerancia 0,05 USD) y escribe `artefactos/<versión>/modelo.onnx` y `metadata.json` |
| 3 | `publicar.py` | Sube todo al bucket (variables `S3_*` y `AWS_*`, ver `../.env.example`). Con `ALMACENAMIENTO=azure`, a Azure Blob Storage (ver abajo) |

`artefactos/` está ignorada por git.

### Publicar en Azure Blob Storage

`publicar.py` sube los mismos archivos, con las mismas claves, a un contenedor de Azure cuando `ALMACENAMIENTO=azure`. El contenedor debe existir (lo crea la infraestructura). Autenticación, en este orden:

1. `AZURE_STORAGE_CONNECTION_STRING`, si está definida (por ejemplo, Azurite en local).
2. Si no, `AZURE_STORAGE_ACCOUNT_URL` con `DefaultAzureCredential`: en el equipo basta `az login` con un usuario que tenga el rol *Storage Blob Data Contributor* sobre la cuenta.

Con los artefactos ya generados (pasos 1 y 2), desde `entrenamiento/`:

```bash
az login
ALMACENAMIENTO=azure \
  AZURE_STORAGE_ACCOUNT_URL=https://stsegurocosto1218.blob.core.windows.net \
  AZURE_STORAGE_CONTAINER=seguro-costo \
  uv run python publicar.py --datos artefactos
```

## Versiones

Todas son `Pipeline` de scikit-learn (`StandardScaler` + `OneHotEncoder` → `LinearRegression`) con el preprocesamiento dentro del ONNX.

| Versión | Papel | Entradas del ONNX | MAE (USD) | R² |
|---|---|---|---|---|
| `v1` | Modelo en producción | age, bmi, children, is_obese, smoker_and_obese, sex, smoker, region, bmi_category | 2.408 | 0,9050 |
| `v2` | Modelo nuevo | v1 + age2 (edad²) + bmi_smoker (IMC × fumador) | 2.276 | 0,9076 |
| `v3-mala` | Bloqueado por la compuerta | age, bmi, children, sex, region (sin fumador) | 9.546 | 0,1349 |

Las características derivadas se calculan en [caracteristicas.py](caracteristicas.py). La API calcula las mismas y le pasa a cada ONNX solo las entradas que declara.

## En el bucket

```
modelos/seguro-costo/<versión>/modelo.onnx
modelos/seguro-costo/<versión>/metadata.json   # entradas, métricas, SHA-256 y versiones de librerías
datos-prueba/v1/prueba.csv
```
