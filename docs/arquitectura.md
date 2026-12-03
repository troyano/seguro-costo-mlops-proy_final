# Arquitectura

[Inicio](../README.md) · [Registro de avances](AVANCES.md)

## 1. Qué resuelve el sistema

El sistema despliega de forma automática un modelo de regresión del **costo médico anual** de un asegurado, exportado a **ONNX**. Cuando cambia el modelo o el código en la rama `dev` o `prod`, un pipeline lo prueba, construye las imágenes con el modelo nuevo y actualiza el endpoint de ese ambiente. Cada predicción deja una línea JSON en un archivo de texto del bucket, para monitoreo posterior.

Este documento tiene **dos vistas** de la misma arquitectura:

- **Solución local** (sección 2): todo corre en el equipo con Docker Compose y `make`. Es la que se construye primero, sin cuenta en la nube.
- **Solución en la nube** (secciones 3 a 6): GitHub Actions ejecuta los **mismos scripts** y despliega en un proveedor. La nube elegida en la fase C1 es **Azure** (región Brazil South): Blob Storage para el bucket y Container Apps para los contenedores, con imágenes en GHCR. Se eligió por los créditos educativos disponibles. El cambio de proveedor se resolvió agregando `AlmacenamientoAzure` al módulo de almacenamiento, sin tocar el resto de la API. Las secciones 4 y 5 conservan la comparación de los tres proveedores.

Las dos vistas comparten el código de la API y de la interfaz. Solo cambian el bucket, el registro de imágenes, quién ejecuta los scripts y dónde corren los contenedores.

### Piezas comunes

| Pieza | Papel |
|---|---|
| Bucket compatible con S3 | Guarda los modelos, los datos de prueba y los TXT de predicciones |
| `config/modelo.env` | Versión del modelo que usa la rama y su clave dentro del bucket (`MODELO_CLAVE`), sin el proveedor ni el bucket, que salen del entorno. Cambiar de modelo es un commit en la rama |
| `config/umbrales.yaml` | Compuerta de calidad: MAE ≤ 2.600 y R² ≥ 0,88 |
| `api` | FastAPI y `onnxruntime`. Endpoints `GET /health`, `POST /predecir` y `GET /predicciones` |
| `ui` | Streamlit. Llama a la API del mismo ambiente |
| Módulo de almacenamiento | `api/src/seguro_api/almacenamiento.py`: único punto de acceso al bucket |

Contenido del bucket:

```text
modelos/seguro-costo/<versión>/modelo.onnx
modelos/seguro-costo/<versión>/metadata.json
datos-prueba/v1/prueba.csv
predicciones/predicciones_dev.txt
predicciones/predicciones_prod.txt
```

Versiones del modelo: `v1` (en producción), `v2` (nueva) y `v3-mala` (la compuerta de calidad la bloquea).

### Módulo de almacenamiento

El código de la API no habla con el bucket en ningún otro lugar. El módulo expone tres operaciones:

| Operación | Uso |
|---|---|
| Descargar | Baja un objeto a un archivo (por ejemplo, el `.onnx`) |
| Leer texto | Lee un objeto de texto y devuelve su contenido y su ETag |
| Agregar línea | Agrega una línea al TXT sin perder escrituras simultáneas: en S3, escritura condicional (`If-Match`) y reintento; en Azure, un *append blob* |

La variable `ALMACENAMIENTO` elige la implementación (función `crear_almacenamiento`); el resto de la API no cambia:

- `s3` (por defecto): **API de S3** con `endpoint_url` configurable. Sirve para RustFS en local y para un bucket S3 en la nube.
- `azure`: **Azure Blob Storage** con su SDK (`azure-storage-blob`). Se autentica con `AZURE_STORAGE_CONNECTION_STRING` (Azurite en local o un secreto) o, si no está, con `AZURE_STORAGE_ACCOUNT_URL` y `DefaultAzureCredential` (identidad administrada, `az login` u OIDC).

`scripts/descargar_artefactos.py` usa el mismo módulo, así que el pipeline también tiene un solo punto de acceso al bucket.

