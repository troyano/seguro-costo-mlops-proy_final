# infra

Definiciones de la infraestructura en la nube (fase C1): bucket, registro de imágenes, un servicio por ambiente y credenciales del pipeline.

El proveedor se elige cuando el sistema funcione de punta a punta en local. Mientras tanto, el entorno local de `docker-compose.yml` cumple el mismo papel: el bucket local habla la API de S3, así que el código no cambia al pasar a la nube.
