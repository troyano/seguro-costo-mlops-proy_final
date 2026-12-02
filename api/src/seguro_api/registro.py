"""Formato del archivo de predicciones: una línea JSON por predicción.

Cada línea es un objeto JSON (UTF-8, sin escapar tildes) con las claves en el orden de
`RegistroPrediccion`. El archivo vive en el bucket y se accede solo por `almacenamiento.py`.
"""

import json

from pydantic import ValidationError

from seguro_api.schemas import RegistroPrediccion


def a_linea(registro: RegistroPrediccion) -> str:
    """Serializa un registro como una línea del archivo (termina en salto de línea)."""
    return json.dumps(registro.model_dump(), ensure_ascii=False) + "\n"


def ultimos(texto: str | None, limite: int) -> list[RegistroPrediccion]:
    """Los últimos `limite` registros del archivo, el más reciente primero.

    Las líneas vacías o que no tienen el formato esperado se ignoran.
    """
    registros: list[RegistroPrediccion] = []
    for linea in reversed((texto or "").splitlines()):
        if len(registros) >= limite:
            break
        if not linea.strip():
            continue
        try:
            registros.append(RegistroPrediccion.model_validate_json(linea))
        except ValidationError:
            continue
    return registros
