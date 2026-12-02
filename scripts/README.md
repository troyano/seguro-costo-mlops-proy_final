# scripts

Cada etapa del pipeline es un script. `make` los ejecuta en local y GitHub Actions ejecuta **los mismos** en la nube, así el pipeline se prueba en el equipo antes de subirlo.

| Script (previsto) | Etapa | Qué hace |
|---|---|---|
| `descargar_artefactos.sh` | test, build | Lee `config/modelo.env` y baja del bucket el `.onnx` y los datos de prueba |
| `construir.sh` | build | Construye las imágenes de `api` y `app` con el modelo descargado |
| `promover.sh` | promote | Despliega las imágenes en el ambiente (`dev` o `prod`) |
| `prueba_humo.py` | smoke | Verifica `/health` (versión esperada), hace una predicción y comprueba la línea nueva en el TXT |
