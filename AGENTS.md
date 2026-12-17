# Criterios de trabajo de MyPlanner

## Bases de datos

- Desarrollo local usa SQLite; producción usa TiDB. Cada cambio de esquema debe contemplar ambos motores.
- Actualizar el esquema SQLite y su inicialización/migración local, conservando los datos existentes.
- Preparar también una migración numerada compatible con TiDB en `sql/`, con orden de ejecución y requisitos claros, aunque la funcionalidad siga en dev.
- No entregar scripts SQLite como instrucciones para TiDB. Mantener diferenciados los archivos `dev_*` y `*_tidb.sql`.
- Al informar de un cambio de base de datos, indicar qué script TiDB corresponde y si está pendiente de aplicación o el usuario ha confirmado ejecutarlo.
- Las pruebas automáticas utilizan datos temporales; no ejecutar migraciones contra TiDB como parte de las comprobaciones locales.

## Alcance actual de Finanzas

- El 17 de diciembre el usuario aclaró que Finanzas debe formar parte normal de la aplicación al publicar en PROD, sin variable ni botón para activar/desactivar el módulo. Se ha retirado el bloqueo por entorno y la configuración de activación.
- El usuario confirmó que todos los scripts de TiDB 004–008 están aplicados. Es una confirmación del usuario, no una verificación remota del esquema.
- Los estados reversibles de ingresos/gastos añaden `sql/009_estados_movimientos_finanzas_tidb.sql`, pendiente de aplicar después de 008 y antes de desplegar esta mejora. SQLite se migra automáticamente al iniciar dev, conservando los movimientos existentes como confirmados.
- Desarrollo conserva SQLite local y producción TiDB. No subir datos de SQLite ni ejecutar SQL remoto como parte de las pruebas.
- La tanda sigue local, pendiente de publicación en la rama que despliega Render. El usuario está confirmando los pasos restantes; no confundir una pregunta de confirmación con una orden de publicar.
