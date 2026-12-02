"""Pruebas del mapeo de etiquetas y del formato de salida."""

import pytest

from seguro_ui.formato import armar_payload, filas_tabla, formatear_costo


def test_payload_mapea_etiquetas_a_contrato() -> None:
    assert armar_payload(40, "Mujer", 27.34, 2, "Sí", "Noreste") == {
        "age": 40,
        "sex": "female",
        "bmi": 27.3,
        "children": 2,
        "smoker": "yes",
        "region": "northeast",
    }


@pytest.mark.parametrize(
    ("region", "esperado"),
    [
        ("Noreste", "northeast"),
        ("Noroeste", "northwest"),
        ("Sureste", "southeast"),
        ("Suroeste", "southwest"),
    ],
)
def test_regiones(region: str, esperado: str) -> None:
    assert armar_payload(30, "Hombre", 25, 0, "No", region)["region"] == esperado


@pytest.mark.parametrize(
    ("valor", "texto"),
    [
        (0, "USD 0,00"),
        (999.5, "USD 999,50"),
        (12345.6, "USD 12.345,60"),
        (1234567.891, "USD 1.234.567,89"),
    ],
)
def test_formato_costo(valor: float, texto: str) -> None:
    assert formatear_costo(valor) == texto


def test_filas_tabla_traduce_columnas_y_valores() -> None:
    fila = filas_tabla(
        [{"fecha": "f", "sex": "male", "smoker": "no", "region": "southwest", "age": 30}]
    )[0]
    assert fila["Sexo"] == "Hombre" and fila["¿Fuma?"] == "No" and fila["Región"] == "Suroeste"
    assert fila["Edad"] == 30 and fila["Fecha"] == "f"
