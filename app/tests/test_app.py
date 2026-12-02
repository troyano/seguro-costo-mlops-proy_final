"""Pruebas de la interfaz con streamlit.testing (la API se sustituye por un doble)."""

from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from seguro_ui import client

APP = str(Path(__file__).parents[1] / "src" / "seguro_ui" / "app.py")

SALUD: dict[str, Any] = {"status": "ok", "ambiente": "dev", "version_modelo": "v2"}
RESULTADO: dict[str, Any] = {
    "id": "abc",
    "fecha": "2026-11-05T18:30:00+00:00",
    "costo_estimado": 12345.6,
    "version_modelo": "v2",
    "ambiente": "dev",
    "latencia_ms": 3.2,
}
FILA: dict[str, Any] = {
    "fecha": "2026-11-05T18:30:00+00:00",
    "ambiente": "dev",
    "version_modelo": "v2",
    "id": "abc",
    "age": 40,
    "sex": "female",
    "bmi": 27.3,
    "children": 2,
    "smoker": "yes",
    "region": "northeast",
    "costo_estimado": 12345.6,
    "latencia_ms": 3.2,
}


class Api:
    """Doble de la API: registra lo enviado y permite simular errores."""

    def __init__(self) -> None:
        self.enviados: list[dict[str, Any]] = []
        self.error_predecir: client.ApiError | None = None
        self.caida = False


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Api:
    doble = Api()

    def health(*_: Any, **__: Any) -> dict[str, Any]:
        if doble.caida:
            raise client.ApiUnavailableError("No se pudo conectar con la API.")
        return SALUD

    def predecir(base_url: str, payload: dict[str, Any], **_: Any) -> dict[str, Any]:
        doble.enviados.append(payload)
        if doble.error_predecir:
            raise doble.error_predecir
        return RESULTADO

    def predicciones(*_: Any, **__: Any) -> list[dict[str, Any]]:
        if doble.caida:
            raise client.ApiUnavailableError("No se pudo conectar con la API.")
        return [FILA]

    monkeypatch.setattr(client, "health", health)
    monkeypatch.setattr(client, "predecir", predecir)
    monkeypatch.setattr(client, "predicciones", predicciones)
    return doble


def _app() -> AppTest:
    return AppTest.from_file(APP, default_timeout=30).run()


def test_encabezado_y_tabla_iniciales(api: Api) -> None:
    at = _app()
    assert not at.exception
    html = " ".join(m.value for m in at.markdown)
    assert "Ambiente: dev" in html and "Versión del modelo: v2" in html
    assert "dx-hero" in html and "--dx-blue" in html
    assert [b.label for b in at.button] == ["Estimar costo"]
    assert at.dataframe[0].value["Sexo"][0] == "Mujer"
    assert list(at.dataframe[0].value.columns)[:2] == ["Fecha", "Ambiente"]


def test_exito_envia_valores_del_contrato(api: Api) -> None:
    at = _app()
    at.number_input(key="edad").set_value(40)
    at.selectbox(key="sexo").select("Mujer")
    at.number_input(key="imc").set_value(27.3)
    at.number_input(key="hijos").set_value(2)
    at.selectbox(key="fuma").select("Sí")
    at.selectbox(key="region").select("Noreste")
    at.button[0].click().run()
    assert not at.exception
    assert api.enviados == [
        {
            "age": 40,
            "sex": "female",
            "bmi": 27.3,
            "children": 2,
            "smoker": "yes",
            "region": "northeast",
        }
    ]
    assert at.metric[0].value == "USD 12.345,60"
    assert "Modelo v2 · ambiente dev · latencia 3.2 ms" in at.caption[-1].value
    assert not at.error


def test_422_muestra_mensajes(api: Api) -> None:
    api.error_predecir = client.ApiValidationError(["Edad: Debe ser mayor o igual a 18"])
    at = _app()
    at.button[0].click().run()
    assert not at.exception
    assert "Edad: Debe ser mayor o igual a 18" in at.error[0].value
    assert not at.metric


def test_503_muestra_mensaje_sin_traza(api: Api) -> None:
    texto = "No se pudo registrar la predicción en el almacenamiento."
    api.error_predecir = client.ApiError(texto)
    at = _app()
    at.button[0].click().run()
    assert not at.exception
    assert texto in at.error[0].value
    assert "Traceback" not in at.error[0].value


def test_api_caida_muestra_aviso(api: Api) -> None:
    api.caida = True
    at = _app()
    assert not at.exception
    assert "La API no está disponible" in at.warning[0].value
    assert "No se pudo cargar la tabla" in at.warning[1].value
    assert "API no disponible" in " ".join(m.value for m in at.markdown)
