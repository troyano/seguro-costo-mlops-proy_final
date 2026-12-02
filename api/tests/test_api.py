import json
from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from seguro_api.almacenamiento import AlmacenamientoMemoria
from seguro_api.config import Settings
from seguro_api.main import create_app
from tests.conftest import CLAVE, ModeloFalso

BASE: dict[str, Any] = {
    "age": 40,
    "sex": "female",
    "bmi": 27.5,
    "children": 2,
    "smoker": "no",
    "region": "southeast",
}

CLAVES_LINEA = [
    "fecha",
    "ambiente",
    "version_modelo",
    "id",
    "age",
    "sex",
    "bmi",
    "children",
    "smoker",
    "region",
    "costo_estimado",
    "latencia_ms",
]


def lineas(almacenamiento: AlmacenamientoMemoria) -> list[str]:
    return almacenamiento.objetos.get(CLAVE, b"").decode("utf-8").splitlines(keepends=True)


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {
        "status": "ok",
        "ambiente": "dev",
        "version_modelo": "v-prueba",
        "entradas_modelo": ["age", "bmi", "smoker"],
    }


def test_predecir_respuesta(client: TestClient) -> None:
    r = client.post("/predecir", json=BASE)
    assert r.status_code == 200
    data = r.json()
    assert list(data) == [
        "id",
        "fecha",
        "costo_estimado",
        "version_modelo",
        "ambiente",
        "latencia_ms",
    ]
    assert len(data["id"]) == 32 and int(data["id"], 16) >= 0
    assert datetime.fromisoformat(data["fecha"]).utcoffset() is not None
    assert data["fecha"].endswith("+00:00")
    assert data["costo_estimado"] == 5000.0  # 1000 + 100 * 40, redondeado a 2 decimales
    assert (data["version_modelo"], data["ambiente"]) == ("v-prueba", "dev")
    assert data["latencia_ms"] >= 0
    assert round(data["latencia_ms"], 2) == data["latencia_ms"]


def test_una_linea_por_llamada_con_formato_exacto(
    client: TestClient, almacenamiento: AlmacenamientoMemoria
) -> None:
    respuestas = [client.post("/predecir", json={**BASE, "age": e}).json() for e in (20, 30, 40)]
    registradas = lineas(almacenamiento)
    assert len(registradas) == 3
    for linea, resp in zip(registradas, respuestas, strict=True):
        assert linea.endswith("\n") and linea.count("\n") == 1
        registro = json.loads(linea)
        assert list(registro) == CLAVES_LINEA
        assert registro["id"] == resp["id"]
        assert registro["fecha"] == resp["fecha"]
        assert registro["costo_estimado"] == resp["costo_estimado"]
        assert registro["latencia_ms"] == resp["latencia_ms"]
        assert {k: registro[k] for k in BASE if k != "age"} == {
            k: v for k, v in BASE.items() if k != "age"
        }
        assert "nombre" not in registro and "documento" not in registro


def test_linea_sin_escapar_tildes(settings: Settings) -> None:
    almacen = AlmacenamientoMemoria()
    ajustes = settings.model_copy(update={"modelo_version": "versión-ñ"})
    c = TestClient(create_app(ajustes, almacen, ModeloFalso()))
    assert c.post("/predecir", json=BASE).status_code == 200
    assert '"versión-ñ"' in lineas(almacen)[0]


def test_registro_fallido_responde_503(settings: Settings) -> None:
    almacen = AlmacenamientoMemoria(fallar=True)
    c = TestClient(create_app(settings, almacen, ModeloFalso()))
    r = c.post("/predecir", json=BASE)
    assert r.status_code == 503
    assert r.json() == {"detail": "No se pudo registrar la predicción en el almacenamiento."}
    assert "costo_estimado" not in r.text


def test_predicciones_orden_inverso_y_limite(client: TestClient) -> None:
    assert client.get("/predicciones").json() == []
    ids = [client.post("/predecir", json={**BASE, "age": 20 + i}).json()["id"] for i in range(25)]
    lista = client.get("/predicciones").json()
    assert len(lista) == 20  # límite por defecto
    assert [p["id"] for p in lista] == ids[::-1][:20]
    assert list(lista[0]) == CLAVES_LINEA
    assert [p["id"] for p in client.get("/predicciones?limite=3").json()] == ids[::-1][:3]
    assert len(client.get("/predicciones?limite=200").json()) == 25


