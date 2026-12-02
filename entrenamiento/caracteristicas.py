"""Características derivadas del asegurado (versión de entrenamiento, con pandas).

La API calcula exactamente las mismas en `api/src/seguro_api/caracteristicas.py`.
Una prueba de paridad compara las dos implementaciones.
"""

import numpy as np
import pandas as pd

COLUMNAS_CRUDAS = ["age", "sex", "bmi", "children", "smoker", "region"]
OBJETIVO = "charges"


def categoria_imc(bmi: float) -> str:
    """Categoría de IMC de la OMS, como en el enfoque de RiskGuard."""
    if bmi < 18.5:
        return "Underweight"
    if bmi < 25:
        return "Normal"
    if bmi < 30:
        return "Overweight"
    return "Obese"


def agregar_caracteristicas(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega el superconjunto de características que usa cualquier versión del modelo."""
    d = df.copy()
    es_fumador = (d["smoker"] == "yes").astype(np.int64)
    es_obeso = (d["bmi"] >= 30).astype(np.int64)
    d["bmi_category"] = d["bmi"].apply(categoria_imc)
    d["is_obese"] = es_obeso
    d["smoker_and_obese"] = es_fumador * es_obeso
    d["age2"] = d["age"] ** 2
    d["bmi_smoker"] = d["bmi"] * es_fumador
    return d
