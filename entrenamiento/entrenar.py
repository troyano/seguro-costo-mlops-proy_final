"""Entrena v1, v2 y v3-mala, las exporta a ONNX y verifica que el ONNX coincida con scikit-learn.

Uso:
    uv run python entrenar.py --datos artefactos

Por cada versión escribe `artefactos/<version>/modelo.onnx` y `metadata.json`
(entradas del modelo, métricas sobre prueba.csv y versiones de las librerías).
"""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import pandas as pd
import skl2onnx
import sklearn
from skl2onnx import to_onnx
from skl2onnx.common.data_types import FloatTensorType, StringTensorType
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from caracteristicas import OBJETIVO, agregar_caracteristicas

# Diferencia máxima tolerada entre la predicción ONNX y la de scikit-learn (USD)
TOLERANCIA_USD = 0.05
OPSETS = {"": 17, "ai.onnx.ml": 3}

VERSIONES: dict[str, dict[str, object]] = {
    "v1": {
        "descripcion": "Modelo en producción: regresión lineal con el enfoque"
        " de RiskGuard (sin KMeans)",
        "numericas": ["age", "bmi", "children", "is_obese", "smoker_and_obese"],
        "categoricas": ["sex", "smoker", "region", "bmi_category"],
    },
    "v2": {
        "descripcion": "Modelo nuevo: v1 más edad al cuadrado e interacción IMC x fumador",
        "numericas": [
            "age",
            "age2",
            "bmi",
            "children",
            "is_obese",
            "smoker_and_obese",
            "bmi_smoker",
        ],
        "categoricas": ["sex", "smoker", "region", "bmi_category"],
    },
    "v3-mala": {
        "descripcion": "Modelo defectuoso a propósito (sin la variable fumador):"
        " la compuerta debe bloquearlo",
        "numericas": ["age", "bmi", "children"],
        "categoricas": ["sex", "region"],
    },
}


def construir(numericas: list[str], categoricas: list[str]) -> Pipeline:
    preprocesador = ColumnTransformer(
        [
            ("num", StandardScaler(), numericas),
            ("cat", OneHotEncoder(handle_unknown="ignore", drop="first"), categoricas),
        ]
    )
    return Pipeline([("preprocesador", preprocesador), ("regresor", LinearRegression())])


def entradas_onnx(df: pd.DataFrame, numericas: list[str], categoricas: list[str]) -> dict:
    """Un tensor [n, 1] por columna: float32 para numéricas y texto para categóricas."""
    feeds = {c: df[[c]].to_numpy().astype(np.float32) for c in numericas}
    feeds |= {c: df[[c]].to_numpy().astype(str).astype(object) for c in categoricas}
    return feeds


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--datos", type=Path, default=Path("artefactos"))
    args = parser.parse_args()

    entrenamiento = agregar_caracteristicas(pd.read_csv(args.datos / "entrenamiento.csv"))
    prueba = agregar_caracteristicas(pd.read_csv(args.datos / "prueba.csv"))
    datos = json.loads((args.datos / "datos.json").read_text(encoding="utf-8"))

    for version, cfg in VERSIONES.items():
        numericas = list(cfg["numericas"])  # type: ignore[call-overload]
        categoricas = list(cfg["categoricas"])  # type: ignore[call-overload]
        modelo = construir(numericas, categoricas).fit(entrenamiento, entrenamiento[OBJETIVO])
        pred_sklearn = modelo.predict(prueba)

        tipos = [(c, FloatTensorType([None, 1])) for c in numericas]
        tipos += [(c, StringTensorType([None, 1])) for c in categoricas]
        modelo_onnx = to_onnx(modelo, initial_types=tipos, target_opset=OPSETS)
        modelo_onnx.doc_string = f"seguro-costo {version}: {cfg['descripcion']}"
        onnx.checker.check_model(modelo_onnx)
        contenido = modelo_onnx.SerializeToString()

        sesion = ort.InferenceSession(contenido, providers=["CPUExecutionProvider"])
        salida = sesion.get_outputs()[0].name
        pred_onnx = sesion.run([salida], entradas_onnx(prueba, numericas, categoricas))[0].ravel()
        diferencia = float(np.abs(pred_onnx - pred_sklearn).max())
        if diferencia > TOLERANCIA_USD:
            raise SystemExit(f"{version}: ONNX difiere de scikit-learn en {diferencia:.4f} USD")

        y = prueba[OBJETIVO].to_numpy()
        metadata = {
            "version": version,
            "descripcion": cfg["descripcion"],
            "entradas": {"numericas": numericas, "categoricas": categoricas},
            "salida": salida,
            "metricas_prueba": {
                "mae": round(float(mean_absolute_error(y, pred_onnx)), 2),
                "r2": round(float(r2_score(y, pred_onnx)), 4),
                "filas": int(len(prueba)),
            },
            "diferencia_max_onnx_vs_sklearn_usd": round(diferencia, 6),
            "onnx_sha256": hashlib.sha256(contenido).hexdigest(),
            "onnx_bytes": len(contenido),
            "datos": datos,
            "librerias": {
                "scikit-learn": sklearn.__version__,
                "skl2onnx": skl2onnx.__version__,
                "onnx": onnx.__version__,
                "onnxruntime": ort.__version__,
            },
            "opsets": OPSETS,
            "fecha_entrenamiento": datetime.now(UTC).isoformat(timespec="seconds"),
        }

        carpeta = args.datos / version
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "modelo.onnx").write_bytes(contenido)
        (carpeta / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        m = metadata["metricas_prueba"]
        print(
            f"{version:8} MAE {m['mae']:>9,.2f}  R2 {m['r2']:.4f}  "
            f"ONNX {len(contenido):>5} bytes  dif. máx. vs sklearn {diferencia:.4f} USD"
        )


if __name__ == "__main__":
    main()
