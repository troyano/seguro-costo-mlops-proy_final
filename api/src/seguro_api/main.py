"""Creación de la app FastAPI y rutas.

El modelo y el cliente del bucket se crean al arrancar el servidor (lifespan), no al importar
el módulo: así `import seguro_api.main` no exige tener el `.onnx` presente. Si el modelo no
carga, el servidor no arranca (falla rápido, con un mensaje claro).
"""

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from seguro_api import __version__
from seguro_api.almacenamiento import (
    Almacenamiento,
    ErrorAlmacenamiento,
    crear_almacenamiento,
)
from seguro_api.caracteristicas import calcular_caracteristicas
from seguro_api.config import Settings
from seguro_api.modelo import Modelo, Predictor
from seguro_api.registro import a_linea, ultimos
from seguro_api.schemas import EntradaPrediccion, Prediccion, RegistroPrediccion, Salud

logger = logging.getLogger("seguro_api")

ERROR_REGISTRO = "No se pudo registrar la predicción en el almacenamiento."
ERROR_LECTURA = "No se pudieron leer las predicciones del almacenamiento."


def _mensaje(err: dict[str, Any]) -> str:
    """Traduce los errores estándar de Pydantic a mensajes claros en español."""
    tipo = str(err.get("type", ""))
    ctx = err.get("ctx") or {}
    loc = tuple(err.get("loc") or ())
    campo = str(loc[-1]) if loc else "campo"
    if tipo == "missing":
        if loc == ("body",):
            return "Falta el cuerpo de la solicitud."
        return f"Falta el campo «{campo}»."
    if tipo in ("greater_than_equal", "less_than_equal"):
        lim = ctx.get("ge", ctx.get("le"))
        if isinstance(lim, float) and lim.is_integer():
            lim = int(lim)
        return f"«{campo}» debe ser {'mayor' if tipo.startswith('g') else 'menor'} o igual a {lim}."
    if tipo == "literal_error":
        opciones = str(ctx.get("expected", "")).replace(" or ", " o ")
        return f"«{campo}» debe ser uno de estos valores: {opciones}."
    if tipo in ("int_parsing", "int_from_float", "int_type"):
        return f"«{campo}» debe ser un número entero."
    if tipo in ("float_parsing", "float_type", "finite_number"):
        return f"«{campo}» debe ser un número."
    if tipo in ("string_type",):
        return f"«{campo}» debe ser un texto."
    if tipo in ("model_attributes_type", "dict_type", "model_type"):
        return "El cuerpo de la solicitud debe ser un objeto JSON."
    if tipo == "json_invalid":
        return "El cuerpo de la solicitud no es un JSON válido."
    return str(err.get("msg", "Valor no válido."))


def create_app(
    settings: Settings | None = None,
    almacenamiento: Almacenamiento | None = None,
    modelo: Predictor | None = None,
) -> FastAPI:
    """Crea la app. Las pruebas inyectan `almacenamiento` y `modelo`; si faltan, se crean
    al arrancar a partir de `settings` (bucket de ALMACENAMIENTO y el ONNX de MODELO_PATH)."""
    settings = settings or Settings()
    recursos: dict[str, Any] = {"almacenamiento": almacenamiento, "modelo": modelo}

    @asynccontextmanager
    async def ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
        if recursos["modelo"] is None:
            recursos["modelo"] = Modelo(settings.modelo_path)
            logger.info("Modelo %s cargado desde %s", settings.modelo_version, settings.modelo_path)
        if recursos["almacenamiento"] is None:
            recursos["almacenamiento"] = crear_almacenamiento(settings)
            logger.info("Almacenamiento: %s", settings.almacenamiento)
        yield

    def _modelo() -> Predictor:
        m: Predictor | None = recursos["modelo"]
        if m is None:
            raise HTTPException(status_code=503, detail="El modelo no está cargado.")
        return m

    def _almacenamiento() -> Almacenamiento:
        a: Almacenamiento | None = recursos["almacenamiento"]
        if a is None:
            raise HTTPException(status_code=503, detail="El almacenamiento no está disponible.")
        return a

    app = FastAPI(
        title="seguro-costo-api",
        version=__version__,
        description="Estima el costo médico anual de un asegurado (USD) con un modelo ONNX.",
        lifespan=ciclo_de_vida,
    )

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, exc: RequestValidationError) -> JSONResponse:
        detail = [
            {"loc": list(e["loc"]), "msg": _mensaje(dict(e)), "type": e["type"]}
            for e in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": detail})

    @app.get("/health", tags=["salud"], response_model=Salud)
    def health() -> Salud:
        return Salud(
            status="ok",
            ambiente=settings.ambiente,
            version_modelo=settings.modelo_version,
            entradas_modelo=_modelo().entradas,
        )

    @app.post(
        "/predecir",
        tags=["predicciones"],
        response_model=Prediccion,
        responses={503: {"description": ERROR_REGISTRO}},
    )
    def post_predecir(entrada: EntradaPrediccion) -> Prediccion:
        inicio = time.perf_counter()
        costo = _modelo().predecir(calcular_caracteristicas(**entrada.model_dump()))
        latencia_ms = round((time.perf_counter() - inicio) * 1000, 2)

        registro = RegistroPrediccion(
            fecha=datetime.now(UTC).isoformat(timespec="milliseconds"),
            ambiente=settings.ambiente,
            version_modelo=settings.modelo_version,
            id=uuid.uuid4().hex,
            **entrada.model_dump(),
            costo_estimado=round(costo, 2),
            latencia_ms=latencia_ms,
        )
        try:
            _almacenamiento().agregar_linea(settings.predicciones_clave, a_linea(registro))
        except ErrorAlmacenamiento:
            logger.exception("Falló el registro de la predicción %s", registro.id)
            raise HTTPException(status_code=503, detail=ERROR_REGISTRO) from None

        return Prediccion(
            id=registro.id,
            fecha=registro.fecha,
            costo_estimado=registro.costo_estimado,
            version_modelo=registro.version_modelo,
            ambiente=registro.ambiente,
            latencia_ms=registro.latencia_ms,
        )

    @app.get(
        "/predicciones",
        tags=["predicciones"],
        response_model=list[RegistroPrediccion],
        responses={503: {"description": ERROR_LECTURA}},
    )
    def get_predicciones(
        limite: Annotated[int, Query(ge=1, le=200)] = 20,
    ) -> list[RegistroPrediccion]:
        """Últimas predicciones registradas, la más reciente primero."""
        try:
            texto = _almacenamiento().leer_texto(settings.predicciones_clave)
        except ErrorAlmacenamiento:
            logger.exception("Falló la lectura de %s", settings.predicciones_clave)
            raise HTTPException(status_code=503, detail=ERROR_LECTURA) from None
        return ultimos(texto, limite)

    return app


app = create_app()
