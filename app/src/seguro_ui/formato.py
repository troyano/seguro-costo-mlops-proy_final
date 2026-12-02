"""Etiquetas en español, valores del contrato de la API y formato de salida."""

from typing import Any

SEXO = {"Hombre": "male", "Mujer": "female"}
FUMA = {"Sí": "yes", "No": "no"}
REGION = {
    "Noreste": "northeast",
    "Noroeste": "northwest",
    "Sureste": "southeast",
    "Suroeste": "southwest",
}

CAMPOS = {
    "age": "Edad",
    "sex": "Sexo",
    "bmi": "IMC",
    "children": "Hijos",
    "smoker": "¿Fuma?",
    "region": "Región",
}

COLUMNAS_TABLA = {
    "fecha": "Fecha",
    "ambiente": "Ambiente",
    "version_modelo": "Versión del modelo",
    "age": "Edad",
    "sex": "Sexo",
    "bmi": "IMC",
    "children": "Hijos",
    "smoker": "¿Fuma?",
    "region": "Región",
    "costo_estimado": "Costo estimado (USD)",
    "latencia_ms": "Latencia (ms)",
}

_INVERSO = {
    "sex": {v: k for k, v in SEXO.items()},
    "smoker": {v: k for k, v in FUMA.items()},
    "region": {v: k for k, v in REGION.items()},
}


def armar_payload(
    edad: int, sexo: str, imc: float, hijos: int, fuma: str, region: str
) -> dict[str, Any]:
    """Convierte las etiquetas del formulario en el cuerpo de POST /predecir."""
    return {
        "age": int(edad),
        "sex": SEXO[sexo],
        "bmi": round(float(imc), 1),
        "children": int(hijos),
        "smoker": FUMA[fuma],
        "region": REGION[region],
    }


def formatear_costo(valor: float) -> str:
    """12345.6 -> 'USD 12.345,60' (miles con punto, decimales con coma)."""
    texto = f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"USD {texto}"


def filas_tabla(predicciones: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Traduce columnas y valores categóricos de /predicciones para mostrarlos."""
    filas: list[dict[str, Any]] = []
    for p in predicciones:
        fila: dict[str, Any] = {}
        for clave, titulo in COLUMNAS_TABLA.items():
            valor = p.get(clave)
            if isinstance(valor, str):
                valor = _INVERSO.get(clave, {}).get(valor, valor)
            fila[titulo] = valor
        filas.append(fila)
    return filas
