"""Descarga del bucket el modelo ONNX del ambiente y, opcionalmente, los datos de prueba.

Lee la referencia al modelo de `config/modelo.env` (MODELO_VERSION y MODELO_CLAVE).
El modelo y los datos NO están en el repositorio: siempre se obtienen del bucket.

El acceso al bucket pasa por el módulo de almacenamiento de la API
(`seguro_api.almacenamiento`), el mismo que usa el servicio: un solo punto de acceso.

Uso (desde la raíz del repositorio):
    uv run --project api python scripts/descargar_artefactos.py            # modelo + datos
    uv run --project api python scripts/descargar_artefactos.py --solo-modelo

Destinos (ignorados por git):
    api/modelo/modelo.onnx      ← lo copia el Dockerfile de la API
    artefactos/prueba.csv       ← lo usan las pruebas de la etapa test

Variables:
    ALMACENAMIENTO      s3 (por defecto) o azure
    S3 (RustFS en local): S3_BUCKET, S3_ENDPOINT_URL (vacía en la nube), AWS_ACCESS_KEY_ID,
        AWS_SECRET_ACCESS_KEY y AWS_DEFAULT_REGION
    Azure: AZURE_STORAGE_CONTAINER y AZURE_STORAGE_CONNECTION_STRING, o
        AZURE_STORAGE_ACCOUNT_URL con DefaultAzureCredential (az login, OIDC)
    DATOS_PRUEBA_CLAVE  por defecto datos-prueba/v1/prueba.csv
"""

import argparse
import hashlib
import os
import sys
from pathlib import Path

from seguro_api.almacenamiento import Almacenamiento, ErrorAlmacenamiento, crear_almacenamiento
from seguro_api.config import Settings

RAIZ = Path(__file__).resolve().parent.parent
DESTINO_MODELO = RAIZ / "api" / "modelo" / "modelo.onnx"
DESTINO_PRUEBA = RAIZ / "artefactos" / "prueba.csv"
CLAVE_PRUEBA = "datos-prueba/v1/prueba.csv"


def leer_env(ruta: Path) -> dict[str, str]:
    """Lee un archivo KEY=VALUE ignorando comentarios y líneas vacías."""
    valores: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            clave, valor = linea.split("=", 1)
            valores[clave.strip()] = valor.strip()
    return valores


def origen(settings: Settings) -> str:
    """Descripción del bucket o contenedor para los mensajes."""
    if settings.almacenamiento == "azure":
        return f"Azure Blob, contenedor {settings.azure_storage_container}"
    return f"S3, bucket {settings.s3_bucket} en {settings.s3_endpoint_url or 'el proveedor de nube'}"


def descargar(almacen: Almacenamiento, clave: str, destino: Path) -> None:
    try:
        almacen.descargar(clave, destino)
    except ErrorAlmacenamiento as error:
        raise SystemExit(str(error)) from error
    digest = hashlib.sha256(destino.read_bytes()).hexdigest()[:16]
    print(f"  {clave} -> {destino.relative_to(RAIZ)} ({destino.stat().st_size} bytes, sha256 {digest}…)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--solo-modelo", action="store_true", help="no descarga los datos de prueba")
    args = parser.parse_args()

    config = leer_env(RAIZ / "config" / "modelo.env")
    clave_modelo = config.get("MODELO_CLAVE")
    version = config.get("MODELO_VERSION")
    if not clave_modelo or not version:
        raise SystemExit("config/modelo.env debe definir MODELO_VERSION y MODELO_CLAVE")
    clave_prueba = os.environ.get("DATOS_PRUEBA_CLAVE") or CLAVE_PRUEBA

    settings = Settings()
    try:
        almacen = crear_almacenamiento(settings)
    except ErrorAlmacenamiento as error:
        raise SystemExit(str(error)) from error

    print(f"Modelo del ambiente: {version} ({origen(settings)})")
    descargar(almacen, clave_modelo, DESTINO_MODELO)
    if not args.solo_modelo:
        descargar(almacen, clave_prueba, DESTINO_PRUEBA)


if __name__ == "__main__":
    sys.exit(main())
