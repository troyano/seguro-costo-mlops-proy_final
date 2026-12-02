"""Pruebas del modelo ONNX.

Las dos primeras son las pruebas obligatorias de la etapa `test` del pipeline. Usan el ONNX
real y los datos de prueba, que viven en el bucket:

- MODELO_PATH: ruta al `modelo.onnx` que se va a desplegar.
- DATOS_PRUEBA_PATH: ruta a `prueba.csv` (age, sex, bmi, children, smoker, region, charges).
- UMBRALES_PATH (opcional): por defecto `../config/umbrales.yaml` relativo a `api/`.

Si faltan, se omiten; con REQUIERE_ARTEFACTOS=1 fallan (ver `conftest.artefacto`).
"""

import csv
import math
import os
from pathlib import Path

import numpy as np
import onnx
import pytest
import yaml
from numpy.typing import NDArray
from onnx import TensorProto, helper

from seguro_api.caracteristicas import Caracteristicas, calcular_caracteristicas
from seguro_api.modelo import ErrorModelo, Modelo
from tests.conftest import artefacto

UMBRALES_POR_DEFECTO = Path(__file__).resolve().parents[2] / "config" / "umbrales.yaml"


def perfil(**cambios: float | str) -> Caracteristicas:
    datos: dict[str, float | str] = {
        "age": 40,
        "sex": "male",
        "bmi": 28.0,
        "children": 1,
        "smoker": "no",
        "region": "northwest",
    }
    datos.update(cambios)
    return calcular_caracteristicas(
        age=int(datos["age"]),
        sex=str(datos["sex"]),
        bmi=float(datos["bmi"]),
        children=int(datos["children"]),
        smoker=str(datos["smoker"]),
        region=str(datos["region"]),
    )


def leer_prueba(ruta: Path) -> tuple[list[Caracteristicas], NDArray[np.float64]]:
    filas: list[Caracteristicas] = []
    reales: list[float] = []
    with ruta.open(newline="", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            filas.append(
                calcular_caracteristicas(
                    age=int(fila["age"]),
                    sex=fila["sex"],
                    bmi=float(fila["bmi"]),
                    children=int(fila["children"]),
                    smoker=fila["smoker"],
                    region=fila["region"],
                )
            )
            reales.append(float(fila["charges"]))
    return filas, np.array(reales, dtype=np.float64)


# --- Pruebas obligatorias (ONNX real) ---


def test_modelo_responde_con_entradas_definidas() -> None:
    modelo = Modelo(artefacto("MODELO_PATH"))

    costo = modelo.predecir(perfil())
    assert math.isfinite(costo) and costo > 0, costo

    no_fumador = modelo.predecir(perfil(smoker="no"))
    fumador = modelo.predecir(perfil(smoker="yes"))
    assert fumador > no_fumador, (fumador, no_fumador)

    por_edad = [modelo.predecir(perfil(age=edad)) for edad in (25, 40, 60)]
    assert por_edad == sorted(por_edad) and len(set(por_edad)) == 3, por_edad


def test_metrica_dentro_del_umbral() -> None:
    modelo = Modelo(artefacto("MODELO_PATH"))
    filas, reales = leer_prueba(artefacto("DATOS_PRUEBA_PATH"))
    ruta_umbrales = Path(os.environ.get("UMBRALES_PATH") or UMBRALES_POR_DEFECTO)
    umbrales = yaml.safe_load(ruta_umbrales.read_text(encoding="utf-8"))["metricas"]

    predichos = modelo.predecir_lote(filas)
    mae = float(np.mean(np.abs(reales - predichos)))
    r2 = float(1 - np.sum((reales - predichos) ** 2) / np.sum((reales - reales.mean()) ** 2))
    print(f"\nMétricas sobre {len(reales)} filas: MAE {mae:,.2f} USD  R² {r2:.4f}")

    assert mae <= umbrales["mae_max"], f"MAE {mae:.2f} supera el máximo {umbrales['mae_max']}"
    assert r2 >= umbrales["r2_min"], f"R² {r2:.4f} está por debajo del mínimo {umbrales['r2_min']}"


# --- Carga del modelo con ONNX mínimos construidos en la prueba ---


def onnx_minimo(ruta: Path, entradas: list[tuple[str, int]]) -> Path:
    """ONNX cuya salida `variable` es la primera entrada (que debe ser float)."""
    tensores = [helper.make_tensor_value_info(n, t, [None, 1]) for n, t in entradas]
    salida = helper.make_tensor_value_info("variable", TensorProto.FLOAT, [None, 1])
    nodo = helper.make_node("Identity", [entradas[0][0]], ["variable"])
    grafo = helper.make_graph([nodo], "prueba", tensores, [salida])
    modelo = helper.make_model(grafo, opset_imports=[helper.make_opsetid("", 17)])
    modelo.ir_version = 8
    onnx.save(modelo, str(ruta))
    return ruta


def test_pasa_solo_las_entradas_declaradas(tmp_path: Path) -> None:
    ruta = onnx_minimo(
        tmp_path / "m.onnx", [("age2", TensorProto.FLOAT), ("region", TensorProto.STRING)]
    )
    modelo = Modelo(ruta)
    assert modelo.entradas == ["age2", "region"]
    assert modelo.predecir(perfil(age=30)) == pytest.approx(900.0)


def test_entrada_desconocida_falla_al_cargar(tmp_path: Path) -> None:
    ruta = onnx_minimo(tmp_path / "m.onnx", [("peso_kg", TensorProto.FLOAT)])
    with pytest.raises(ErrorModelo, match="«peso_kg», que el servicio no calcula"):
        Modelo(ruta)


def test_tipo_no_soportado_falla_al_cargar(tmp_path: Path) -> None:
    ruta = onnx_minimo(tmp_path / "m.onnx", [("age", TensorProto.DOUBLE)])
    with pytest.raises(ErrorModelo, match="tensor\\(double\\)"):
        Modelo(ruta)


def test_archivo_inexistente_o_invalido(tmp_path: Path) -> None:
    with pytest.raises(ErrorModelo, match="No existe"):
        Modelo(tmp_path / "no-existe.onnx")
    invalido = tmp_path / "invalido.onnx"
    invalido.write_bytes(b"no es un onnx")
    with pytest.raises(ErrorModelo, match="No se pudo cargar"):
        Modelo(invalido)
