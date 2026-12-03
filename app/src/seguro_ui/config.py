"""Configuración por variables de entorno."""

import os

DEFAULT_API_URL = "http://api:8000"
DEFAULT_TIMEOUT = 10.0  # segundos


def get_api_url() -> str:
    """URL base de la API, sin barra final."""
    return os.environ.get("API_URL", DEFAULT_API_URL).rstrip("/")


def get_timeout() -> float:
    """Tiempo máximo de espera por llamada a la API (variable `API_TIMEOUT`, en segundos)."""
    try:
        valor = float(os.environ.get("API_TIMEOUT", DEFAULT_TIMEOUT))
    except ValueError:
        return DEFAULT_TIMEOUT
    return valor if valor > 0 else DEFAULT_TIMEOUT
