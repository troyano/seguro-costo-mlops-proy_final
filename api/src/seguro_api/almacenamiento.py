"""Único punto de acceso al bucket.

Todo lo que el servicio lee o escribe en el almacenamiento pasa por el protocolo
`Almacenamiento`. Cambiar de nube = agregar otra implementación aquí, sin tocar el resto.

`AlmacenamientoS3` sirve para AWS S3 y para cualquier bucket compatible (RustFS en local),
según `endpoint_url`. Agregar una línea no tiene append nativo en S3: se lee el objeto, se
reescribe con la línea nueva y se usa escritura condicional (If-Match / If-None-Match) para
no perder líneas cuando varias réplicas escriben a la vez.
"""

import random
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

if TYPE_CHECKING:
    from mypy_boto3_s3.client import S3Client

# Códigos con los que S3 rechaza una escritura condicional porque otro escribió antes
CONFLICTOS = {"PreconditionFailed", "ConditionalRequestConflict", "412", "409"}
NO_EXISTE = {"NoSuchKey", "404", "NotFound"}


class ErrorAlmacenamiento(Exception):
    """No se pudo leer o escribir en el almacenamiento."""


class Almacenamiento(Protocol):
    """Operaciones que el servicio necesita del bucket."""

    def descargar(self, clave: str, destino: Path) -> None:
        """Descarga el objeto `clave` al archivo local `destino`."""
        ...

    def leer_texto(self, clave: str) -> str | None:
        """Devuelve el contenido del objeto como texto UTF-8, o None si no existe."""
        ...

    def agregar_linea(self, clave: str, linea: str) -> None:
        """Agrega `linea` al final del objeto (lo crea si no existe)."""
        ...


def _codigo(exc: ClientError) -> str:
    return str(exc.response.get("Error", {}).get("Code", ""))


class AlmacenamientoS3(Almacenamiento):
    """Bucket S3 o compatible (RustFS, MinIO) mediante boto3."""

    def __init__(
        self,
        bucket: str,
        endpoint_url: str | None = None,
        reintentos: int = 5,
        espera_inicial_s: float = 0.05,
    ) -> None:
        self._bucket = bucket
        self._reintentos = reintentos
        self._espera_inicial_s = espera_inicial_s
        config = Config(
            # Los buckets compatibles en local no resuelven subdominios por bucket
            s3={"addressing_style": "path"} if endpoint_url else None,
            retries={"max_attempts": 3, "mode": "standard"},
            connect_timeout=5,
            read_timeout=10,
        )
        # Credenciales y región: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_DEFAULT_REGION
        self._s3: S3Client = boto3.client("s3", endpoint_url=endpoint_url, config=config)

    def descargar(self, clave: str, destino: Path) -> None:
        destino.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._s3.download_file(self._bucket, clave, str(destino))
        except (ClientError, BotoCoreError) as exc:
            raise ErrorAlmacenamiento(
                f"No se pudo descargar s3://{self._bucket}/{clave}: {exc}"
            ) from exc

    def _leer(self, clave: str) -> tuple[bytes, str] | None:
        """Contenido y ETag del objeto, o None si no existe."""
        try:
            r = self._s3.get_object(Bucket=self._bucket, Key=clave)
        except ClientError as exc:
            if _codigo(exc) in NO_EXISTE:
                return None
            raise
        return r["Body"].read(), r["ETag"]

    def leer_texto(self, clave: str) -> str | None:
        try:
            leido = self._leer(clave)
        except (ClientError, BotoCoreError) as exc:
            raise ErrorAlmacenamiento(
                f"No se pudo leer s3://{self._bucket}/{clave}: {exc}"
            ) from exc
        return None if leido is None else leido[0].decode("utf-8")

    def agregar_linea(self, clave: str, linea: str) -> None:
        nueva = linea.encode("utf-8")
        for intento in range(self._reintentos + 1):
            try:
                leido = self._leer(clave)
                if leido is None:
                    # Solo se crea si nadie lo creó mientras tanto
                    self._s3.put_object(Bucket=self._bucket, Key=clave, Body=nueva, IfNoneMatch="*")
                else:
                    contenido, etag = leido
                    # Solo se escribe si nadie lo cambió desde la lectura
                    self._s3.put_object(
                        Bucket=self._bucket, Key=clave, Body=contenido + nueva, IfMatch=etag
                    )
                return
            except ClientError as exc:
                if _codigo(exc) not in CONFLICTOS:
                    raise ErrorAlmacenamiento(
                        f"No se pudo escribir s3://{self._bucket}/{clave}: {exc}"
                    ) from exc
            except BotoCoreError as exc:
                raise ErrorAlmacenamiento(
                    f"No se pudo escribir s3://{self._bucket}/{clave}: {exc}"
                ) from exc
            if intento < self._reintentos:
                # Espera corta creciente, con azar para que los escritores no choquen otra vez
                base = self._espera_inicial_s * 2**intento
                time.sleep(base + random.uniform(0, base))
        raise ErrorAlmacenamiento(
            f"Conflicto de escritura en s3://{self._bucket}/{clave} "
            f"después de {self._reintentos} reintentos."
        )


class AlmacenamientoMemoria(Almacenamiento):
    """Almacenamiento en memoria para las pruebas. `fallar=True` simula un bucket caído."""

    def __init__(self, fallar: bool = False) -> None:
        self.objetos: dict[str, bytes] = {}
        self.fallar = fallar
        self._lock = threading.Lock()

    def _revisar(self) -> None:
        if self.fallar:
            raise ErrorAlmacenamiento("Almacenamiento en memoria configurado para fallar.")

    def descargar(self, clave: str, destino: Path) -> None:
        self._revisar()
        if clave not in self.objetos:
            raise ErrorAlmacenamiento(f"No existe el objeto {clave}.")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(self.objetos[clave])

    def leer_texto(self, clave: str) -> str | None:
        self._revisar()
        contenido = self.objetos.get(clave)
        return None if contenido is None else contenido.decode("utf-8")

    def agregar_linea(self, clave: str, linea: str) -> None:
        self._revisar()
        with self._lock:
            self.objetos[clave] = self.objetos.get(clave, b"") + linea.encode("utf-8")
