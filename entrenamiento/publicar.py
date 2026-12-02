"""Publica en el bucket los modelos ONNX, su metadata y los datos de prueba.

Uso:
    uv run python publicar.py --datos artefactos

Proveedor según ALMACENAMIENTO:
    s3 (por defecto): S3_BUCKET, S3_ENDPOINT_URL (vacía en la nube), AWS_ACCESS_KEY_ID,
        AWS_SECRET_ACCESS_KEY y AWS_DEFAULT_REGION. Los valores locales están en ../.env.example.
    azure: AZURE_STORAGE_CONTAINER (por defecto seguro-costo) y AZURE_STORAGE_CONNECTION_STRING,
        o AZURE_STORAGE_ACCOUNT_URL con DefaultAzureCredential (por ejemplo, tras `az login`).
        El contenedor debe existir.

Estructura en el bucket (o contenedor):
    modelos/seguro-costo/<version>/modelo.onnx
    modelos/seguro-costo/<version>/metadata.json
    datos-prueba/v1/prueba.csv
"""

import argparse
import os
from collections.abc import Callable
from pathlib import Path

import boto3
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from botocore.config import Config

from entrenar import VERSIONES

PREFIJO_MODELOS = "modelos/seguro-costo"
CLAVE_PRUEBA = "datos-prueba/v1/prueba.csv"

# Sube el archivo `origen` a la clave indicada y devuelve su dirección para el mensaje
Subir = Callable[[Path, str], str]


def subidor_s3() -> Subir:
    bucket = os.environ.get("S3_BUCKET", "seguro-costo")
    endpoint = os.environ.get("S3_ENDPOINT_URL") or None
    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint,
        config=Config(s3={"addressing_style": "path"} if endpoint else {}),
    )

    def subir(origen: Path, clave: str) -> str:
        s3.upload_file(str(origen), bucket, clave)
        return f"s3://{bucket}/{clave}"

    return subir


def subidor_azure() -> Subir:
    nombre = os.environ.get("AZURE_STORAGE_CONTAINER") or "seguro-costo"
    cadena = os.environ.get("AZURE_STORAGE_CONNECTION_STRING", "").strip()
    url = os.environ.get("AZURE_STORAGE_ACCOUNT_URL", "").strip()
    if cadena:
        servicio = BlobServiceClient.from_connection_string(cadena)
    elif url:
        servicio = BlobServiceClient(url, credential=DefaultAzureCredential())
    else:
        raise SystemExit(
            "Falta la conexión a Azure: define AZURE_STORAGE_CONNECTION_STRING "
            "o AZURE_STORAGE_ACCOUNT_URL."
        )
    contenedor = servicio.get_container_client(nombre)

    def subir(origen: Path, clave: str) -> str:
        with origen.open("rb") as archivo:
            contenedor.upload_blob(clave, archivo, overwrite=True)
        return f"azure://{contenedor.account_name}/{nombre}/{clave}"

    return subir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--datos", type=Path, default=Path("artefactos"))
    args = parser.parse_args()

    proveedor = os.environ.get("ALMACENAMIENTO", "s3").strip().lower() or "s3"
    if proveedor not in ("s3", "azure"):
        raise SystemExit(f"ALMACENAMIENTO debe ser s3 o azure (es «{proveedor}»)")

    subidas = [(args.datos / "prueba.csv", CLAVE_PRUEBA)]
    for version in VERSIONES:
        for archivo in ("modelo.onnx", "metadata.json"):
            subidas.append(
                (args.datos / version / archivo, f"{PREFIJO_MODELOS}/{version}/{archivo}")
            )
    for origen, _ in subidas:
        if not origen.exists():
            raise SystemExit(f"No existe {origen}: ejecuta antes preparar_datos.py y entrenar.py")

    subir = subidor_azure() if proveedor == "azure" else subidor_s3()
    for origen, clave in subidas:
        print(f"{subir(origen, clave)}  ({origen.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
