"""Configuración por variables de entorno (sin prefijo).

ALMACENAMIENTO elige el proveedor del bucket: `s3` (por defecto; AWS S3 o RustFS en local) o
`azure` (Azure Blob Storage o Azurite).

Las credenciales de S3 (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY y AWS_DEFAULT_REGION) no se
declaran aquí: las lee boto3 directamente del entorno. Lo mismo pasa con las variables que
usa `DefaultAzureCredential` en Azure (AZURE_CLIENT_ID, AZURE_TENANT_ID, etc.).
"""

from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Ajustes del servicio."""

    ambiente: str = "dev"
    modelo_path: Path = Path("/app/modelo/modelo.onnx")
    modelo_version: str = "desconocida"

    almacenamiento: Literal["s3", "azure"] = "s3"

    s3_bucket: str = "seguro-costo"
    # Vacío o ausente = endpoint del proveedor de nube; con valor = bucket compatible (RustFS)
    s3_endpoint_url: str | None = None

    azure_storage_container: str = "seguro-costo"
    # Si está definida, tiene prioridad (Azurite en local o un secreto guardado)
    azure_storage_connection_string: SecretStr | None = None
    # Sin cadena de conexión: https://<cuenta>.blob.core.windows.net con DefaultAzureCredential
    azure_storage_account_url: str | None = None

    # Vacío o ausente = predicciones/predicciones_<ambiente>.txt
    predicciones_clave: str = ""

    @field_validator("almacenamiento", mode="before")
    @classmethod
    def _proveedor_en_minusculas(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("s3_endpoint_url", "azure_storage_account_url")
    @classmethod
    def _vacio_es_none(cls, v: str | None) -> str | None:
        return v.strip() or None if v is not None else None

    @field_validator("azure_storage_connection_string")
    @classmethod
    def _cadena_vacia_es_none(cls, v: SecretStr | None) -> SecretStr | None:
        return v if v is not None and v.get_secret_value().strip() else None

    @model_validator(mode="after")
    def _clave_por_defecto(self) -> "Settings":
        if not self.predicciones_clave.strip():
            self.predicciones_clave = f"predicciones/predicciones_{self.ambiente}.txt"
        return self
