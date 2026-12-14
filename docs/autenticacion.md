# Acceso con email y Google

Cada cuenta tiene un email único y un nombre visible (2–80 caracteres, con espacios y acentos). `usuario` se conserva como clave interna para mantener las relaciones con eventos y tareas; no se introduce en el formulario de acceso.

## Activar en TiDB y Render

1. Detener la aplicación y seleccionar su base de datos en el editor SQL de TiDB. Revisar `SHOW CREATE TABLE usuario`, `eventos` y `tareas`: los scripts usan los nombres actuales del repositorio.
2. Ejecutar `sql/001_email_google_tidb.sql`. Añade email, nombre e identidad Google, sus índices únicos y permite contraseña nula para las cuentas creadas con Google.
3. En `sql/002_eliminar_cuenta_antigua_tidb.sql`, comprobar `@usuario_antiguo` (preparado para `pdelasheras`) y ejecutar primero el SELECT de previsualización. El bloque transaccional siguiente elimina esa cuenta y sus tareas/eventos. No elimina cuentas nuevas con email. Ejecutar las restricciones finales cuando no queden cuentas sin email.
4. Instalar `requirements.txt` y desplegar el código. Configurar `FLASK_ENV=production`, un `SECRET_KEY` aleatorio y estable, y las variables de TiDB. Reiniciar invalida las sesiones antiguas. La aplicación ya no borra datos automáticamente durante el arranque.
5. Crear la nueva cuenta con email y contraseña o con Google. Las cuentas nuevas tienen rol 1. Si se necesita recuperar la administración, un operador debe asignar explícitamente rol 3 al email correcto en TiDB; no se concede administración automáticamente.

La migración de estructura no borra datos. El segundo script contiene el borrado solicitado y **no se ha ejecutado**. No usar `TRUNCATE`, desactivar claves foráneas ni borrar otras cuentas.

## Configurar Google

En [Google Auth Platform](https://console.cloud.google.com/auth/overview), configurar la pantalla de consentimiento y crear un cliente OAuth de tipo **Aplicación web**. Si está en pruebas, añadir los emails de prueba.

Registrar como URI de redirección autorizado:

- Producción: `https://my-planner-pdelasheras.onrender.com/auth/google/callback`
- Local: `http://127.0.0.1:5001/auth/google/callback`

Configurar en Render `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` y `GOOGLE_REDIRECT_URI` con la URI de producción exacta. Para probar con otro puerto local, registrar y configurar también esa URI exacta. No poner el secreto en plantillas, JavaScript o Git. Google requiere HTTPS en producción; la URI se configura explícitamente y no se deriva de cabeceras enviadas por el navegador.

Se solicitan únicamente `openid email profile`. Authlib valida el estado, la firma y los claims del ID token, incluido el nonce; se usa PKCE S256 y se exige `email_verified=true`. No se guardan tokens de Google en la base de datos ni en la cookie de sesión.

## Cómo conviven los métodos

- Registro local: email, nombre y contraseña (8 caracteres como mínimo, mayúscula, minúscula y número; máximo 72 bytes por bcrypt). Email normalizado a minúsculas; no se unen alias con puntos o `+`.
- Primera entrada con Google: usa el email verificado y el nombre de Google. Después se puede cambiar el nombre desde Ajustes.
- Si ya existe una cuenta con ese email y contraseña, primero entrar con contraseña y usar **Ajustes → Vincular Google**. No se unen cuentas automáticamente por coincidencia de email.
- Una cuenta creada con Google puede crear una contraseña desde Ajustes si ha iniciado sesión en los últimos 10 minutos. Después admite ambos métodos. Cambiar una contraseña existente requiere la contraseña actual.
- Cambiar el nombre no modifica el email ni la propiedad de las tareas/eventos.
- Sin credenciales OAuth, Google aparece temporalmente deshabilitado y el acceso por email sigue disponible.

No se ha añadido envío de correo de verificación ni recuperación de contraseña. El email de registro local se valida por formato; el de Google debe estar verificado por Google. El registro no envía emails.

Se mantiene el registro de sesiones del proyecto en memoria (una sesión activa por cuenta). En Render usar un único worker, como el `Procfile` actual; con varios workers o instancias habría que compartir las sesiones activas en base de datos o Redis.

## Comprobaciones

Ejecutar `python -m unittest discover -s tests -v`. Las pruebas ejercitan las rutas y las operaciones SQL con una base SQLite temporal adaptada a los placeholders de MySQL, y simulan las respuestas de Google. No sustituyen la ejecución de los scripts contra TiDB ni una autorización real con las credenciales del cliente.

Referencias: [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect), [Authlib Flask](https://docs.authlib.org/en/stable/oauth2/client/web/flask.html), [DDL de TiDB](https://docs.pingcap.com/tidb/stable/sql-statement-alter-table/).
