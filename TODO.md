# Pendientes

- [x] Añadir categorías de eventos propias de cada usuario.
  - Permitir crear y gestionar categorías con un nombre y un color, independientes de las de otros usuarios.
  - Ofrecer una paleta de colores principales y permitir elegir un color personalizado.
  - Permitir asignar o cambiar la categoría al crear y editar un evento, y reflejar su color en el calendario (la pestaña Eventos se ha retirado).
  - Usar «Sin especificar» como categoría predeterminada, inicialmente con el azul actual de los eventos.
  - Permitir cambiar también el color de «Sin especificar» para cada usuario.

- [x] Corregir la validación de fecha y hora de fin en eventos que abarcan varios días.
  - Caso que falla: inicio el día 01 a las 20:00 y fin el día 04 a las 08:00; se rechaza indicando que la hora de fin debe ser posterior.
  - Comparar fecha y hora completas: si la fecha de fin es posterior, permitir cualquier hora de fin, aunque sea menor que la de inicio.
  - Aplicar la restricción de hora de fin posterior únicamente cuando ambas fechas sean iguales; no imponer una comparación de horas aislada para días distintos.
  - Revisar esta validación en creación, edición y calendario/API.

- [x] Recordar la vista seleccionada del calendario en Panel Principal: Mes, Semana o Día.
  - Restaurar la última selección al recargar la página o volver al Panel Principal.

- [ ] Implementar «He olvidado mi contraseña» para cuentas con email y contraseña.
  - Añadir el enlace en la pantalla de inicio de sesión.
  - Configurar un servicio de envío de emails y sus variables de entorno.
  - Enviar un enlace de recuperación con token aleatorio, de un solo uso y con caducidad; guardar únicamente su hash.
  - Mostrar la misma respuesta tanto si el email existe como si no y limitar los intentos de solicitud.
  - Permitir establecer una contraseña nueva e invalidar el token y las sesiones anteriores.
  - Orientar a las cuentas que acceden únicamente con Google a continuar con Google.
  - Probar enlaces válidos, caducados y reutilizados, y el cambio de contraseña completo.

- [x] Implementar un avatar funcional y editable desde Ajustes.
  - Para cuentas de Google, mostrar inicialmente la foto de perfil de Google.
  - Permitir sustituirla por un avatar propio exclusivo de MyPlanner, sin cambiar la foto de Google.
  - Conservar el avatar personalizado al volver a iniciar sesión con Google.
  - Para cuentas sin Google, permitir añadir y cambiar el avatar desde Ajustes.
  - Mostrar el avatar elegido en el panel lateral y mantener las iniciales como alternativa cuando no haya imagen.

- [x] Volver siempre al calendario del Panel Principal al crear, editar o eliminar tareas/eventos.
- [x] Añadir «Todo el día» sin exigir horas, incluyendo completas las fechas de inicio y fin.
- [x] Separar Categorías de Ajustes y quitar la pestaña Eventos del menú.
- [x] Alinear iconos del menú y destacar Panel Principal.
- [x] Preparar la rama dev y un entorno local con SQLite independiente de TiDB.

La recuperación de contraseña por correo queda fuera de esta tanda, por decisión del usuario.

- [x] Permitir crear, editar, mover y eliminar eventos pasados, con o sin «Todo el día», conservando la validación del rango.
