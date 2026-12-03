"""Carga del modelo ONNX y predicción con onnxruntime (sin scikit-learn).

El modelo declara sus entradas (un tensor [None, 1] por columna). El servicio le pasa SOLO
esas entradas, tomadas del superconjunto de `caracteristicas.py`. Así, cambiar de v1 a v2
no requiere cambiar código.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, Protocol

import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray

from seguro_api.caracteristicas import CARACTERISTICAS

TipoEntrada = Literal["float", "string"]

# Tipos de tensor que el servicio sabe construir
TIPOS_ONNX: dict[str, TipoEntrada] = {"tensor(float)": "float", "tensor(string)": "string"}


class ErrorModelo(Exception):
    """El modelo no se pudo cargar o no es compatible con el servicio."""


class Predictor(Protocol):
    """Lo que la API necesita de un modelo (permite inyectar uno falso en las pruebas)."""

    @property
    def entradas(self) -> list[str]: ...

    def predecir(self, caracteristicas: Mapping[str, float | str]) -> float: ...


class Modelo:
    """Modelo ONNX cargado con onnxruntime en CPU."""

    def __init__(self, ruta: Path) -> None:
        if not ruta.is_file():
            raise ErrorModelo(f"No existe el archivo del modelo ONNX: {ruta}")
        try:
            self._sesion = ort.InferenceSession(str(ruta), providers=["CPUExecutionProvider"])
        except Exception as exc:  # onnxruntime lanza excepciones propias sin jerarquía común
            raise ErrorModelo(f"No se pudo cargar el modelo ONNX {ruta}: {exc}") from exc

        self._tipos: dict[str, TipoEntrada] = {}
        for entrada in self._sesion.get_inputs():
            nombre, tipo = str(entrada.name), str(entrada.type)
            if nombre not in CARACTERISTICAS:
                raise ErrorModelo(
                    f"El modelo pide la entrada «{nombre}», que el servicio no calcula. "
                    f"Entradas disponibles: {', '.join(CARACTERISTICAS)}."
                )
            if tipo not in TIPOS_ONNX:
                raise ErrorModelo(
                    f"La entrada «{nombre}» es de tipo {tipo}; el servicio solo admite "
                    f"{' y '.join(TIPOS_ONNX)}."
                )
            self._tipos[nombre] = TIPOS_ONNX[tipo]
        self._salida = str(self._sesion.get_outputs()[0].name)

    @property
    def entradas(self) -> list[str]:
        """Nombres de las entradas que declara el modelo, en su orden."""
        return list(self._tipos)

    def predecir_lote(self, filas: Sequence[Mapping[str, float | str]]) -> NDArray[np.float64]:
        """Predice el costo de varias filas de características a la vez."""
        feeds: dict[str, NDArray[np.float32] | NDArray[np.object_]] = {}
        for nombre, tipo in self._tipos.items():
            valores = [[fila[nombre]] for fila in filas]
            if tipo == "float":
                feeds[nombre] = np.array(valores, dtype=np.float32)
            else:
                feeds[nombre] = np.array([[str(v)] for (v,) in valores], dtype=object)
        salida = self._sesion.run([self._salida], feeds)[0]
        return np.asarray(salida, dtype=np.float64).ravel()

    def predecir(self, caracteristicas: Mapping[str, float | str]) -> float:
        """Predice el costo de una sola fila de características."""
        return float(self.predecir_lote([caracteristicas])[0])
