# entrenamiento

Crea y publica las versiones del modelo (fase A1). **No forma parte del pipeline de despliegue:** se ejecuta a mano cuando se quiere publicar una versión nueva en el bucket.

Contenido previsto:

- `preparar_datos.py`: lee el dataset de Kaggle, quita los duplicados, lo parte 80/20 (`random_state=42`) y sube la partición de prueba a `datos-prueba/v1/prueba.csv`.
- `entrenar.py`: entrena `v1`, `v2` y `v3-mala`, exporta cada una a ONNX, verifica que el ONNX coincida con scikit-learn y escribe su `metadata.json` (métricas y entradas).
- `publicar.sh`: sube cada `modelo.onnx` y su `metadata.json` a `modelos/seguro-costo/<versión>/`.

scikit-learn y skl2onnx solo se instalan aquí. El servicio no los necesita.
