# syntax=docker/dockerfile:1
# Imagen del servicio: FastAPI + onnxruntime, sin scikit-learn.
# Antes de construir, el pipeline descarga el ONNX del bucket a api/modelo/modelo.onnx.
#   docker build --build-arg MODELO_VERSION=v1 -t seguro-api:v1 api/
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.9.14 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim AS runtime
ARG MODELO_VERSION=desconocida
RUN useradd --system --create-home --uid 1000 app
WORKDIR /app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app modelo/modelo.onnx /app/modelo/modelo.onnx
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 \
    MODELO_PATH=/app/modelo/modelo.onnx MODELO_VERSION=${MODELO_VERSION}
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "seguro_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
