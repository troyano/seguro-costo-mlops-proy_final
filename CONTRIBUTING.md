# Cómo contribuir

## Ramas

- **Permanentes:** solo `dev` (por defecto) y `prod`. Cada una corresponde a un ambiente con su propio endpoint.
- **De trabajo:** ramas cortas creadas desde `dev`, con el formato `tipo/descripcion` (por ejemplo, `feat/api-onnx` o `fix/registro-s3`). Se borran después del merge.

```
feat/...  ──PR──►  dev  ──PR──►  prod
```

1. `git switch dev && git pull`
2. `git switch -c feat/mi-cambio`
3. Commits pequeños (ver abajo).
4. PR a `dev`. Cuando el pipeline esté activo, solo se fusiona con las pruebas en verde.
5. Para pasar a producción: PR `dev → prod`.

## Commits

- En español, con prefijo: `feat:`, `fix:`, `test:`, `ci:`, `docs:`, `infra:` o `chore:`.
- Cada integrante hace commits con **su propia identidad git**, configurada solo en este repositorio:

  ```bash
  git config user.name "Tu Nombre"
  git config user.email "tu@correo"
  ```

- Si dos personas trabajaron en el cambio, se agrega al final del mensaje: `Co-Authored-By: Nombre <correo>`.

## Qué nunca se sube

Modelos (`*.onnx`, `*.joblib`, `*.pkl`), datos (`*.csv`), predicciones y archivos `.env`. El `.gitignore` los bloquea: los artefactos viven en el bucket.

## Registro de avances

Antes de empezar, lee el estado actual en [docs/AVANCES.md](docs/AVANCES.md). Al terminar, agrega tu entrada a la bitácora y actualiza el estado en el mismo PR.
