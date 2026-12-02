"""Características derivadas del asegurado (versión del servicio, sin pandas).

Debe coincidir EXACTAMENTE con `entrenamiento/caracteristicas.py`. La prueba
`tests/test_caracteristicas.py` fija los valores esperados, incluidos los bordes de IMC.
"""

# Superconjunto de características que puede pedir cualquier versión del modelo
CARACTERISTICAS = (
    "age",
    "sex",
    "bmi",
    "children",
    "smoker",
    "region",
    "bmi_category",
    "is_obese",
    "smoker_and_obese",
    "age2",
    "bmi_smoker",
)

Caracteristicas = dict[str, float | str]


def categoria_imc(bmi: float) -> str:
    """Categoría de IMC de la OMS, igual que en el entrenamiento."""
    if bmi < 18.5:
        return "Underweight"
    if bmi < 25:
        return "Normal"
    if bmi < 30:
        return "Overweight"
    return "Obese"


def calcular_caracteristicas(
    *, age: int, sex: str, bmi: float, children: int, smoker: str, region: str
) -> Caracteristicas:
    """De los 6 campos de entrada al superconjunto de características del modelo."""
    es_fumador = 1 if smoker == "yes" else 0
    es_obeso = 1 if bmi >= 30 else 0
    return {
        "age": age,
        "sex": sex,
        "bmi": bmi,
        "children": children,
        "smoker": smoker,
        "region": region,
        "bmi_category": categoria_imc(bmi),
        "is_obese": es_obeso,
        "smoker_and_obese": es_fumador * es_obeso,
        "age2": age**2,
        "bmi_smoker": bmi * es_fumador,
    }
