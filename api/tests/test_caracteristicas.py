"""Paridad con `entrenamiento/caracteristicas.py`.

Los valores esperados se obtienen aplicando a mano las reglas de la versión de entrenamiento
(con pandas): categoría de IMC con cortes 18.5 / 25 / 30 (el límite pertenece a la categoría
superior), is_obese = bmi >= 30, smoker_and_obese = fumador * obeso, age2 = age ** 2 y
bmi_smoker = bmi * fumador.
"""

import pytest

from seguro_api.caracteristicas import CARACTERISTICAS, calcular_caracteristicas, categoria_imc


@pytest.mark.parametrize(
    ("bmi", "categoria"),
    [
        (15.0, "Underweight"),
        (18.49, "Underweight"),
        (18.5, "Normal"),
        (24.99, "Normal"),
        (25.0, "Overweight"),
        (29.99, "Overweight"),
        (30.0, "Obese"),
        (55.0, "Obese"),
    ],
)
def test_categoria_imc_bordes(bmi: float, categoria: str) -> None:
    assert categoria_imc(bmi) == categoria


CASOS = [
    # (age, sex, bmi, children, smoker, region) -> derivadas esperadas
    (
        (19, "female", 27.9, 0, "yes", "southwest"),
        {
            "bmi_category": "Overweight",
            "is_obese": 0,
            "smoker_and_obese": 0,
            "age2": 361,
            "bmi_smoker": 27.9,
        },
    ),
    (
        (33, "male", 30.0, 3, "yes", "northwest"),
        {
            "bmi_category": "Obese",
            "is_obese": 1,
            "smoker_and_obese": 1,
            "age2": 1089,
            "bmi_smoker": 30.0,
        },
    ),
    (
        (64, "female", 35.2, 1, "no", "northeast"),
        {
            "bmi_category": "Obese",
            "is_obese": 1,
            "smoker_and_obese": 0,
            "age2": 4096,
            "bmi_smoker": 0.0,
        },
    ),
    (
        (18, "male", 18.5, 0, "no", "southeast"),
        {
            "bmi_category": "Normal",
            "is_obese": 0,
            "smoker_and_obese": 0,
            "age2": 324,
            "bmi_smoker": 0.0,
        },
    ),
    (
        (45, "female", 25.0, 5, "yes", "southeast"),
        {
            "bmi_category": "Overweight",
            "is_obese": 0,
            "smoker_and_obese": 0,
            "age2": 2025,
            "bmi_smoker": 25.0,
        },
    ),
    (
        (52, "male", 29.99, 2, "yes", "northwest"),
        {
            "bmi_category": "Overweight",
            "is_obese": 0,
            "smoker_and_obese": 0,
            "age2": 2704,
            "bmi_smoker": 29.99,
        },
    ),
    (
        (27, "female", 16.0, 0, "yes", "northeast"),
        {
            "bmi_category": "Underweight",
            "is_obese": 0,
            "smoker_and_obese": 0,
            "age2": 729,
            "bmi_smoker": 16.0,
        },
    ),
]


@pytest.mark.parametrize(("crudo", "esperado"), CASOS)
def test_paridad_con_entrenamiento(
    crudo: tuple[int, str, float, int, str, str], esperado: dict[str, float | str]
) -> None:
    age, sex, bmi, children, smoker, region = crudo
    resultado = calcular_caracteristicas(
        age=age, sex=sex, bmi=bmi, children=children, smoker=smoker, region=region
    )
    assert tuple(resultado) == CARACTERISTICAS
    crudas = {
        "age": age,
        "sex": sex,
        "bmi": bmi,
        "children": children,
        "smoker": smoker,
        "region": region,
    }
    assert resultado == {**crudas, **esperado}
