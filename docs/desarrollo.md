# Desarrollo local

La rama de trabajo es `dev`. Revisa los cambios en el entorno local antes de llevarlos a `main` y desplegarlos en Render.

Desde la carpeta del proyecto, en PowerShell:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -B dev.py
```

Abrir [MyPlanner local](http://127.0.0.1:5100). El proceso escucha únicamente en `127.0.0.1`. El puerto se configura en `.env.dev`; el valor inicial es 5100. Si todavía no hay entorno Python, crearlo con `python -m venv venv` antes de instalar las dependencias.

`dev.py` crea automáticamente `.env.dev` con una clave aleatoria y `.dev/myplanner.sqlite` con el esquema completo. Ambos están ignorados por Git. Los usuarios, categorías, avatares, tareas y eventos locales son independientes de TiDB. Las cuentas de producción no aparecen aquí: registra una cuenta de prueba local. Reiniciar conserva los datos y vuelve a pedir iniciar sesión cuando se pierde el registro de sesiones en memoria.

La franja «Desarrollo local» permite distinguirlo de Render. El servidor recarga el código Python al editarlo; para CSS y JavaScript, recargar el navegador. `dev.py` no se usa como comando de arranque en Render.

## Cambios de base de datos

Cada modificación de esquema debe incluir tanto SQLite local como su migración numerada para TiDB en `sql/`, incluso para funcionalidades todavía en dev. Hay que mantener los datos existentes, diferenciar los scripts de cada motor y comunicar cuáles deben ejecutarse antes de publicar.

El usuario ha confirmado que todos los scripts de TiDB 004–008 están aplicados. Finanzas forma parte normal de la aplicación; queda publicar el código para que Render la despliegue. Las siguientes modificaciones de tablas o columnas deben incluir también su actualización para TiDB.

La ampliación de categorías financieras, presupuestos e inicio con ahorros incluye `sql/007_categorias_presupuestos_finanzas_tidb.sql`, después de 006, incluidas las relaciones de `sql_pendiente`. SQLite se actualiza al arrancar `dev.py`, conservando los datos existentes. No ejecutar el esquema `dev_finance_schema.sql` en TiDB.

Los ingresos/gastos recurrentes añaden `sql/008_movimientos_recurrentes_finanzas_tidb.sql`, después de 007, incluida la relación de `sql_pendiente`. En SQLite se amplía el CHECK de frecuencias mediante copia de tabla en un savepoint, conservando claves y pagos; TiDB no necesita esa reconstrucción. La aplicación en TiDB está confirmada por el usuario, sin ejecución remota desde aquí.

La mejora de estados financieros añade `sql/009_estados_movimientos_finanzas_tidb.sql`, pendiente después de 008 y antes de publicar el código. Añade `finance_entries.estado` con valor inicial confirmado, conservando los datos. SQLite añade automáticamente la columna al iniciar `dev.py`. No ejecutar la migración contra TiDB desde las pruebas.

## Google en local

El registro con email funciona sin Google. Para probar Google, registrar en su cliente OAuth esta redirección exacta:

```text
http://127.0.0.1:5100/auth/google/callback
```

Añadir el ID y secreto del cliente en `.env.dev` como `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`. Reiniciar dev. El script calcula la redirección a partir del puerto local y no hereda las credenciales OAuth de `.env` o del entorno de producción. No subir `.env.dev` ni copiar datos de producción a la base local.

## Cambios de esta tanda

- Calendario como vista única de eventos. `/eventos` redirige a `/dashboard#calendar`.
- Crear, editar, eliminar o completar una tarea/evento vuelve al calendario. Se recuerda la vista Mes/Semana/Día y la fecha visible por cuenta y navegador.
- Eventos pasados: se pueden crear, editar, mover, redimensionar y eliminar; se siguen validando los formatos y que el final sea posterior al inicio.
- Eventos de varios días: se compara fecha y hora completas. «Todo el día» guarda 00:00–23:59 e incluye ambos días; FullCalendar recibe un final exclusivo al día siguiente.
- Categorías propias de cada cuenta, con colores de paleta o personalizados. «Sin especificar» empieza en azul y su color es editable. Al eliminar otra categoría, sus eventos vuelven a la predeterminada.
- Categorías se gestiona en un popup desde el calendario o los formularios, con selectores que muestran nombre y color sin perder los datos del formulario.
- Escala del calendario del 75 % al 150 %, guardada por usuario y navegador. La altura se adapta a la pantalla y permite desplazamiento horizontal al ampliar en espacios estrechos.
- El popup de consulta y edición aparece por encima del panel lateral, con cabecera y acciones visibles y desplazamiento interno en pantallas pequeñas.
- Finanzas es una sección funcional en dev y producción, descrita en [Finanzas](finanzas-local.md), sin activación opcional.
- El Panel Principal muestra también un resumen financiero encima del calendario: disponible, ahorro reservado, pagos pendientes a 30 días, tres próximos vencimientos y aviso de vencidos recientes. Sin configurar, ofrece un enlace al inicio financiero. No requiere otra migración SQL.
- Finanzas se organiza en seis pestañas, incluido su calendario independiente, con consulta por mes, trimestre, año, últimos 90 días o rango personalizado. Los filtros y la pestaña viajan en la URL y se conservan al guardar. Presupuestos tiene su mes propio; saldo y reservas muestran la situación actual. No requiere otra migración SQL.
- Eventos semanales con varios días, final opcional y elección de una sesión o esta y las siguientes al guardar/eliminar. Las fechas representan la hora local del calendario; no se convierten en incrementos UTC de 168 horas.
- Guía de integración del asistente de IA: [asistente-ia.md](asistente-ia.md). No hay llamadas de pago ni un chat conectado todavía.
- Administradores: Ajustes → Panel de administración → Usuarios → «Ver como usuario». Muestra los datos y permisos de esa cuenta en modo de solo consulta, con un aviso y «Volver a mi cuenta». Se comprueba la sesión y el rol del administrador en cada acceso; no se cambia ni se cierra la sesión del usuario seleccionado. Los cambios se rechazan también en el servidor. Esta mejora no requiere otra migración SQL.
- Avatar de Google como valor inicial; foto personalizada guardada en la base de datos, exclusiva de MyPlanner. Las imágenes se validan y convierten a WebP de 256×256. Puede restaurarse la foto de Google o las iniciales.
- Recuperación por correo: pendiente, excluida de esta tanda.

## Comprobaciones

```powershell
.\venv\Scripts\python.exe -W ignore::DeprecationWarning -m unittest discover -s tests -v
node tests/planner-ui.test.js
node tests/categories.test.js
```

Las pruebas usan SQLite temporal y simulan Google. No conectan con TiDB ni ejecutan migraciones contra producción.

## Pasar a Render después de revisar dev

La preparación de PROD queda recogida en [produccion.md](produccion.md), con diagnóstico SQL, scripts y orden, variables de Render y verificación. Todos los scripts 004–008 están confirmados por el usuario. El calendario financiero no necesita otra migración.

Finanzas está disponible al iniciar sesión, sin variable de activación. En local se usa `dev.py`; Render utiliza `FLASK_ENV=production`, `MYPLANNER_DEV=0` y el Procfile con un worker y cuatro hilos. Esta tanda sigue sin publicar ni desplegar. Las credenciales y redirección Google existentes se conservan.
