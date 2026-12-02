"""Etapa SMOKE del pipeline: verifica el endpoint desplegado.

1. GET /health responde y reporta la versión de config/modelo.env.
2. POST /predecir devuelve un costo positivo con esa versión.
3. La predicción quedó registrada en el TXT del bucket (GET /predicciones la devuelve).
4. La interfaz responde en /_stcore/health (si se indica UI_URL).

Solo usa la biblioteca estándar. Uso:
    python3 scripts/prueba_humo.py [--api http://localhost:8000] [--ui http://localhost:8501]
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = {"age": 45, "sex": "male", "bmi": 31.2, "children": 2, "smoker": "yes", "region": "southeast"}


def version_esperada() -> str:
    for linea in (RAIZ / "config" / "modelo.env").read_text(encoding="utf-8").splitlines():
        if linea.startswith("MODELO_VERSION="):
            return linea.split("=", 1)[1].strip()
    raise SystemExit("config/modelo.env no define MODELO_VERSION")


def pedir(url: str, datos: dict | None = None, intentos: int = 1) -> tuple[int, object]:
    cuerpo = json.dumps(datos).encode() if datos is not None else None
    cabeceras = {"Content-Type": "application/json"} if datos is not None else {}
    for intento in range(1, intentos + 1):
        try:
            solicitud = urllib.request.Request(url, data=cuerpo, headers=cabeceras)
            with urllib.request.urlopen(solicitud, timeout=10) as respuesta:
                texto = respuesta.read().decode()
                return respuesta.status, json.loads(texto) if texto.startswith(("{", "[")) else texto
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if intento == intentos:
                raise
            time.sleep(2)
    raise AssertionError("inalcanzable")


def verificar(condicion: bool, mensaje: str) -> None:
    print(f"  {'OK   ' if condicion else 'FALLA'} {mensaje}")
    if not condicion:
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--ui", default=None)
    args = parser.parse_args()
    esperada = version_esperada()
    print(f"== [smoke] {args.api} (versión esperada: {esperada})")

    codigo, salud = pedir(f"{args.api}/health", intentos=15)
    verificar(codigo == 200, f"/health responde 200 ({codigo})")
    assert isinstance(salud, dict)
    verificar(salud.get("version_modelo") == esperada,
              f"versión desplegada = {salud.get('version_modelo')} (ambiente {salud.get('ambiente')})")

    codigo, prediccion = pedir(f"{args.api}/predecir", ENTRADA)
    verificar(codigo == 200, f"/predecir responde 200 ({codigo})")
    assert isinstance(prediccion, dict)
    verificar(float(prediccion["costo_estimado"]) > 0,
              f"costo estimado = {prediccion['costo_estimado']} USD con {prediccion['version_modelo']}")

    codigo, registros = pedir(f"{args.api}/predicciones?limite=20")
    ids = [r.get("id") for r in registros] if isinstance(registros, list) else []
    verificar(codigo == 200 and prediccion["id"] in ids,
              f"predicción {prediccion['id'][:8]}… registrada en el TXT del bucket")

    if args.ui:
        codigo, _ = pedir(f"{args.ui}/_stcore/health", intentos=15)
        verificar(codigo == 200, f"interfaz responde en {args.ui} ({codigo})")

    print("== [smoke] OK")


if __name__ == "__main__":
    sys.exit(main())
