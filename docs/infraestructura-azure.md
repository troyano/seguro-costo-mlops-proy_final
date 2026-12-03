# Infraestructura en Azure

Decisión de la fase C1: el despliegue en la nube del proyecto se hace en **Azure** (decidido el 1 de diciembre de 2026). La comparación con AWS y Google Cloud y los criterios de la decisión están en [arquitectura.md](arquitectura.md#5-criterios-para-elegir-la-nube).

## Por qué Azure

- **Créditos disponibles:** el equipo tiene una suscripción educativa *Azure for Students* con casi todo su crédito. Todo el proyecto cabe en ella.
- **Sin claves guardadas:** el directorio de Icesi permite registrar aplicaciones, así que GitHub Actions entra a Azure por **OIDC** con credenciales federadas. Las Container Apps acceden al almacenamiento con una **identidad administrada**.
- **El diseño soportó el cambio de proveedor:** Azure Blob no habla la API de S3. Bastó con agregar `AlmacenamientoAzure` al módulo de almacenamiento de la API ([C1a](AVANCES.md)), sin tocar el resto del código.

## Restricción de región

La suscripción rechaza recursos en East US (`RequestDisallowedByAzure`). **Todos los recursos del proyecto van en Brazil South.** El grupo de recursos tiene sus metadatos en East US, lo que no afecta a los recursos que contiene.

## Recursos

| Recurso | Nombre | Detalle |
|---|---|---|
| Grupo de recursos | `rg-seguro-costo` | Contiene todo el proyecto |
| Presupuesto | `presupuesto-seguro-costo` | 20 USD mensuales sobre el grupo, con alertas al 50 % y al 80 % |
| Cuenta de almacenamiento | `stsegurocosto1218` | Brazil South, Estándar, LRS, sin espacio de nombres jerárquico (permite *append blobs*), sin acceso anónimo |
| Contenedor de blobs | `seguro-costo` | Privado. Mismo nombre y mismos prefijos que el bucket local: `modelos/`, `datos-prueba/` y `predicciones/` |
| Registro de aplicación | `github-seguro-costo` | Inquilino único (Icesi), sin secretos de cliente. Es la identidad de GitHub Actions |
| Credenciales federadas | `github-dev`, `github-prod`, `github-pr` | Emisor `https://token.actions.githubusercontent.com`. Sujetos con el formato inmutable de GitHub (dueño y repo identificados también por su Id.): `repo:troyano@6925256/seguro-costo-mlops-proy_final@1480119810:ref:refs/heads/dev`, `…:ref:refs/heads/prod` y `…:pull_request`. Si el workflow usara `environment:`, haría falta otra con sujeto `…:environment:<nombre>` |
| Identidad administrada (asignada por el usuario) | `id-seguro-costo-apps` | Brazil South. La usan las Container Apps para leer y escribir en el blob sin claves (variable `AZURE_CLIENT_ID` con su Id. de cliente) |
| Entorno de Container Apps | `cae-seguro-costo` | Brazil South, plan de consumo, sin Log Analytics |
| Container Apps | `ca-seguro-api-dev`, `ca-seguro-ui-dev`, `ca-seguro-api-prod`, `ca-seguro-ui-prod` | Un par `api` + `ui` por rama, cada uno con su URL HTTPS. Escalan a cero (mín. 0, máx. 1 réplica; 0,25 vCPU y 0,5 GiB) |
| Proveedores de recursos | `Microsoft.App`, `Microsoft.OperationalInsights` | Registrados en la suscripción (necesarios para Container Apps) |

## Endpoints

| Rama | Interfaz | API (Swagger en `/docs`) |
|---|---|---|
| `dev` | https://ca-seguro-ui-dev.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io | https://ca-seguro-api-dev.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io |
| `prod` | https://ca-seguro-ui-prod.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io | https://ca-seguro-api-prod.thankfulground-fbb4bcef.brazilsouth.azurecontainerapps.io |

Las apps escalan a cero: la primera petición después de un rato sin uso tarda unos segundos (arranque en frío).

Variables de las apps:

| App | Variables |
|---|---|
| `ca-seguro-api-<rama>` | `AMBIENTE=<rama>`, `ALMACENAMIENTO=azure`, `AZURE_STORAGE_ACCOUNT_URL=https://stsegurocosto1218.blob.core.windows.net`, `AZURE_STORAGE_CONTAINER=seguro-costo` y `AZURE_CLIENT_ID` (Id. de cliente de `id-seguro-costo-apps`). `MODELO_VERSION` va dentro de la imagen |
| `ca-seguro-ui-<rama>` | `API_URL` (URL de la API de su rama) y `API_TIMEOUT=30`, para tolerar el arranque en frío |

Imágenes: `ghcr.io/troyano/seguro-costo-api` y `ghcr.io/troyano/seguro-costo-ui`, públicas y vinculadas al repositorio (GitHub Actions puede publicar en ellas).

## Permisos (RBAC)

| Quién | Rol | Ámbito |
|---|---|---|
| Alexander | Propietario | Suscripción |
| Eduar | Colaborador | `rg-seguro-costo` |
| `github-seguro-costo` (GitHub Actions) | Colaborador | `rg-seguro-costo` |
| `github-seguro-costo`, Alexander, Eduar, `id-seguro-costo-apps` | Colaborador de datos de Storage Blob | `stsegurocosto1218` |

## Secretos del repositorio

| Secreto | Contenido |
|---|---|
| `AZURE_CLIENT_ID` | Id. de aplicación (cliente) de `github-seguro-costo` |
| `AZURE_TENANT_ID` | Id. del directorio de Icesi |
| `AZURE_SUBSCRIPTION_ID` | Id. de la suscripción *Azure for Students* |

El workflow necesita `permissions: id-token: write` y la acción `azure/login` con esos tres valores. Los valores están en *Settings → Secrets and variables → Actions*, no en el código.

El repositorio usa los *subjects* inmutables de GitHub (`use_immutable_subject: true`): el token OIDC trae `repo:troyano@6925256/seguro-costo-mlops-proy_final@1480119810:…` y no `repo:troyano/seguro-costo-mlops-proy_final:…`. Con el formato por nombre, Azure rechaza el login (`AADSTS700213: No matching federated identity record`). Para ver el prefijo: `gh api repos/troyano/seguro-costo-mlops-proy_final/actions/oidc/customization/sub`.

## Pipeline de CI/CD

[`.github/workflows/ci-cd.yml`](../.github/workflows/ci-cd.yml) ejecuta los mismos scripts que `make` en local:

| Evento | Qué corre |
|---|---|
| push a `dev` o `prod` | `test` → `build/promote` → `smoke`, con despliegue en `ca-seguro-api-<rama>` y `ca-seguro-ui-<rama>` |
| pull request hacia `dev` o `prod` | Solo `test` (compuerta de calidad del modelo) |
| `workflow_dispatch` | Pipeline completo sobre la rama elegida (`dev` o `prod`) |
| Cambios solo en `**.md`, `docs/**` o `LICENSE` | No corre (`paths-ignore`) |

- **test:** login OIDC, descarga del ONNX de `config/modelo.env` y de `prueba.csv` desde el blob, Ruff, mypy y pytest. Las dos pruebas obligatorias del modelo fallan si falta el modelo o si no cumple `config/umbrales.yaml`.
- **build/promote:** `scripts/etapa_build.sh`, publicación en GHCR (`seguro-costo-api:<versión>-<commit>`, `seguro-costo-ui:<commit>` y la etiqueta de la rama), `az containerapp update` de las dos apps de la rama y espera hasta que `/health` reporte la versión nueva.
- **smoke:** `scripts/prueba_humo.py` contra las URLs de la rama.

## Servicios elegidos

| Necesidad | Servicio | Por qué |
|---|---|---|
| Bucket (modelos, datos de prueba, predicciones) | **Blob Storage** | Los *append blobs* agregan una línea a `predicciones_dev.txt` y `predicciones_prod.txt` de forma atómica |
| Imágenes Docker | **GHCR** (GitHub Container Registry) | Gratis. Azure Container Registry Basic cuesta alrededor de 0,167 USD por día |
| Endpoints `dev` y `prod` | **Azure Container Apps**, plan de consumo | Capa gratuita mensual por suscripción (180.000 vCPU-s, 360.000 GiB-s y 2 millones de solicitudes). Con escala a cero, el uso del proyecto queda dentro de ella |

## Uso local con Azure CLI

```bash
az login --tenant <AZURE_TENANT_ID> --use-device-code
az account set --subscription <AZURE_SUBSCRIPTION_ID>
az group show -n rg-seguro-costo -o table

# Publicar los modelos y los datos de prueba en Azure (desde entrenamiento/)
ALMACENAMIENTO=azure \
AZURE_STORAGE_ACCOUNT_URL=https://stsegurocosto1218.blob.core.windows.net \
AZURE_STORAGE_CONTAINER=seguro-costo \
  uv run python publicar.py --datos artefactos

# Etapa test contra Azure (desde la raíz del repo)
ALMACENAMIENTO=azure \
AZURE_STORAGE_ACCOUNT_URL=https://stsegurocosto1218.blob.core.windows.net \
  make test
```
