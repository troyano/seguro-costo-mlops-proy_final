"""Publica en el bucket los modelos ONNX, su metadata y los datos de prueba.

Uso:
    uv run python publicar.py --datos artefactos

Variables de entorno: S3_BUCKET, S3_ENDPOINT_URL (vacía en la nube), AWS_ACCESS_KEY_ID,
AWS_SECRET_ACCESS_KEY y AWS_DEFAULT_REGION. Los valores locales están en ../.env.example.

Estructura en el bucket:
    modelos/seguro-costo/<version>/modelo.onnx
    modelos/seguro-costo/<version>/metadata.json
    datos-prueba/v1/prueba.csv
"""

import argparse
import os
from pathlib import Path

import boto3
from botocore.config import Config

from entrenar import VERSIONES

PREFIJO_MODELOS = "modelos/seguro-costo"
CLAVE_PRUEBA = "datos-prueba/v1/prueba.csv"


def cliente_s3():  # type: ignore[no-untyped-def]
    endpoint = os.environ.get("S3_ENDPOINT_URL") or None
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        config=Config(s3={"addressing_style": "path"} if endpoint else {}),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--datos", type=Path, default=Path("artefactos"))
    args = parser.parse_args()

    bucket = os.environ.get("S3_BUCKET", "seguro-costo")
    s3 = cliente_s3()

    subidas = [(args.datos / "prueba.csv", CLAVE_PRUEBA)]
    for version in VERSIONES:
        for archivo in ("modelo.onnx", "metadata.json"):
            subidas.append(
                (args.datos / version / archivo, f"{PREFIJO_MODELOS}/{version}/{archivo}")
            )

    for origen, clave in subidas:
        if not origen.exists():
            raise SystemExit(f"No existe {origen}: ejecuta antes preparar_datos.py y entrenar.py")
        s3.upload_file(str(origen), bucket, clave)
        print(f"s3://{bucket}/{clave}  ({origen.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
