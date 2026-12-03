# Monitoreo

[Inicio](../README.md) · [Arquitectura](arquitectura.md) · [Infraestructura en Azure](infraestructura-azure.md)

El enunciado pide que cada predicción quede en un archivo TXT "para futuros monitoreos o análisis". Este documento explica qué permite ese registro hoy, qué se monitorearía con él y qué quedaría pendiente.

> **Alcance.** El registro de predicciones y la verificación del endpoint después de cada despliegue (`smoke`) están **implementados**. El análisis de deriva, los *dashboards* y las alertas descritos en las secciones 3 a 5 son un **diseño para una fase siguiente**: no están implementados en este repositorio.

El enfoque sigue la sesión 5 del curso (*ML model monitoring*), en dos pasos: primero identificar los problemas, de infraestructura o del modelo, y después atenderlos con alertas, análisis de causa y reentrenamiento.

## 1. Qué se registra hoy

Cada llamada a `POST /predecir` agrega una línea JSON al TXT de su rama, `predicciones/predicciones_dev.txt` o `predicciones/predicciones_prod.txt`. Los archivos son *append blobs* en el contenedor `seguro-costo` de Azure Blob Storage.

```json
{"fecha": "2026-12-02T04:57:15.251+00:00", "ambiente": "prod", "version_modelo": "v1",
 "id": "072e5ddff35e425db211b0652e6b7f6c", "age": 45, "sex": "male", "bmi": 31.2,
 "children": 2, "smoker": "yes", "region": "southeast",
 "costo_estimado": 42757.45, "latencia_ms": 2.38}
```

| Campo | Para qué sirve en el monitoreo |
|---|---|
| `fecha` | Ventanas de tiempo (por día o por semana) y volumen de uso |
| `ambiente`, `version_modelo` | Separar `dev` de `prod` y comparar versiones (por ejemplo, v1 frente a v2 después de un despliegue) |
| `id` | Trazabilidad de una predicción concreta. Es el mismo que devuelve la API |
| `age`, `sex`, `bmi`, `children`, `smoker`, `region` | Distribución de las entradas: base para detectar deriva de datos |
| `costo_estimado` | Distribución de las salidas: deriva de la predicción |
| `latencia_ms` | Rendimiento del servicio |

`GET /predicciones?limite=N` devuelve las últimas líneas, y el archivo completo se descarga del blob.

## 2. Qué se verifica hoy en cada despliegue

| Verificación | Dónde |
|---|---|
| El modelo nuevo cumple MAE ≤ 2.600 USD y R² ≥ 0,88 sobre los datos de prueba, antes de desplegarse | Etapa `test` ([config/umbrales.yaml](../config/umbrales.yaml)) |
| El endpoint responde, reporta la versión esperada, predice y escribe su línea en el TXT | Etapa `smoke` ([scripts/prueba_humo.py](../scripts/prueba_humo.py)) |
| La revisión anterior sigue atendiendo hasta que la nueva está lista | Azure Container Apps (modo de una sola revisión activa) |

Esto cubre los problemas en el momento del despliegue. El monitoreo continuo de las secciones siguientes cubre lo que pasa **después**, mientras el modelo está en uso.

## 3. Problemas que se buscarían

### Infraestructura y servicio

| Problema | Señal | Fuente |
|---|---|---|
| Servicio caído | `/health` no responde o devuelve error | Prueba periódica al endpoint |
| Latencia alta | Percentil 95 de `latencia_ms` por encima de 100 ms, el valor de referencia en `config/umbrales.yaml` (`servicio.latencia_ms_max`, que hoy no verifica ninguna etapa) | TXT de predicciones |
| Errores al registrar | Respuestas 503 de `/predecir` | Métricas y registros de Container Apps |
| Arranque en frío | Primeras peticiones lentas después de escalar a cero | Métricas de Container Apps |

### Modelo

