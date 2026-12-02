"""Configuración por variables de entorno (sin prefijo).

Las credenciales del bucket (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY y AWS_DEFAULT_REGION)
no se declaran aquí: las lee boto3 directamente del entorno.
"""

from pathlib import Path

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Ajustes del servicio."""

    ambiente: str = "dev"
    modelo_path: Path = Path("/app/modelo/modelo.onnx")
    modelo_version: str = "desconocida"

    s3_bucket: str = "seguro-costo"
    # Vacío o ausente = endpoint del proveedor de nube; con valor = bucket compatible (RustFS)
    s3_endpoint_url: str | None = None
    # Vacío o ausente = predicciones/predicciones_<ambiente>.txt
    predicciones_clave: str = ""

    @field_validator("s3_endpoint_url")
    @classmethod
    def _vacio_es_none(cls, v: str | None) -> str | None:
        return v.strip() or None if v is not None else None

    @model_validator(mode="after")
    def _clave_por_defecto(self) -> "Settings":
        if not self.predicciones_clave.strip():
            self.predicciones_clave = f"predicciones/predicciones_{self.ambiente}.txt"
        return self
