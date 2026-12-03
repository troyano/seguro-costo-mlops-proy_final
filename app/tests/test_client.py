"""Pruebas del cliente HTTP con transporte simulado."""

import httpx
import pytest

from seguro_ui import client
from seguro_ui.config import DEFAULT_API_URL, get_api_url, get_timeout

BASE = "http://api.test"


def _http(handler: httpx.MockTransport) -> httpx.Client:
    return httpx.Client(transport=handler)


def test_health_y_predicciones() -> None:
    def responder(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/health":
            return httpx.Response(200, json={"status": "ok", "ambiente": "dev"})
        assert req.url.params["limite"] == "10"
        return httpx.Response(200, json=[{"id": "1"}])

    http = _http(httpx.MockTransport(responder))
    assert client.health(BASE, http)["ambiente"] == "dev"
    assert client.predicciones(BASE, 10, http) == [{"id": "1"}]


def test_422_traduce_campos() -> None:
    cuerpo = {"detail": [{"loc": ["body", "age"], "msg": "Debe ser mayor o igual a 18"}]}
    http = _http(httpx.MockTransport(lambda r: httpx.Response(422, json=cuerpo)))
    with pytest.raises(client.ApiValidationError) as exc:
        client.predecir(BASE, {}, http)
    assert exc.value.messages == ["Edad: Debe ser mayor o igual a 18"]


def test_503_usa_detalle() -> None:
    texto = "No se pudo registrar la predicción en el almacenamiento."
    http = _http(httpx.MockTransport(lambda r: httpx.Response(503, json={"detail": texto})))
    with pytest.raises(client.ApiError, match="almacenamiento"):
        client.predecir(BASE, {}, http)


def test_api_caida() -> None:
    def caer(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sin conexión")

    with pytest.raises(client.ApiUnavailableError):
        client.health(BASE, _http(httpx.MockTransport(caer)))


def test_respuesta_inesperada() -> None:
    http = _http(httpx.MockTransport(lambda r: httpx.Response(200, json=[1])))
    with pytest.raises(client.ApiError):
        client.health(BASE, http)
    http = _http(httpx.MockTransport(lambda r: httpx.Response(200, json={})))
    with pytest.raises(client.ApiError):
        client.predicciones(BASE, 10, http)


def test_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("API_URL", raising=False)
    monkeypatch.delenv("API_TIMEOUT", raising=False)
    assert get_api_url() == DEFAULT_API_URL
    monkeypatch.setenv("API_URL", "http://x:1/")
    assert get_api_url() == "http://x:1"
    monkeypatch.setenv("API_TIMEOUT", "3")
    assert get_timeout() == 3.0
    monkeypatch.setenv("API_TIMEOUT", "abc")
    assert get_timeout() == 10.0