| Problema | Qué es en este proyecto | Cómo se detectaría |
|---|---|---|
| **Deriva de covariables** (*covariate shift*): cambia P(X) | Llegan asegurados distintos a los del entrenamiento, por ejemplo más fumadores o mayor IMC | Comparar la distribución de las entradas del TXT con la del conjunto de entrenamiento (sección 4) |
| **Deriva de la predicción** | Cambia la distribución de `costo_estimado` | Mismas pruebas sobre la salida |
| **Deriva de concepto** (*concept shift*): cambia P(Y\|X) | El mismo perfil cuesta distinto, por ejemplo por inflación médica o un cambio en las tarifas | Requiere el **costo real** del asegurado, que el TXT no tiene (sección 5) |
| **Calidad de datos** | Valores fuera de rango o categorías nuevas | La API ya los rechaza con un 422 (validación con Pydantic). Se vigilaría la proporción de rechazos |

## 4. Cómo se detectaría la deriva

Referencia: las distribuciones de `prueba.csv` y del conjunto de entrenamiento (80 % del dataset). Ventana actual: las líneas del TXT de `prod` de la última semana.

| Variable | Tipo | Prueba o métrica | Alerta sugerida |
|---|---|---|---|
| `age`, `bmi`, `children` | Numérica | Kolmogorov-Smirnov y PSI (*Population Stability Index*) | p < 0,05 en KS o PSI > 0,2 |
| `sex`, `smoker`, `region` | Categórica | Chi-cuadrado y PSI | p < 0,05 o PSI > 0,2 |
| `costo_estimado` | Numérica | Kolmogorov-Smirnov, o distancia de Wasserstein frente a la semana anterior | Cambio sostenido durante dos ventanas seguidas |
| Media de cada variable | Estadístico | Diferencia frente a la referencia | Más de 2 desviaciones estándar |

`smoker` y la interacción entre IMC y fumador son las variables que más pesan en el costo, así que serían las primeras en vigilarse.

Herramientas posibles: **Evidently AI**, que genera los informes de deriva directamente desde un DataFrame, o un script con `scipy.stats` ejecutado por un workflow programado de GitHub Actions (`on: schedule`) que lea el TXT del blob con el mismo módulo `almacenamiento.py`.

## 5. Qué no se puede monitorear hoy

- **Desempeño real (MAE y R² en producción):** se necesita el costo real de cada asegurado, que llega después (cuando se liquidan sus gastos) y por otro sistema. Habría que unirlo al TXT por `id`. Mientras tanto, la deriva de entradas y salidas funciona como señal temprana.
- **Sesgo por grupo:** se podría medir el error por `sex` o `region` una vez exista el costo real.

## 6. Qué se haría ante una alerta

| Alerta | Acción |
|---|---|
| Servicio caído o latencia alta | Revisar los registros y métricas de la Container App. Si coincide con un despliegue, volver a la versión anterior: un PR que restaure `config/modelo.env` y el pipeline la despliega |
| Deriva de covariables o de la predicción | Análisis de causa (¿cambió la población asegurada o hay un error en la captura?). Si la población cambió de verdad, reentrenar con datos recientes |
| Caída del desempeño real (cuando exista el costo real) | Reentrenar |

El **reentrenamiento** usa el flujo que ya existe: `entrenamiento/` publica la versión nueva en el blob, un PR cambia `config/modelo.env` y el pipeline la prueba contra la compuerta antes de desplegarla en `dev` y luego en `prod`. Un modelo reentrenado que no cumpla los umbrales se bloquea igual que `v3-mala`.

## 7. Resumen

| | Estado |
|---|---|
| Registro de cada predicción en un TXT por rama, en el bucket | ✅ Implementado |
| Compuerta de calidad antes de desplegar (`test`) | ✅ Implementado |
| Verificación del endpoint después de desplegar (`smoke`) | ✅ Implementado |
| Informe periódico de deriva de entradas y salidas | 📋 Diseño (secciones 3 y 4) |
| Alertas y *dashboard* | 📋 Diseño |
| Desempeño real en producción | 📋 Requiere el costo real del asegurado |
