"""Modelos Pydantic de entrada y salida."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

Sexo = Literal["male", "female"]
Fumador = Literal["yes", "no"]
Region = Literal["northeast", "northwest", "southeast", "southwest"]


class EntradaPrediccion(BaseModel):
    """Cuerpo de POST /predecir: los 6 campos del asegurado, sin datos personales."""

    age: Annotated[int, Field(ge=18, le=64, description="Edad en años")]
    sex: Sexo
    bmi: Annotated[float, Field(ge=15, le=55, description="Índice de masa corporal")]
    children: Annotated[int, Field(ge=0, le=5, description="Número de hijos")]
    smoker: Fumador
    region: Region


class Prediccion(BaseModel):
    """Respuesta de POST /predecir."""

    id: str
    fecha: str
    costo_estimado: float
    version_modelo: str
    ambiente: str
    latencia_ms: float


class RegistroPrediccion(BaseModel):
    """Una línea del archivo de predicciones. El orden de los campos es el de la línea."""

    fecha: str
    ambiente: str
    version_modelo: str
    id: str
    age: int
    sex: str
    bmi: float
    children: int
    smoker: str
    region: str
    costo_estimado: float
    latencia_ms: float


class Salud(BaseModel):
    """Respuesta de GET /health."""

    status: str
    ambiente: str
    version_modelo: str
    entradas_modelo: list[str]