def test_predicciones_ignora_lineas_corruptas(
    client: TestClient, almacenamiento: AlmacenamientoMemoria
) -> None:
    client.post("/predecir", json=BASE)
    almacenamiento.agregar_linea(CLAVE, "esto no es JSON\n\n")
    assert len(client.get("/predicciones").json()) == 1


@pytest.mark.parametrize("limite", [0, 201, "abc"])
def test_predicciones_limite_invalido(client: TestClient, limite: object) -> None:
    r = client.get(f"/predicciones?limite={limite}")
    assert r.status_code == 422
    assert r.json()["detail"][0]["msg"]


def test_predicciones_almacenamiento_caido(settings: Settings) -> None:
    c = TestClient(create_app(settings, AlmacenamientoMemoria(fallar=True), ModeloFalso()))
    assert c.get("/predicciones").status_code == 503


INVALIDOS: list[tuple[dict[str, Any], str]] = [
    ({**BASE, "age": 17}, "«age» debe ser mayor o igual a 18."),
    ({**BASE, "age": 65}, "«age» debe ser menor o igual a 64."),
    ({**BASE, "age": 30.5}, "«age» debe ser un número entero."),
    ({**BASE, "age": "treinta"}, "«age» debe ser un número entero."),
    ({**BASE, "bmi": 14.9}, "«bmi» debe ser mayor o igual a 15."),
    ({**BASE, "bmi": 55.1}, "«bmi» debe ser menor o igual a 55."),
    ({**BASE, "bmi": "alto"}, "«bmi» debe ser un número."),
    ({**BASE, "children": -1}, "«children» debe ser mayor o igual a 0."),
    ({**BASE, "children": 6}, "«children» debe ser menor o igual a 5."),
    ({**BASE, "sex": "otro"}, "«sex» debe ser uno de estos valores: 'male' o 'female'."),
    ({**BASE, "smoker": "si"}, "«smoker» debe ser uno de estos valores: 'yes' o 'no'."),
    (
        {**BASE, "region": "norte"},
        "«region» debe ser uno de estos valores:"
        " 'northeast', 'northwest', 'southeast' o 'southwest'.",
    ),
    ({k: v for k, v in BASE.items() if k != "smoker"}, "Falta el campo «smoker»."),
]


@pytest.mark.parametrize(("cuerpo", "mensaje"), INVALIDOS)
def test_validaciones_422_en_espanol(
    client: TestClient, almacenamiento: AlmacenamientoMemoria, cuerpo: dict[str, Any], mensaje: str
) -> None:
    r = client.post("/predecir", json=cuerpo)
    assert r.status_code == 422, cuerpo
    assert r.json()["detail"][0]["msg"] == mensaje
    assert lineas(almacenamiento) == []


def test_cuerpo_no_json(client: TestClient) -> None:
    r = client.post(
        "/predecir", content="{no es json", headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 422
    assert r.json()["detail"][0]["msg"] == "El cuerpo de la solicitud no es un JSON válido."


def test_limites_validos(client: TestClient) -> None:
    for extremo in (
        {"age": 18, "bmi": 15, "children": 0},
        {"age": 64, "bmi": 55, "children": 5},
    ):
        assert client.post("/predecir", json={**BASE, **extremo}).status_code == 200


def test_clave_por_defecto_segun_ambiente() -> None:
    s = Settings(ambiente="prod", predicciones_clave="", s3_endpoint_url="")
    assert s.predicciones_clave == "predicciones/predicciones_prod.txt"
    assert s.s3_endpoint_url is None
    s = Settings(predicciones_clave="otra/clave.txt", s3_endpoint_url="http://localhost:9100")
    assert s.predicciones_clave == "otra/clave.txt"
    assert s.s3_endpoint_url == "http://localhost:9100"


def test_importar_main_no_exige_el_modelo(monkeypatch: pytest.MonkeyPatch) -> None:
    """Importar el módulo crea la app sin cargar el ONNX; el arranque sí lo exige."""
    from seguro_api.modelo import ErrorModelo

    monkeypatch.setenv("MODELO_PATH", "/no/existe/modelo.onnx")
    app = create_app()
    with pytest.raises(ErrorModelo, match="No existe el archivo"), TestClient(app):
        pass
