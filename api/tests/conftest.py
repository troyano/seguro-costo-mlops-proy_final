import os
from collections.abc import Mapping
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from seguro_api.almacenamiento import AlmacenamientoMemoria
from seguro_api.config import Settings
from seguro_api.main import create_app

CLAVE = "predicciones/predicciones_dev.txt"


class ModeloFalso:
    """Modelo determinista para probar la API sin el ONNX: costo = 1000 + 100 * edad."""

    entradas = ["age", "bmi", "smoker"]

    def predecir(self, caracteristicas: Mapping[str, float | str]) -> float:
        return 1000 + 100 * float(caracteristicas["age"]) + 0.004


def artefacto(variable: str) -> Path:
    """Ruta de un artefacto (modelo o datos) tomada de una variable de entorno.

    Si la variable falta o el archivo no existe, la prueba se OMITE; pero si está definida
    REQUIERE_ARTEFACTOS=1 (pipeline), FALLA. Así nunca pasa en silencio sin artefactos.
    """
    valor = os.environ.get(variable, "").strip()
    problema = None
    if not valor:
        problema = f"Falta la variable de entorno {variable}."
    elif not Path(valor).is_file():
        problema = f"No existe el archivo {valor} ({variable})."
    if problema is None:
        return Path(valor)
    if os.environ.get("REQUIERE_ARTEFACTOS") == "1":
        pytest.fail(f"{problema} REQUIERE_ARTEFACTOS=1 exige los artefactos.")
    pytest.skip(problema)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        ambiente="dev", modelo_version="v-prueba", s3_endpoint_url=None, predicciones_clave=""
    )


@pytest.fixture
def almacenamiento() -> AlmacenamientoMemoria:
    return AlmacenamientoMemoria()


@pytest.fixture
def client(settings: Settings, almacenamiento: AlmacenamientoMemoria) -> TestClient:
    return TestClient(create_app(settings, almacenamiento, ModeloFalso()))
