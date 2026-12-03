"""Prepara los datos: quita duplicados y parte 80/20 en entrenamiento y prueba.

Uso:
    uv run python preparar_datos.py --csv ../../insurance.csv --salida artefactos

Escribe `entrenamiento.csv` y `prueba.csv` en la carpeta de salida (ignorada por git).
La partición de prueba se publica después en el bucket con `publicar.py`.
"""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

from caracteristicas import COLUMNAS_CRUDAS, OBJETIVO

SEMILLA = 42
FRACCION_PRUEBA = 0.2


def sha256(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, required=True, help="insurance.csv de Kaggle")
    parser.add_argument("--salida", type=Path, default=Path("artefactos"))
    args = parser.parse_args()

    df = pd.read_csv(args.csv)
    faltantes = set(COLUMNAS_CRUDAS + [OBJETIVO]) - set(df.columns)
    if faltantes:
        raise SystemExit(f"Al CSV le faltan columnas: {sorted(faltantes)}")

    filas, duplicadas = len(df), int(df.duplicated().sum())
    df = df.drop_duplicates().reset_index(drop=True)
    entrenamiento, prueba = train_test_split(df, test_size=FRACCION_PRUEBA, random_state=SEMILLA)

    # Ninguna fila de prueba puede estar en entrenamiento
    comunes = pd.merge(entrenamiento, prueba, how="inner")
    if len(comunes):
        raise SystemExit(f"Hay {len(comunes)} filas repetidas entre entrenamiento y prueba")

    args.salida.mkdir(parents=True, exist_ok=True)
    columnas = COLUMNAS_CRUDAS + [OBJETIVO]
    entrenamiento[columnas].to_csv(args.salida / "entrenamiento.csv", index=False)
    prueba[columnas].to_csv(args.salida / "prueba.csv", index=False)

    resumen = {
        "dataset_sha256": sha256(args.csv),
        "filas_originales": filas,
        "duplicadas_eliminadas": duplicadas,
        "filas_entrenamiento": len(entrenamiento),
        "filas_prueba": len(prueba),
        "semilla": SEMILLA,
        "fraccion_prueba": FRACCION_PRUEBA,
    }
    (args.salida / "datos.json").write_text(json.dumps(resumen, indent=2), encoding="utf-8")
    print(json.dumps(resumen, indent=2))


if __name__ == "__main__":
    main()
