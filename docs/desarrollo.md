# Desarrollo local

La rama de trabajo es `dev`. Los cambios de esta tanda no se han subido a GitHub ni desplegado en Render.

Desde la carpeta del proyecto, en PowerShell:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -B dev.py
```

Abrir [MyPlanner local](http://127.0.0.1:5100). El proceso escucha únicamente en `127.0.0.1`. El puerto se configura en `.env.dev`; el valor inicial es 5100. Si todavía no hay entorno Python, crearlo con `python -m venv venv` antes de instalar las dependencias.

`dev.py` crea automáticamente `.env.dev` con una clave aleatoria y `.dev/myplanner.sqlite` con el esquema completo. Ambos están ignorados por Git. Los usuarios, categorías, avatares, tareas y eventos locales son independientes de TiDB. Las cuentas de producción no aparecen aquí: registra una cuenta de prueba local. Reiniciar conserva los datos y vuelve a pedir iniciar sesión cuando se pierde el registro de sesiones en memoria.

La franja «Desarrollo local» permite distinguirlo de Render. El servidor recarga el código Python al editarlo; para CSS y JavaScript, recargar el navegador. `dev.py` no se usa como comando de arranque en Render.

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
- Categorías tiene su página y entrada de menú. Los selectores permiten abrir su gestión sin perder el formulario y actualizan las opciones al regresar a la pestaña.
- Avatar de Google como valor inicial; foto personalizada guardada en la base de datos, exclusiva de MyPlanner. Las imágenes se validan y convierten a WebP de 256×256. Puede restaurarse la foto de Google o las iniciales.
- Recuperación por correo: pendiente, excluida de esta tanda.

## Comprobaciones

```powershell
.\venv\Scripts\python.exe -W ignore::DeprecationWarning -m unittest discover -s tests -v
node tests/planner-ui.test.js
```

Las pruebas usan SQLite temporal y simulan Google. No conectan con TiDB ni ejecutan migraciones contra producción.

## Pasar a Render después de revisar dev

1. Ejecutar manualmente las sentencias de `sql/004_mejoras_calendario_tidb.sql` en TiDB, una por una. La migración añade columnas y tablas; no elimina datos. `sql/dev_schema.sql` es solo para SQLite y **no se ejecuta en TiDB**.
2. Revisar y guardar los cambios en `dev`; llevarlos a `main` cuando se decida publicar. No se ha hecho push ni merge en esta tarea.
3. Render mantiene el arranque `gunicorn app:app` y las variables de producción. No establecer `MYPLANNER_DEV=1` en Render. Las credenciales y redirección Google de producción siguen siendo las de la aplicación publicada.