## 2. Solución local

```mermaid
flowchart LR
    DEV(["Desarrollador"])
    USER(["Usuario"])

    subgraph MAKE["make: etapas del pipeline"]
        direction LR
        T["make test<br/>MAE y R2 contra umbrales"] --> B["make build<br/>baja el ONNX y construye imagenes"] --> P["make promote<br/>despliega en dev"] --> S["make smoke<br/>/health, predecir y TXT"]
    end

    ENT["make entrenar<br/>publica v1, v2 y v3-mala"]

    subgraph COMPOSE["Docker Compose"]
        direction TB
        INIT["bucket-init<br/>AWS CLI, crea el bucket"]
        BUCKET[("bucket<br/>RustFS 1.0.7<br/>API S3 :9100 · consola :9101")]
        API["api<br/>FastAPI + onnxruntime :8000"]
        UI["ui<br/>Streamlit :8501"]
        INIT -. "crea" .-> BUCKET
        UI -- "HTTP" --> API
        API -- "almacenamiento.py<br/>get, put If-Match" --> BUCKET
    end

    ENV["config/modelo.env<br/>config/umbrales.yaml"]

    DEV -- "make pipeline" --> MAKE
    DEV -- "make entrenar" --> ENT
    ENT -- "publica modelos y prueba.csv" --> BUCKET
    ENV -. "modelo del ambiente" .-> B
    ENV -. "umbrales" .-> T
    T -- "baja modelo y prueba.csv" --> BUCKET
    B -- "baja el ONNX" --> BUCKET
    P -- "levanta api y ui" --> COMPOSE
    S -- "verifica" --> API
    S -- "lee la linea nueva" --> BUCKET
    USER -- "navegador" --> UI

    classDef etapa fill:#eef4ff,stroke:#3b5b9a,color:#111
    classDef servicio fill:#e8f6ec,stroke:#2e7d4f,color:#111
    classDef dato fill:#f4f4f4,stroke:#777,color:#111
    classDef actor fill:#fff4d6,stroke:#b07d00,color:#111
    class T,B,P,S,ENT etapa
    class API,UI,INIT servicio
    class BUCKET,ENV dato
    class DEV,USER actor
```

### Cómo leer el diagrama

