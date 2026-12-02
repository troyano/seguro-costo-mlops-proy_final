"""Descarga del bucket el modelo ONNX del ambiente y, opcionalmente, los datos de prueba.

Lee la referencia al modelo de `config/modelo.env` (MODELO_URI y MODELO_VERSION).
El modelo y los datos NO están en el repositorio: siempre se obtienen del bucket.

Uso (desde la raíz del repositorio):
    uv run --project api python scripts/descargar_artefactos.py            # modelo + datos
    uv run --project api python scripts/descargar_artefactos.py --solo-modelo

Destinos (ignorados por git):
    api/modelo/modelo.onnx      ← lo copia el Dockerfile de la API
    artefactos/prueba.csv       ← lo usan las pruebas de la etapa test

Variables: S3_ENDPOINT_URL (vacía en la nube), AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY,
AWS_DEFAULT_REGION y DATOS_PRUEBA_URI (por defecto s3://<bucket>/datos-prueba/v1/prueba.csv).
"""

import argparse
import hashlib
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import boto3
from botocore.config import Config

RAIZ = Path(__file__).resolve().parent.parent
DESTINO_MODELO = RAIZ / "api" / "modelo" / "modelo.onnx"
DESTINO_PRUEBA = RAIZ / "artefactos" / "prueba.csv"


def leer_env(ruta: Path) -> dict[str, str]:
    """Lee un archivo KEY=VALUE ignorando comentarios y líneas vacías."""
    valores: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            clave, valor = linea.split("=", 1)
            valores[clave.strip()] = valor.strip()
    return valores


def separar_uri(uri: str) -> tuple[str, str]:
    partes = urlparse(uri)
    if partes.scheme != "s3" or not partes.netloc or not partes.path.strip("/"):
        raise SystemExit(f"URI no válida (se espera s3://bucket/clave): {uri}")
    return partes.netloc, partes.path.lstrip("/")


def descargar(s3, uri: str, destino: Path) -> None:  # type: ignore[no-untyped-def]
    bucket, clave = separar_uri(uri)
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        s3.download_file(bucket, clave, str(destino))
    except Exception as error:  # noqa: BLE001 - se informa y se detiene la etapa
        raise SystemExit(f"No se pudo descargar {uri}: {error}") from error
    digest = hashlib.sha256(destino.read_bytes()).hexdigest()[:16]
    print(f"  {uri} -> {destino.relative_to(RAIZ)} ({destino.stat().st_size} bytes, sha256 {digest}…)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--solo-modelo", action="store_true", help="no descarga los datos de prueba")
    args = parser.parse_args()

    config = leer_env(RAIZ / "config" / "modelo.env")
    uri_modelo = config.get("MODELO_URI")
    version = config.get("MODELO_VERSION")
    if not uri_modelo or not version:
        raise SystemExit("config/modelo.env debe definir MODELO_URI y MODELO_VERSION")
    bucket_modelo, _ = separar_uri(uri_modelo)
    uri_prueba = os.environ.get("DATOS_PRUEBA_URI", f"s3://{bucket_modelo}/datos-prueba/v1/prueba.csv")

    endpoint = os.environ.get("S3_ENDPOINT_URL") or None
    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint,
        config=Config(s3={"addressing_style": "path"} if endpoint else {}),
    )

    print(f"Modelo del ambiente: {version} (endpoint: {endpoint or 'proveedor de nube'})")
    descargar(s3, uri_modelo, DESTINO_MODELO)
    if not args.solo_modelo:
        descargar(s3, uri_prueba, DESTINO_PRUEBA)


if __name__ == "__main__":
    sys.exit(main())
