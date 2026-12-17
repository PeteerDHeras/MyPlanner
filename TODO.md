# Pendientes

- [x] Crear eventos semanales con varios días, horario y final opcional.
  - Permitir «Sin fecha de fin» mediante una regla persistente y sesiones generadas al consultar cada rango del calendario.
  - Al editar, mover, redimensionar o eliminar, preguntar «Solo esta sesión» o «Esta y las siguientes»; conservar el historial y las sesiones omitidas.
  - Migración de producción `sql/005_eventos_recurrentes_tidb.sql` aplicada según confirmación del usuario.

- [x] Empezar Finanzas como prototipo exclusivo de dev local, por petición posterior al label inicial.
  - Movimientos de ingresos/gastos en euros, saldo inicial, resumen mensual y objetivos con aportaciones y retiradas de ahorro.
  - Suscripciones mensuales/anuales con avisos en el calendario y color de gastos configurable; el gasto se registra al confirmar el pago.
  - Alcance inicial de desarrollo completado. Por petición posterior, Finanzas pasa a ser una sección normal de la aplicación también en PROD; SQLite local sigue separado de TiDB.
  - La tanda está pendiente de publicar y desplegar en Render.
  - Esquema TiDB de Finanzas preparado mediante `sql/006_finanzas_tidb.sql`, según confirmación del usuario; cualquier cambio posterior debe incluir también su migración TiDB.

- [x] Preparar la guía de integración de un asistente de IA para eventos en `docs/asistente-ia.md`.
- [x] Ampliar Finanzas en dev con categorías propias de ingresos/gastos, popup de gestión, colores y archivo/restauración.
- [x] Añadir gráfico de seis meses, gastos por categoría y presupuestos mensuales con avisos desde el 80 %.
- [x] Incluir ingresos/gastos recurrentes pendientes y movimientos programados en la evolución mensual, con barras rayadas, desglose registrado/previsto y balance estimado; sustituir previsiones por importes y fechas reales al confirmar, sin duplicados ni cambios de saldo efectivo. No requiere otra migración TiDB.
- [x] Ordenar el resumen de Finanzas: saldo actual, periodo compacto, gráfico y próximos movimientos; plegar categorías, tabla y ayuda, manteniendo las acciones principales visibles.
- [x] Estados Pendiente y Recibido/Pagado en ingresos/gastos manuales y recurrentes, búsqueda/filtros y «Volver a pendiente» sin borrar datos ni duplicar confirmaciones. Los pendientes no consumen saldo ni presupuesto y permanecen en las previsiones.
- [ ] Aplicar en TiDB `sql/009_estados_movimientos_finanzas_tidb.sql` después de 008 y antes de desplegar los estados. SQLite se migra automáticamente conservando los registros antiguos.
- [x] Mostrar próximos pagos a 60 días, vencidos recientes y siguiente vencimiento sin pagar por suscripción.
- [x] Mostrar en el Panel Principal una fila financiera con disponible, ahorros, pendientes a 30 días, tres próximos pagos y aviso de vencidos, sin retirar el resumen semanal ni exigir otra migración.
- [x] Separar Finanzas en Resumen, Movimientos, Suscripciones, Presupuestos y Ahorros; conservar pestaña y filtros al guardar.
- [x] Consultar por mes, trimestre, año, últimos 90 días y rango personalizado inclusivo de hasta 732 días. Presupuestos mensuales y situación actual independientes del periodo.
- [x] Permitir comenzar con dinero disponible y ahorros existentes separados, con meta opcional y sin contarlos como ingresos del mes.
- [x] Añadir «Empezar desde cero» explícito sin crear movimientos ficticios.
- [x] Ampliar Suscripciones a «Recurrentes» para ingresos y gastos, con frecuencias semanal, cada dos semanas, mensual, trimestral y anual; confirmación de importe/fecha reales, sin duplicados ni cambios de saldo por previsiones.
- [x] Mostrar previstos de ingresos y gastos por separado y colores propios en el calendario; conservar lo confirmado al editar o pausar.
- [x] Renombrar la tarjeta a «Ahorrado», enlazar a su gestión y permitir corregir directamente el importe de cada objetivo, conservando el historial y los permisos.
- [x] Usar botones visibles y ventanas para nuevo ingreso/gasto, ingreso/gasto recurrente, presupuesto y objetivo; borradores independientes y acciones rápidas en Resumen.
- [x] Contar en el saldo, gasto realizado, gráficos y presupuestos solo movimientos efectivos hasta hoy. Mostrar los futuros como programados e incluirlos en la previsión, sin duplicar los confirmados desde recurrentes. Corte diario, sin hora; no requiere otra migración SQL.
- [x] Añadir calendario exclusivo de Finanzas con mes/semana/día, filtros de ingresos/gastos y consulta/gestión de movimientos, sin eventos de agenda ni duplicados al confirmar.
- [x] Preparar Finanzas como sección normal de PROD, sin variable ni botón para activar/desactivar, con TiDB/TLS, fecha Europe/Madrid y un worker Gunicorn para las sesiones actuales.
- [x] Preparar diagnóstico SQL de solo lectura y guía de orden/despliegue en docs/produccion.md.
- [x] Scripts 004–008 de TiDB aplicados según confirmación del usuario; sin verificación remota desde esta conversación.
- [ ] Publicar los cambios en la rama enlazada a Render, desplegar y verificar Finanzas en producción.
- [ ] Integrar el panel de IA, propuestas y confirmación de creación/edición/eliminación tras configurar el proveedor y el presupuesto de prueba.

- [x] Añadir «Finanzas» con el indicador «Próximamente» en el panel lateral.
  - El anuncio inicial se sustituye ahora por el enlace a la sección funcional completa.

- [x] Corregir el popup de consulta y edición de eventos del calendario en pantallas estrechas y verticales con menú de escritorio.
  - Parte del popup queda oculta detrás del panel lateral; debe mostrarse completo por encima del panel y ajustarse al ancho y alto disponibles, con desplazamiento interno si hace falta.
  - Comprobar título, campos, botón de cierre y acciones Guardar/Cancelar/Eliminar en esa resolución.
  - El fallo reportado afecta al popup de revisar o editar un evento existente; el de «Nuevo evento rápido» se muestra correctamente en las capturas.

- [x] Adaptar el tamaño del calendario a la resolución y al espacio disponible, permitiendo hacerlo más grande o más pequeño.
  - Añadir un control manual de escala por porcentaje (por ejemplo, 75 %, 100 % y 125 %) para ver el calendario más grande o más pequeño según se necesite.
  - Selector de 75 % a 150 %, recordado por cuenta y navegador; altura ajustada a la pantalla y desplazamiento horizontal cuando se necesita.

- [x] Permitir al administrador ver la aplicación como otro usuario (suplantación de usuario).
  - Mostrar los datos y permisos del usuario seleccionado para comprobar exactamente lo que ve.
  - Indicar claramente cuándo está activa esta vista y permitir volver a la sesión del administrador.
  - Disponible en Ajustes → Panel de administración → Usuarios → «Ver como usuario», en modo de solo consulta, sin interrumpir la sesión del usuario.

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
