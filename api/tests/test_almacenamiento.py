"""Pruebas del almacenamiento: en memoria, reintentos de S3 con un cliente falso y,
con la marca `integracion`, contra el bucket real de S3_ENDPOINT_URL (RustFS en local)."""

import io
import os
import urllib.error
import urllib.request
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from botocore.exceptions import ClientError

from seguro_api.almacenamiento import (
    AlmacenamientoMemoria,
    AlmacenamientoS3,
    ErrorAlmacenamiento,
)

# --- En memoria ---


def test_memoria_agrega_lee_y_descarga(tmp_path: Path) -> None:
    a = AlmacenamientoMemoria()
    assert a.leer_texto("x.txt") is None
    a.agregar_linea("x.txt", "uno\n")
    a.agregar_linea("x.txt", "dos ñ\n")
    assert a.leer_texto("x.txt") == "uno\ndos ñ\n"
    a.descargar("x.txt", tmp_path / "sub" / "x.txt")
    assert (tmp_path / "sub" / "x.txt").read_text(encoding="utf-8") == "uno\ndos ñ\n"
    with pytest.raises(ErrorAlmacenamiento):
        a.descargar("no-existe", tmp_path / "y")


def test_memoria_que_falla() -> None:
    a = AlmacenamientoMemoria(fallar=True)
    with pytest.raises(ErrorAlmacenamiento):
        a.agregar_linea("x.txt", "uno\n")
    with pytest.raises(ErrorAlmacenamiento):
        a.leer_texto("x.txt")


# --- S3 con un cliente falso (sin red) ---


def error_s3(codigo: str) -> ClientError:
    return ClientError({"Error": {"Code": codigo, "Message": codigo}}, "PutObject")


class S3Falso:
    """Simula get_object/put_object; los primeros `conflictos` put_object chocan."""

    def __init__(self, conflictos: int, codigo: str = "PreconditionFailed") -> None:
        self.conflictos = conflictos
        self.codigo = codigo
        self.contenido: bytes | None = None
        self.puts: list[dict[str, Any]] = []

    def get_object(self, **kw: Any) -> dict[str, Any]:
        if self.contenido is None:
            raise error_s3("NoSuchKey")
        return {"Body": io.BytesIO(self.contenido), "ETag": '"etag-1"'}

    def put_object(self, **kw: Any) -> dict[str, Any]:
        self.puts.append(kw)
        if self.conflictos > 0:
            self.conflictos -= 1
            raise error_s3(self.codigo)
        self.contenido = kw["Body"]
        return {}


def s3_con(falso: S3Falso) -> AlmacenamientoS3:
    a = AlmacenamientoS3("bucket", endpoint_url="http://localhost:1", espera_inicial_s=0)
    a._s3 = falso  # type: ignore[assignment]
    return a


def test_s3_crea_con_if_none_match_y_luego_usa_if_match() -> None:
    falso = S3Falso(conflictos=0)
    a = s3_con(falso)
    a.agregar_linea("p.txt", "uno\n")
    a.agregar_linea("p.txt", "dos\n")
    assert falso.contenido == b"uno\ndos\n"
    assert falso.puts[0]["IfNoneMatch"] == "*" and "IfMatch" not in falso.puts[0]
    assert falso.puts[1]["IfMatch"] == '"etag-1"' and "IfNoneMatch" not in falso.puts[1]


@pytest.mark.parametrize("codigo", ["PreconditionFailed", "ConditionalRequestConflict"])
def test_s3_reintenta_ante_conflicto(codigo: str) -> None:
    falso = S3Falso(conflictos=5, codigo=codigo)
    s3_con(falso).agregar_linea("p.txt", "uno\n")
    assert len(falso.puts) == 6 and falso.contenido == b"uno\n"


def test_s3_se_rinde_despues_de_5_reintentos() -> None:
    falso = S3Falso(conflictos=99)
    with pytest.raises(ErrorAlmacenamiento, match="5 reintentos"):
        s3_con(falso).agregar_linea("p.txt", "uno\n")
    assert len(falso.puts) == 6


def test_s3_otro_error_no_reintenta() -> None:
    falso = S3Falso(conflictos=1, codigo="AccessDenied")
    with pytest.raises(ErrorAlmacenamiento, match="No se pudo escribir"):
        s3_con(falso).agregar_linea("p.txt", "uno\n")
    assert len(falso.puts) == 1


# --- Integración con el bucket real ---


def _bucket_responde(url: str) -> bool:
    try:
        urllib.request.urlopen(url, timeout=2)
    except urllib.error.HTTPError:
        return True  # responde, aunque sea con un error (403 sin firma)
    except (urllib.error.URLError, OSError, ValueError):
        return False
    return True


@pytest.fixture
def bucket_real() -> Iterator[tuple[AlmacenamientoS3, str]]:
    endpoint = os.environ.get("S3_ENDPOINT_URL", "").strip()
    if not endpoint or not _bucket_responde(endpoint):
        pytest.skip("S3_ENDPOINT_URL no está definida o no responde.")
    almacen = AlmacenamientoS3(os.environ.get("S3_BUCKET", "seguro-costo"), endpoint_url=endpoint)
    # Clave temporal propia: no toca ninguna otra clave del bucket
    clave = f"pruebas-integracion/{uuid.uuid4().hex}.txt"
    try:
        yield almacen, clave
    finally:
        almacen._s3.delete_object(Bucket=almacen._bucket, Key=clave)


@pytest.mark.integracion
def test_integracion_agregar_y_leer(bucket_real: tuple[AlmacenamientoS3, str]) -> None:
    almacen, clave = bucket_real
    assert almacen.leer_texto(clave) is None
    almacen.agregar_linea(clave, "uno\n")
    almacen.agregar_linea(clave, "dos ñ\n")
    assert almacen.leer_texto(clave) == "uno\ndos ñ\n"


@pytest.mark.integracion
def test_integracion_descargar(bucket_real: tuple[AlmacenamientoS3, str], tmp_path: Path) -> None:
    almacen, clave = bucket_real
    almacen.agregar_linea(clave, "contenido\n")
    almacen.descargar(clave, tmp_path / "copia.txt")
    assert (tmp_path / "copia.txt").read_text(encoding="utf-8") == "contenido\n"


@pytest.mark.integracion
def test_integracion_concurrente_no_pierde_lineas(
    bucket_real: tuple[AlmacenamientoS3, str],
) -> None:
    almacen, clave = bucket_real
    n = 20
    with ThreadPoolExecutor(max_workers=n) as hilos:
        list(hilos.map(lambda i: almacen.agregar_linea(clave, f"linea-{i}\n"), range(n)))
    lineas = (almacen.leer_texto(clave) or "").splitlines()
    assert sorted(lineas) == sorted(f"linea-{i}" for i in range(n))
