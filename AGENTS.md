# Criterios de trabajo de MyPlanner

## Bases de datos

- Desarrollo local usa SQLite; producción usa TiDB. Cada cambio de esquema debe contemplar ambos motores.
- Actualizar el esquema SQLite y su inicialización/migración local, conservando los datos existentes.
- Preparar también una migración numerada compatible con TiDB en `sql/`, con orden de ejecución y requisitos claros, aunque la funcionalidad siga en dev.
- No entregar scripts SQLite como instrucciones para TiDB. Mantener diferenciados los archivos `dev_*` y `*_tidb.sql`.
- Al informar de un cambio de base de datos, indicar qué script TiDB corresponde y si está pendiente de aplicación o el usuario ha confirmado ejecutarlo.
- Las pruebas automáticas utilizan datos temporales; no ejecutar migraciones contra TiDB como parte de las comprobaciones locales.

## Alcance actual de Finanzas

- Finanzas continúa desactivada por defecto fuera de dev. Preparar su esquema en TiDB no autoriza a desplegarla; la preparación de activación en PROD se autorizó el 17 de diciembre, como se indica abajo.
- El usuario ha confirmado que ha dejado preparada la base de TiDB después de recibir `sql/006_finanzas_tidb.sql`. Es una confirmación del usuario, no una verificación remota del esquema.
- Posteriormente, el 17 de diciembre, el usuario confirmó que todos los scripts de TiDB están aplicados y pidió la guía de variables de Render. 004–008 quedan confirmados por el usuario; no se ha verificado el esquema remotamente desde aquí.
- El 17 de diciembre el usuario ha pedido preparar todo para PROD y un calendario exclusivo de Finanzas. Esto autoriza preparar código, migraciones y activación mediante `FINANCE_ENABLED=1`, con el módulo desactivado por defecto fuera de dev. No se ha autorizado todavía publicar o desplegar esta tanda; no ejecutar SQL remoto ni subir datos de SQLite.
