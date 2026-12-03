"""Pruebas de `AlmacenamientoAzure`, de la fábrica `crear_almacenamiento` y de su
configuración. Las de la marca `integracion_azure` usan Azurite (o una cuenta real) con
AZURE_STORAGE_CONNECTION_STRING; se omiten si no está definida o no responde."""

import os
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from azure.core.exceptions import ResourceExistsError, ServiceRequestError
from fastapi.testclient import TestClient
from pydantic import ValidationError

from seguro_api.almacenamiento import (
    AlmacenamientoAzure,
    AlmacenamientoS3,
    ErrorAlmacenamiento,
    crear_almacenamiento,
)
from seguro_api.config import Settings
from seguro_api.main import create_app
from tests.conftest import ModeloFalso

# Cadena de conexión pública de desarrollo de Azurite (documentada por Microsoft, no es secreta)
AZURITE = (
    "DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;"
    "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
    "BlobEndpoint=http://127.0.0.1:1/devstoreaccount1;"
)

# --- Configuración ---


@pytest.fixture
def entorno_limpio(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Quita del entorno las variables de almacenamiento para que no afecten la prueba."""
    for variable in (
        "ALMACENAMIENTO",
        "AZURE_STORAGE_CONTAINER",
        "AZURE_STORAGE_CONNECTION_STRING",
        "AZURE_STORAGE_ACCOUNT_URL",
    ):
        monkeypatch.delenv(variable, raising=False)
    return monkeypatch


def test_config_por_defecto_es_s3(entorno_limpio: pytest.MonkeyPatch) -> None:
    s = Settings()
    assert s.almacenamiento == "s3"
    assert s.azure_storage_container == "seguro-costo"
    assert s.azure_storage_connection_string is None
    assert s.azure_storage_account_url is None


def test_config_azure_desde_el_entorno(entorno_limpio: pytest.MonkeyPatch) -> None:
    entorno_limpio.setenv("ALMACENAMIENTO", " Azure ")
    entorno_limpio.setenv("AZURE_STORAGE_CONTAINER", "otro")
    entorno_limpio.setenv("AZURE_STORAGE_CONNECTION_STRING", AZURITE)
    entorno_limpio.setenv("AZURE_STORAGE_ACCOUNT_URL", "  ")
    s = Settings()
    assert s.almacenamiento == "azure"
    assert s.azure_storage_container == "otro"
    assert s.azure_storage_connection_string is not None
    assert s.azure_storage_connection_string.get_secret_value() == AZURITE
    assert AZURITE not in repr(s)  # la cadena de conexión no se filtra en logs
    assert s.azure_storage_account_url is None


def test_config_cadena_vacia_es_none(entorno_limpio: pytest.MonkeyPatch) -> None:
    entorno_limpio.setenv("AZURE_STORAGE_CONNECTION_STRING", "")
    assert Settings().azure_storage_connection_string is None


def test_config_proveedor_desconocido(entorno_limpio: pytest.MonkeyPatch) -> None:
    entorno_limpio.setenv("ALMACENAMIENTO", "gcs")
    with pytest.raises(ValidationError, match="almacenamiento"):
        Settings()


# --- Fábrica ---


def test_fabrica_s3_por_defecto(entorno_limpio: pytest.MonkeyPatch) -> None:
    almacen = crear_almacenamiento(Settings(s3_bucket="b", s3_endpoint_url="http://localhost:1"))
    assert isinstance(almacen, AlmacenamientoS3)
    assert almacen._bucket == "b"


def test_fabrica_azure_con_cadena_de_conexion(entorno_limpio: pytest.MonkeyPatch) -> None:
    entorno_limpio.setenv("AZURE_STORAGE_CONNECTION_STRING", AZURITE)
    entorno_limpio.setenv("AZURE_STORAGE_ACCOUNT_URL", "https://ignorada.blob.core.windows.net")
    almacen = crear_almacenamiento(Settings(almacenamiento="azure"))
    assert isinstance(almacen, AlmacenamientoAzure)
    # La cadena de conexión tiene prioridad sobre la URL de la cuenta
    assert almacen._contenedor.account_name == "devstoreaccount1"
    assert almacen._contenedor.container_name == "seguro-costo"


def test_fabrica_azure_con_url_de_la_cuenta(entorno_limpio: pytest.MonkeyPatch) -> None:
    entorno_limpio.setenv("AZURE_STORAGE_ACCOUNT_URL", "https://cuenta.blob.core.windows.net")
    almacen = crear_almacenamiento(Settings(almacenamiento="azure"))
    assert isinstance(almacen, AlmacenamientoAzure)
    assert almacen._contenedor.url == "https://cuenta.blob.core.windows.net/seguro-costo"


def test_fabrica_azure_sin_conexion_falla(entorno_limpio: pytest.MonkeyPatch) -> None:
    with pytest.raises(ErrorAlmacenamiento, match="AZURE_STORAGE_CONNECTION_STRING"):
        crear_almacenamiento(Settings(almacenamiento="azure"))


# --- Azure sin servicio: los errores se convierten en ErrorAlmacenamiento (API → 503) ---


def test_azure_caido_lanza_error_almacenamiento(tmp_path: Path) -> None:
    almacen = AlmacenamientoAzure("seguro-costo", connection_string=AZURITE, reintentos=0)
    with pytest.raises(ErrorAlmacenamiento, match="No se pudo escribir azure://"):
        almacen.agregar_linea("p.txt", "uno\n")
    with pytest.raises(ErrorAlmacenamiento, match="No se pudo leer"):
        almacen.leer_texto("p.txt")
    with pytest.raises(ErrorAlmacenamiento, match="No se pudo descargar"):
        almacen.descargar("m.onnx", tmp_path / "m.onnx")
    assert not (tmp_path / "m.onnx").exists()


# --- Integración con Azurite ---


@pytest.fixture
def azure_real() -> Iterator[tuple[AlmacenamientoAzure, str]]:
    cadena = os.environ.get("AZURE_STORAGE_CONNECTION_STRING", "").strip()
    if not cadena:
        pytest.skip("AZURE_STORAGE_CONNECTION_STRING no está definida.")
    contenedor = os.environ.get("AZURE_STORAGE_CONTAINER", "seguro-costo")
    almacen = AlmacenamientoAzure(contenedor, connection_string=cadena, reintentos=0)
    try:
        almacen._contenedor.create_container()  # en Azurite no existe al empezar
    except ResourceExistsError:
        pass
    except ServiceRequestError:
        pytest.skip("Azure Blob (AZURE_STORAGE_CONNECTION_STRING) no responde.")
    # Prefijo temporal propio: no toca ninguna otra clave del contenedor
    prefijo = f"pruebas-integracion/{uuid.uuid4().hex}"
    try:
        yield almacen, prefijo
    finally:
        for blob in almacen._contenedor.list_blobs(name_starts_with=prefijo):
            almacen._contenedor.delete_blob(blob.name)


@pytest.mark.integracion_azure
def test_azure_crea_append_blob_y_agrega(azure_real: tuple[AlmacenamientoAzure, str]) -> None:
    almacen, prefijo = azure_real
    clave = f"{prefijo}/p.txt"
    assert almacen.leer_texto(clave) is None
    almacen.agregar_linea(clave, "uno\n")
    almacen.agregar_linea(clave, "dos ñ\n")
    assert almacen.leer_texto(clave) == "uno\ndos ñ\n"
    propiedades = almacen._contenedor.get_blob_client(clave).get_blob_properties()
    assert propiedades.blob_type == "AppendBlob"


@pytest.mark.integracion_azure
def test_azure_concurrente_no_pierde_lineas(azure_real: tuple[AlmacenamientoAzure, str]) -> None:
    almacen, prefijo = azure_real
    clave = f"{prefijo}/concurrente.txt"
    n = 20
    with ThreadPoolExecutor(max_workers=n) as hilos:
        list(hilos.map(lambda i: almacen.agregar_linea(clave, f"linea-{i}\n"), range(n)))
    lineas = (almacen.leer_texto(clave) or "").splitlines()
    assert sorted(lineas) == sorted(f"linea-{i}" for i in range(n))


@pytest.mark.integracion_azure
def test_azure_descargar(azure_real: tuple[AlmacenamientoAzure, str], tmp_path: Path) -> None:
    almacen, prefijo = azure_real
    clave = f"{prefijo}/modelo.onnx"
    contenido = bytes(range(256)) * 10
    almacen._contenedor.upload_blob(clave, contenido)
    almacen.descargar(clave, tmp_path / "sub" / "modelo.onnx")
    assert (tmp_path / "sub" / "modelo.onnx").read_bytes() == contenido
    with pytest.raises(ErrorAlmacenamiento, match="No se pudo descargar"):
        almacen.descargar(f"{prefijo}/no-existe.onnx", tmp_path / "otro.onnx")


@pytest.mark.integracion_azure
def test_azure_block_blob_existente_falla_claro(
    azure_real: tuple[AlmacenamientoAzure, str],
) -> None:
    almacen, prefijo = azure_real
    clave = f"{prefijo}/subido-a-mano.txt"
    almacen._contenedor.upload_blob(clave, b"linea vieja\n")  # block blob
    with pytest.raises(ErrorAlmacenamiento, match="no es un append blob"):
        almacen.agregar_linea(clave, "nueva\n")
    assert almacen.leer_texto(clave) == "linea vieja\n"


@pytest.mark.integracion_azure
def test_api_registra_y_lee_en_azure(azure_real: tuple[AlmacenamientoAzure, str]) -> None:
    almacen, prefijo = azure_real
    ajustes = Settings(almacenamiento="azure", predicciones_clave=f"{prefijo}/predicciones.txt")
    with TestClient(create_app(ajustes, almacen, ModeloFalso())) as cliente:
        entrada = {
            "age": 40,
            "sex": "female",
            "bmi": 27.5,
            "children": 2,
            "smoker": "no",
            "region": "southeast",
        }
        ids = [cliente.post("/predecir", json=entrada).json()["id"] for _ in range(3)]
        assert [p["id"] for p in cliente.get("/predicciones").json()] == ids[::-1]
