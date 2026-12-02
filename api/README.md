# api

Servicio **FastAPI** que carga el modelo ONNX con `onnxruntime` y expone el endpoint de predicción del ambiente.

Contenido previsto (fase A2a):

- `src/seguro_api/caracteristicas.py`: de los 6 campos de entrada a las características del modelo (la misma función que usa el entrenamiento).
- `src/seguro_api/modelo.py`: carga el `.onnx` y le pasa solo las entradas que declara.
- `src/seguro_api/registro.py`: agrega una línea por predicción a `predicciones_<ambiente>.txt` en el bucket.
- `src/seguro_api/main.py`: `GET /health` (versión del modelo y ambiente) y `POST /predecir`.
- `tests/`: pruebas del modelo (respuesta y métrica), de la API y del registro.
- `Dockerfile`: imagen sin scikit-learn. El `.onnx` lo descarga el pipeline del bucket antes de construirla.