- **Amarillo:** las personas. El desarrollador ejecuta `make`; el usuario final usa la interfaz en el navegador.
- **Azul:** las etapas de `make`. `make pipeline` encadena `test` → `build` → `promote` → `smoke`. `make entrenar` queda **fuera del pipeline**: solo publica los modelos y los datos de prueba en el bucket.
- **Verde:** los servicios de Docker Compose. `bucket-init` crea el bucket una vez y termina.
- **Gris:** los datos. El bucket es la única fuente de modelos; `config/` dice cuál usar y con qué umbrales.
- **Línea continua:** flujo de datos o llamadas. **Línea punteada:** lectura de configuración o creación.
- **Flujo de una predicción:** usuario → `ui` → `api` → `onnxruntime` → una línea JSON en `predicciones/predicciones_dev.txt` del bucket. El detalle está en la [sección 7](#7-secuencia-de-una-predicción).
- Local hay **un solo ambiente** (`dev`).

### Componentes

| Componente | Puerto | Imagen | Papel |
|---|---|---|---|
| `bucket` | 9100 (API S3), 9101 (consola web) | `rustfs/rustfs:1.0.7` | Bucket compatible con S3. Reemplaza a MinIO, que ya no publica imágenes. Soporta escritura condicional `If-Match` |
| `bucket-init` | no expone | `amazon/aws-cli:2.43.1` | Crea el bucket `seguro-costo` si no existe y termina |
| `api` | 8000 | Construida desde `api/` (sin scikit-learn) | Carga el ONNX con `onnxruntime`, responde `/health`, `/predecir` y `/predicciones`, y registra cada predicción |
| `ui` | 8501 | Construida desde `app/` | Formulario con los 6 datos del asegurado; muestra el costo estimado, la versión del modelo y el ambiente |
| `make` | no aplica | no aplica | Ejecuta los scripts de `scripts/`: `test`, `build`, `promote`, `smoke` y `pipeline`. `make entrenar` publica los modelos |

## 3. Solución en la nube (Azure)

```mermaid
flowchart LR
    DEV(["Desarrollador"])
    USER(["Usuario"])

    subgraph GH["GitHub"]
        direction TB
        FEAT["rama de feature"] -- "PR" --> RDEV["rama dev"]
        RDEV -- "PR dev a prod" --> RPROD["rama prod<br/>protegida"]
        subgraph ACT["GitHub Actions: push a dev o prod"]
            direction LR
            JT["job test<br/>baja modelo y prueba.csv<br/>MAE ≤ 2600 y R2 ≥ 0,88"] --> JB["job build/promote<br/>baja el ONNX, construye,<br/>publica en GHCR y<br/>az containerapp update"] --> JS["job smoke<br/>/health, predecir y TXT"]
        end
        RDEV -- "push" --> ACT
        RPROD -- "push" --> ACT
        REG[("GHCR<br/>seguro-costo-api y seguro-costo-ui")]
    end

    subgraph CLOUD["Azure, Brazil South (rg-seguro-costo)"]
        direction TB
        SVCD["Container Apps dev<br/>ca-seguro-api-dev + ca-seguro-ui-dev"]
        SVCP["Container Apps prod<br/>ca-seguro-api-prod + ca-seguro-ui-prod"]
        BUCKET[("Blob Storage stsegurocosto1218<br/>contenedor seguro-costo:<br/>modelos, datos-prueba, predicciones")]
        OIDC["Entra ID: github-seguro-costo<br/>credenciales federadas OIDC"]
        MI["Identidad administrada<br/>id-seguro-costo-apps"]
        SVCD -- "almacenamiento.py" --> BUCKET
        SVCP -- "almacenamiento.py" --> BUCKET
        MI -. "acceso sin claves" .-> SVCD
        MI -. "acceso sin claves" .-> SVCP
    end

    REG -- "imagen" --> SVCD
    REG -- "imagen" --> SVCP

    DEV --> FEAT
    JT -- "lee" --> BUCKET
    JB -- "lee el ONNX" --> BUCKET
    JB -- "publica imagenes" --> REG
    JB -- "actualiza el servicio del ambiente" --> SVCD
    JB -- "actualiza el servicio del ambiente" --> SVCP
    JS -- "verifica" --> SVCD
    JS -- "verifica" --> SVCP
    OIDC -. "token de corta duracion" .-> ACT
    USER -- "endpoint dev" --> SVCD
    USER -- "endpoint prod" --> SVCP

    classDef etapa fill:#eef4ff,stroke:#3b5b9a,color:#111
    classDef servicio fill:#e8f6ec,stroke:#2e7d4f,color:#111
    classDef dato fill:#f4f4f4,stroke:#777,color:#111
    classDef actor fill:#fff4d6,stroke:#b07d00,color:#111
    classDef rama fill:#f3ecff,stroke:#6b4aa0,color:#111
    class JT,JB,JS etapa
    class SVCD,SVCP servicio
    class REG,BUCKET,OIDC,MI dato
    class DEV,USER actor
    class FEAT,RDEV,RPROD rama
```

### Cómo leer el diagrama

- **Morado:** las ramas. Las features entran por PR a `dev`; al final un PR `dev → prod`. `prod` es la rama principal y solo recibe cambios por PR.
- **Azul:** los jobs de GitHub Actions, que ejecutan **los mismos scripts** que `make` en local. Un push a `dev` o a `prod` dispara el flujo; la rama decide el ambiente.
  1. `test`: baja el modelo (el que indica `config/modelo.env`) y `prueba.csv` del bucket, y verifica que el modelo responda con entradas definidas y cumpla MAE ≤ 2.600 y R² ≥ 0,88. Si falla, el flujo se detiene (así se bloquea `v3-mala`).
  2. `build/promote`: baja el ONNX, construye las imágenes `api` y `ui`, las publica en el registro y actualiza el servicio del ambiente.
  3. `smoke`: comprueba `/health` con la versión esperada, hace una predicción y verifica la línea nueva en el TXT.
- **Verde:** un par de Container Apps por ambiente (`api` y `ui`), cada uno con su URL HTTPS. Los dos ambientes usan el mismo contenedor de Blob Storage y escriben en su propio TXT (`predicciones_dev.txt` o `predicciones_prod.txt`, *append blobs*). Escalan a cero cuando no hay tráfico.
- **Gris:** el registro de imágenes (GHCR, en GitHub), el bucket y las identidades. GitHub Actions entra a Azure por OIDC con un token de corta duración, y las Container Apps leen y escriben en el blob con una identidad administrada. No hay claves guardadas en ningún lado.
- El workflow es [`.github/workflows/ci-cd.yml`](../.github/workflows/ci-cd.yml). Los recursos, permisos, endpoints y secretos están en [infraestructura-azure.md](infraestructura-azure.md).
- Los servicios equivalentes en AWS y Google Cloud están en la sección siguiente.

## 4. Correspondencia por proveedor

Cada pieza tiene un servicio equivalente en los tres proveedores candidatos. La columna de Azure marca en **negrita** lo que se usa en el proyecto.

| Pieza | AWS | Google Cloud | Azure |
|---|---|---|---|
| Bucket | Amazon S3 | Cloud Storage | **Blob Storage** |
| Registro de imágenes | Amazon ECR | Artifact Registry | Azure Container Registry. Se usa **GHCR** (GitHub), que es gratis y no depende de la nube |
| Ejecución del contenedor | Amazon ECS sobre una EC2, o AWS App Runner | Cloud Run | **Azure Container Apps** (plan de consumo) o App Service |
| Credenciales de GitHub Actions (OIDC) | Proveedor OIDC de IAM y un rol de IAM que GitHub asume | Workload Identity Federation | **Credencial federada en una aplicación de Microsoft Entra ID** |
| Compatibilidad con la API de S3 | Nativa | Interoperabilidad con S3 mediante claves HMAC | No. Blob Storage necesita su propio SDK |
| Efecto en el módulo de almacenamiento | Ninguno: cambia `endpoint_url` y las credenciales | Ninguno si se usa la interoperabilidad (con claves HMAC, que son llaves guardadas) | Implementación propia con el SDK de Azure Blob: `AlmacenamientoAzure`, con `ALMACENAMIENTO=azure` (ya implementada) |
| Costo en el proyecto | No evaluado (el equipo no tenía créditos) | No evaluado | Crédito educativo *Azure for Students*. Container Apps tiene una capa gratuita mensual que cubre el uso con escala a cero. Presupuesto de 20 USD/mes con alertas |

Notas:

- En Google Cloud, la interoperabilidad con S3 usa claves HMAC, que son llaves de larga duración. Si se quisiera evitarlas, habría que escribir una implementación del módulo con el SDK de Cloud Storage.
- El registro de predicciones necesita agregar líneas sin perder escrituras simultáneas. En S3 se usa la escritura condicional (`If-Match`). En Azure no hace falta: el TXT es un *append blob* y Azure agrega cada bloque de forma atómica (`Append Block`), sin leer ni reintentar. Probado contra Azurite, el emulador oficial.

## 5. Criterios para elegir la nube

La elección fue la decisión **D3** del plan del equipo, tomada en la fase C1: **Azure**. La tabla muestra cómo quedó cada criterio.

| Criterio | Qué se evalúa | Resultado con Azure |
|---|---|---|
| Costo y free tier | Que haya capa gratuita o crédito suficiente para bucket, registro y dos servicios durante el proyecto, con una alarma de presupuesto desde el primer día | Crédito educativo disponible, capa gratuita de Container Apps y alertas de presupuesto al 50 % y 80 % |
| Compatibilidad con la API de S3 y con la escritura condicional del TXT | Si el bucket acepta el código actual sin cambios y respeta `If-Match` (412 cuando el objeto cambió) | No habla S3: se agregó `AlmacenamientoAzure`. El *append blob* resuelve la concurrencia sin reintentos |
| Esfuerzo de despliegue desde GitHub Actions | Cuántos pasos y acciones hacen falta para publicar la imagen y actualizar el servicio de cada ambiente | `docker push` a GHCR y un `az containerapp update` por app |
| Autenticación sin llaves (OIDC) | Si GitHub Actions puede autenticarse con tokens de corta duración, sin secretos de larga duración | Sí: credenciales federadas en Entra ID e identidad administrada para las apps |
| Cercanía a lo visto en el curso | El docente sugirió ECR y ECS sobre una EC2; cuanto más cerca de eso, menos riesgo de tropiezos | Misma idea (registro + servicio de contenedores), con servicios equivalentes de Azure |
| Facilidad para mostrarlo en la demo | Qué tan claro se ve el bucket, el registro y los dos endpoints en la consola, y cuánto tarda cada despliegue | Todo en un grupo de recursos. Un despliegue completo tarda unos 4 a 5 minutos |

## 6. Qué cambia al pasar de local a la nube

El **código de la API y de la interfaz no cambia**. Lo que cambia es configuración e infraestructura.

| Aspecto | Local | Nube |
|---|---|---|
| Endpoint del bucket y credenciales | `S3_ENDPOINT_URL=http://localhost:9100` y claves locales de RustFS | En Azure: `ALMACENAMIENTO=azure`, `AZURE_STORAGE_ACCOUNT_URL` y credenciales por OIDC o identidad administrada. En otro proveedor: su endpoint y sus credenciales |
| Registro de imágenes | Imágenes locales de Docker, sin registro | GHCR (`ghcr.io/troyano/seguro-costo-api` y `seguro-costo-ui`) |
| Paso `promote` | Levanta `api` y `ui` con Docker Compose | `az containerapp update` de `ca-seguro-api-<rama>` y `ca-seguro-ui-<rama>` con la imagen nueva |
| Quién ejecuta los scripts | La persona, con `make` | GitHub Actions, con los mismos scripts de `scripts/` |
| Ambientes | Uno solo (`dev`) | Un endpoint por rama: `dev` y `prod` |

## 7. Secuencia de una predicción

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant UI as ui (Streamlit)
    participant API as api (FastAPI)
    participant ORT as onnxruntime
    participant ALM as almacenamiento.py
    participant B as Bucket

    U->>UI: Llena el formulario y envía
    UI->>API: POST /predecir
    API->>ORT: Entradas del asegurado
    ORT-->>API: Costo anual estimado
    API->>ALM: Agregar línea de predicción
    loop Hasta agregar la línea (máximo 5 reintentos)
        ALM->>B: GET predicciones_ambiente.txt
        B-->>ALM: Contenido y ETag
        ALM->>B: PUT con If-Match (ETag)
        alt El archivo no cambió
            B-->>ALM: 200 OK
        else Otra escritura se adelantó
            B-->>ALM: 412 Precondition Failed
            Note over ALM: Vuelve a leer y reintenta
        end
    end
    ALM-->>API: Línea registrada
    API-->>UI: Costo, versión del modelo y ambiente
    UI-->>U: Muestra el resultado
```

Puntos clave:

- El modelo se carga una vez al iniciar la API; cada petición solo ejecuta `onnxruntime`.
- En S3 (el diagrama), el TXT se actualiza con **leer, agregar y escribir condicionalmente**: si dos instancias escriben a la vez, la segunda recibe 412, relee el archivo y reintenta. Así no se pierden líneas.
- En Azure, el TXT es un *append blob*: el paso 6 se reduce a crear el blob si no existe (`If-None-Match: *`) y a un `Append Block`, que Azure aplica de forma atómica. No hay lectura previa ni reintentos.
- La respuesta incluye la versión del modelo y el ambiente, que es lo que verifica la etapa `smoke`.
