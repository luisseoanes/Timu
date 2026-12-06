# Respaldo y restauración (Sección C)

> **Solo respalda la base.** Los archivos del almacenamiento S3 (adjuntos clínicos, contratos y fórmulas
> en PDF) **no se copian**: una restauración los deja enlazados y sin contenido si el bucket se perdió.
> Se decidió respaldarlos (problema de diseño 15 de la
> [auditoría](../../docs/auditoria-requisitos/problemas-de-diseno.md)); hasta entonces, el bucket se
> protege aparte. Y hoy no corre en ningún entorno desplegado: el Postgres de staging solo tiene la copia
> diaria propia de Railway (desde el 2026-12-06), sin restauración probada. La unidad 55, que lo termina,
> espera al acceso a Google Cloud (decidido el 2026-12-06): allí puede que la base y los archivos se
> respalden con lo nativo y este contenedor quede para la copia en otro proveedor. Las decisiones, en
> [lo que falta en el código](../../docs/pendiente-en-el-codigo.md).

El servicio `respaldos` de `docker-compose.yml` corre `respaldar.sh` todos los días a las
2:00 a.m. (hora de Colombia):

1. `pg_dump` en formato custom comprimido, con su suma SHA-256.
2. Copia a almacenamiento S3 compatible (AWS S3 o DigitalOcean Spaces) si `RESPALDO_BUCKET` está
   definido. Sin bucket, el script avisa: un respaldo que solo vive en el mismo servidor no
   protege contra la pérdida del servidor.
3. Borra las copias locales con más de `RETENCION_DIAS` (7 por defecto). La retención
   remota se configura con una regla de ciclo de vida en el bucket (recomendado: 30 diarios).

Respaldo manual:

```bash
docker compose exec respaldos respaldar.sh
```

## Restauración probada

Restaura siempre en una base **nueva** y compara filas por tabla contra la base de origen:

```bash
docker compose exec -e ORIGEN_DB=timu respaldos \
  restaurar.sh s3://<bucket>/respaldos/timu-timu-<marca>.dump timu_prueba_restauracion
```

El informe queda en `/respaldos/restauracion-<base>-<marca>.txt` y termina con
`RESULTADO: restauracion completa y verificada`. Además de las filas, compara con el origen lo
que protege los datos: los permisos de `timu_app` en cada tabla, las tablas con RLS y sus
políticas, los triggers y los permisos por defecto. Una base con todas las filas pero sin los
`GRANT` no la puede leer la aplicación, y antes pasaba por buena. Por eso el respaldo ya no usa
`--no-privileges`. El job «Stack con un solo comando» del CI respalda y restaura en cada
empuje a `main`. Las filas se comparan con el origen tal como está al terminar la restauración: si la
aplicación sigue escribiendo, una tabla que creció desde el volcado sale como diferencia aunque
el respaldo esté completo. Por eso el CI detiene `worker` y `beat` antes; con la aplicación en
marcha, una diferencia en una tabla que se escribe sola (encuestas, mensajes, tareas) se mira
antes de darla por pérdida.

El rol `timu_app` es del clúster, no de la base, y `pg_dump` no lo lleva. Si se restaura en un
servidor nuevo, `restaurar.sh` lo crea sin login y con los límites de tiempo de las
migraciones (`test_restaurar_crea_el_rol_como_las_migraciones` vigila que coincidan), y
`inicializar` le da login y clave al arrancar el stack. Ese archivo es la evidencia que exige el
criterio de aceptación: debe generarse en el ambiente de pruebas antes de cada salida a
producción y guardarse con el acta de la fase.

Para volver a producción desde un respaldo: detener `api`, `worker` y `beat`, restaurar en
una base nueva, verificar el informe, apuntar `POSTGRES_DB` a la base restaurada y
levantar los servicios.
