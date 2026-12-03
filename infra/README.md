# infra

Infraestructura en la nube (fase C1). La nube elegida es **Azure**: recursos, permisos, secretos y endpoints en [docs/infraestructura-azure.md](../docs/infraestructura-azure.md).

En local, `docker-compose.yml` cumple el mismo papel con RustFS (compatible con S3). El código pasa de uno a otro cambiando la variable `ALMACENAMIENTO` (`s3` o `azure`).
