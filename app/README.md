# app

Interfaz web en **Streamlit** para el usuario final (fase A2b). Una sola página que estima el costo médico anual de un asegurado llamando a la API del mismo ambiente. No carga el modelo directamente.

## Qué hace

1. **Encabezado:** muestra el ambiente (`dev` o `prod`) y la versión del modelo que informa `GET /health`. Si la API no responde, muestra un aviso.
2. **Formulario:** Edad (18-64), Sexo, IMC (15-55, un decimal), Hijos (0-5), ¿Fuma? y Región. Las etiquetas están en español y se envían a la API con los valores del contrato (`male`/`female`, `yes`/`no`, `northeast`...).
3. **Resultado:** costo estimado en USD (por ejemplo `USD 12.345,60`), con la versión del modelo, el ambiente y la latencia que respondieron.
4. **Errores:** muestra los mensajes de la API (422 de validación y 503 de almacenamiento) sin trazas técnicas.
5. **Últimas predicciones:** tabla con `GET /predicciones?limite=10`.

## Variables de entorno

| Variable | Por defecto | Descripción |
|---|---|---|
| `API_URL` | `http://api:8000` | URL base de la API |
| `API_TIMEOUT` | `10` | Segundos máximos de espera por llamada |

## Estructura

```
app/
├── src/seguro_ui/   # config, client (HTTP), formato (etiquetas y costo), app (Streamlit)
├── tests/           # pytest + streamlit.testing con cliente HTTP simulado
├── .streamlit/      # tema y opciones de Streamlit
├── Dockerfile
└── pyproject.toml   # uv, ruff, mypy estricto, pytest
```

## Desarrollo y pruebas

Requisitos: [uv](https://docs.astral.sh/uv/) y Python 3.12.

```bash
cd app
uv sync
uv run ruff check .
uv run ruff format --check .
uv run mypy src tests
uv run pytest
```

Para verla en local (con la API en `http://localhost:8000`):

```bash
API_URL=http://localhost:8000 uv run streamlit run src/seguro_ui/app.py
```

## Imagen Docker

```bash
cd app
docker build -t seguro-ui .
docker run --rm -p 8501:8501 -e API_URL=http://host.docker.internal:8000 seguro-ui
```

La interfaz queda en http://localhost:8501 y el contenedor corre con un usuario no root. El `HEALTHCHECK` consulta `/_stcore/health`.
