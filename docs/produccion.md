# Preparación de MyPlanner para producción

El usuario ha solicitado preparar la salida a PROD. El código y las instrucciones quedan preparados; esta tanda no se ha subido a GitHub ni desplegado en Render y no se ha ejecutado SQL contra TiDB. Los datos locales de `.dev/` siguen separados de producción.

## Scripts de TiDB y orden

Seleccionar `myplanner_db` en el editor de TiDB. Ejecutar primero [comprobar_despliegue_tidb.sql](../sql/comprobar_despliegue_tidb.sql): solo consulta columnas, índices y relaciones; muestra `OK` o `FALTA`, agrupado por migración. Comprobar que `base_actual` sea `myplanner_db`. El resultado local no verifica el servidor remoto hasta que se ejecute allí.

Actualización del 17 de diciembre: el usuario confirma que todos los scripts están aplicados. La tabla siguiente conserva el orden y los requisitos; ya no hay migraciones pendientes de confirmación en esta tanda. No se ha realizado una verificación remota desde aquí.

| Orden | Script | Estado conocido |
| --- | --- | --- |
| 1 | [004_mejoras_calendario_tidb.sql](../sql/004_mejoras_calendario_tidb.sql) | Confirmado por el usuario: categorías, avatar y todo el día. |
| 2 | [005_eventos_recurrentes_tidb.sql](../sql/005_eventos_recurrentes_tidb.sql) | Confirmado por el usuario: repetición semanal de eventos. |
| 3 | [006_finanzas_tidb.sql](../sql/006_finanzas_tidb.sql) | Confirmado por el usuario: base de Finanzas. |
| 4 | [007_categorias_presupuestos_finanzas_tidb.sql](../sql/007_categorias_presupuestos_finanzas_tidb.sql) | Confirmado por el usuario: categorías financieras, presupuestos e inicio. |
| 5 | [008_movimientos_recurrentes_finanzas_tidb.sql](../sql/008_movimientos_recurrentes_finanzas_tidb.sql) | Confirmado por el usuario: ingresos/gastos recurrentes y categoría de ingresos del calendario. |

Ejecutar las sentencias de cada script en orden, una a una. En 006, 007 y 008, si la consulta devuelve filas en `sql_pendiente`, copiar y ejecutar esas sentencias de relaciones antes de continuar. Repetir el diagnóstico al terminar: las tres listas deben mostrar todo `OK`. Conserva los datos y, si una sentencia falla, resolver esa causa antes de seguir.

`sql/dev_schema.sql` y `sql/dev_finance_schema.sql` son exclusivamente SQLite y no se ejecutan en TiDB. No se repiten los scripts 001/002 del cambio de cuentas para este despliegue. El calendario exclusivo de Finanzas y el corte por fecha efectiva no añaden otra migración: utilizan las tablas anteriores.

Las migraciones DDL no se tratan como una única transacción de datos. Conservar una copia recuperable de producción antes de aplicarlas. No copiar `.dev/myplanner.sqlite`, credenciales de pruebas ni la demo a TiDB.

## Variables de Render

Mantener los valores actuales de `SECRET_KEY`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` y las tres variables Google. La redirección Google de producción sigue siendo `https://my-planner-pdelasheras.onrender.com/auth/google/callback` si ese sigue siendo el dominio publicado.

```text
FLASK_ENV=production
MYPLANNER_DEV=0
FINANCE_ENABLED=0
APP_TIMEZONE=Europe/Madrid
```

Después de aplicar y comprobar las migraciones, `FINANCE_ENABLED=1` habilita Finanzas en producción. Con 0, sigue deshabilitada fuera de dev. No se activa por el mero hecho de crear las tablas. La aplicación rechaza arrancar en producción con `MYPLANNER_DEV=1` y exige `SECRET_KEY`. La configuración de ejemplo está en [.env.example](../.env.example); no contiene secretos.

Con los scripts ya confirmados, preparar en Render las cuatro variables anteriores usando `FINANCE_ENABLED=1`. En el servicio, abrir **Environment → Edit** y añadir o actualizar sus valores sin comillas. Mantener las credenciales existentes. Elegir **Save only** mientras el código continúe local: Render guarda la configuración para el siguiente despliegue sin reiniciar ahora el servicio. Según la [documentación de Render](https://render.com/docs/configure-environment-variables), `Save and deploy` reutiliza la compilación existente y `Save, rebuild, and deploy` inicia una nueva compilación; ninguna opción sube los cambios locales a GitHub.

Para TiDB Cloud se mantienen TLS, validación de certificado y de nombre del servidor. Si `DB_SSL_CA` no se configura o está vacía, se usa `/etc/ssl/certs/ca-certificates.crt` en Render. No establecer una ruta de certificado de Windows en el servidor Linux.

La fecha financiera usa `APP_TIMEZONE`, con `Europe/Madrid` por defecto. Se ha añadido `tzdata` a requirements para que [zoneinfo encuentre los datos también en Windows](https://docs.python.org/3/library/zoneinfo.html#data-sources). Así se evita que el saldo diario dependa de la fecha UTC del host al cruzar medianoche. Cambiar la zona modifica cuándo se hacen efectivos los movimientos de una fecha.

## Comprobaciones antes de publicar

En local:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -B -W ignore::DeprecationWarning -m unittest discover -s tests -v
node tests/planner-ui.test.js
node tests/categories.test.js
node --check static/js/finance-calendar.js
```

En el entorno de producción, con sus variables configuradas, las siguientes comprobaciones no muestran credenciales:

```sh
python scripts/check_production.py
python scripts/check_production.py --database
```

La primera valida la configuración sin conectarse. La segunda consulta exclusivamente metadatos de TiDB y termina con código de error si falta algún objeto esperado. No hace migraciones ni inserta movimientos. Es una comprobación de estructura; no sustituye la prueba funcional real del motor. El SQL equivalente se puede volver a generar con `python scripts/check_production.py --export-sql` sin conexión.

Las pruebas Python usan bases temporales y un pool MySQL simulado para comprobar el aislamiento y las opciones TLS; no certifican una ejecución real de las consultas financieras en TiDB.

## Despliegue y verificación

1. Aplicar los scripts pendientes en TiDB y verificar todo `OK`.
2. Revisar la tanda local y publicar los commits cuando se autorice. El comando de instalación sigue siendo `pip install -r requirements.txt`.
3. El [Procfile](../Procfile) arranca `gunicorn --workers 1 --threads 4 --timeout 60 app:app`. Si Render tiene un Start Command escrito manualmente, actualizarlo al mismo comando.
4. Mantener `FINANCE_ENABLED=0` durante la primera revisión del código desplegado si aún no se ha terminado la comprobación de estructura. Activar con 1 una vez que pase.
5. Verificar email/Google, inicio de Finanzas sin datos o a cero, registro y edición, ingresos/gastos recurrentes, presupuestos, ahorro, corte por fecha y calendario independiente. Un gasto futuro debe aparecer como programado sin restarse hoy.
6. Comprobar dos cuentas distintas y «Ver como usuario» en solo consulta. No dejar datos ficticios en las cuentas reales.

El servidor mantiene actualmente el registro de sesiones en memoria del proceso. Por eso se fija un worker y una instancia: antes de escalar a varios procesos o réplicas hay que compartir sesiones en un almacén persistente. Reiniciar el proceso puede pedir iniciar sesión otra vez.

Para desactivar solo Finanzas, volver a `FINANCE_ENABLED=0` y reiniciar el servicio. Las tablas y movimientos se conservan; las migraciones no se revierten borrando datos. Esta opción no modifica las credenciales ni la base existente.
