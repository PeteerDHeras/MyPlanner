# Finanzas

Disponible en `http://127.0.0.1:5100/finanzas` después de arrancar `dev.py` e iniciar sesión. Se trabaja en euros y con datos SQLite separados por usuario.

## Alcance actual

- Inicio guiado con dinero disponible, ahorros existentes, nombre de la reserva y meta opcional. Se puede empezar a cero.
- Ingresos y gastos: crear, editar y eliminar movimientos con concepto, fecha, categoría y notas.
- Categorías propias de ingresos y gastos con nombre y color; gestión desde un popup sin perder el formulario abierto. Se pueden archivar y restaurar conservando su histórico.
- Seis pestañas: Resumen, Movimientos, Calendario, Recurrentes, Presupuestos y Ahorros.
- Botones visibles para nuevo ingreso, nuevo gasto, crear presupuesto y nuevo objetivo. Abren ventanas con el tipo fijado y borradores separados.
- Consulta por mes, trimestre, año, últimos 90 días o rango personalizado, con ingresos, gastos y balance del periodo.
- Gráfico mensual y desglose de gastos por categoría, con tabla accesible de importes.
- Presupuestos mensuales por categoría de gasto, con avisos desde el 80 %, al alcanzar el límite y al superarlo.
- Saldo inicial editable y colores separados de ingresos y gastos en el calendario.
- Ingresos y gastos recurrentes: semanal, cada dos semanas, mensual, trimestral o anual. Fecha final opcional, activación/pausa y avisos en el calendario.
- Objetivos de ahorro: importe objetivo, aportaciones, retiradas, corrección directa del importe ahorrado y archivo de objetivos vacíos.

Los importes se guardan en céntimos enteros. El saldo efectivo se calcula como saldo inicial + ingresos recibidos − gastos pagados con fecha de hoy o anterior. Los pendientes nunca se hacen efectivos por llegar su fecha: requieren confirmación. Los confirmados con fecha futura quedan programados hasta ese día, sin modificar antes el saldo, los totales efectivos, el gasto realizado ni los presupuestos. Las aportaciones de ahorro reservan saldo; no cuentan como gastos. El disponible es el saldo efectivo menos las reservas. No se puede retirar de un objetivo más de lo reservado ni hacer una aportación superior al disponible, y un ingreso pendiente o futuro no financia una reserva de hoy.

El corte es diario: los movimientos guardan fecha, sin hora. Se vuelve a calcular al consultar la página, sin necesitar una tarea programada que cambie los registros a medianoche. En Movimientos aparecen como «Programado» y se puede corregir su fecha o eliminarlos. La previsión del panel y de Finanzas incluye también estos movimientos manuales futuros, sin duplicarlos si proceden de una recurrencia confirmada para una fecha posterior.

## Cómo empezar

El Panel Principal incluye «Tu dinero de un vistazo», una fila propia encima del calendario que conserva el resumen semanal. Muestra disponible, ahorro reservado y total pendiente de hoy a dentro de 30 días, con los tres próximos vencimientos y un aviso de vencidos de los últimos 31 días. Los pendientes todavía no están descontados del disponible. Incluye enlaces a Finanzas y a la lista completa; si no hay configuración inicial, ofrece el enlace para empezar. Este resumen está disponible también en producción y respeta «Ver como usuario».

«Tu punto de partida» aparece en una cuenta sin configuración ni movimientos previos. Hay que separar el dinero disponible de los ahorros: por ejemplo, 1.200 € disponibles y 500 € ahorrados producen un saldo inicial total de 1.700 €, una reserva de 500 € y un disponible de 1.200 €. Estos importes no se registran como ingresos del mes. Guardar de nuevo la misma configuración inicial se rechaza para evitar duplicar las reservas.

El botón «Empezar desde cero» permite omitir la introducción de cantidades: configura ambos importes a cero sin crear objetivos ni movimientos ficticios. El usuario también puede rellenar el inicio o comenzar directamente registrando sus propios movimientos.

Si ya tenías datos, se conservan y no se vuelve a presentar el inicio como nuevo. El saldo inicial se puede corregir desde Configuración y las reservas se gestionan desde Ahorros.

La tarjeta «Ahorrado» enlaza a Ahorros y suma lo reservado en todos los objetivos, incluido «Ahorros iniciales». Cada objetivo dispone de «Corregir importe ahorrado» para escribir su saldo real, también cero: se guarda la diferencia en el historial sin modificar el saldo total ni crear un ingreso/gasto. Subir el ahorro exige suficiente disponible; la corrección comprueba propietario y modo de solo consulta. Si las reservas superan el saldo registrado, un aviso enlaza a Configuración y a la corrección del ahorro. No se corrigen las cantidades del usuario automáticamente.

## Pestañas y periodos

- **Resumen:** disponible, ahorro y saldo total; un selector de periodo compacto y plegado; gráfico y próximos movimientos en dos columnas cuando hay espacio. Gastos por categoría, tabla y ayuda quedan plegados. Solo dos acciones rápidas, nuevo ingreso/gasto; presupuesto y objetivos mantienen sus botones en sus pestañas. Configuración tiene un enlace en la cabecera.
- **Movimientos:** lista unificada de movimientos manuales y recurrentes del periodo, con pendientes, recibidos y pagados; búsqueda y filtros de estado. Botones «Nuevo ingreso» y «Nuevo gasto», con formularios separados en ventanas y popup de categorías.
- **Calendario:** vistas de mes, semana y día, con filtros de ingresos/gastos. Solo muestra datos financieros del usuario, sin tareas ni eventos de agenda; permite consultar el estado y acceder al movimiento o a su confirmación.
- **Recurrentes:** ingresos/gastos programados, incluyendo suscripciones. Botones «Ingreso recurrente» y «Gasto recurrente». Próximos movimientos y vencimientos del periodo son desplegables para mantener la página compacta. El parámetro interno `pestana=suscripciones` se conserva para los enlaces anteriores.
- **Presupuestos:** límites y gasto registrado de un mes, con su propio selector mensual.
- **Ahorros:** reservas y objetivos actuales, sin filtrarlos por fechas.

El periodo se aplica a movimientos, su desglose y los vencimientos consultados. Año y trimestre utilizan periodos naturales; últimos 90 días incluye hoy. Un rango personalizado incluye ambas fechas y admite hasta 732 días. Las fechas incompletas, invertidas o fuera del límite muestran un aviso y vuelven al mes actual. Las consultas y los gráficos siguen separados por usuario.

En Resumen, al elegir un mes se conserva el gráfico de los seis meses anteriores como contexto, con su etiqueta explícita; el desglose y los totales corresponden al mes elegido. En las demás modalidades el gráfico se limita al periodo consultado, incluso si empieza o termina a mitad de mes. Las barras largas tienen desplazamiento horizontal dentro del gráfico en móvil.

Saldo y ahorros son acumulados actuales y llevan una etiqueta que los distingue de las cifras del periodo. «Próximos pagos» mantiene su ventana desde hoy de 60 días, independiente de la consulta histórica. Los presupuestos se calculan siempre por mes; consultar un año no acumula gastos de otros meses contra un único límite mensual.

La pestaña y los filtros se conservan en la URL y al guardar o eliminar desde sus formularios, también si se rechaza un dato. Los enlaces anteriores `#finance-movements`, `#finance-budgets`, `#finance-upcoming`, etc. abren la pestaña correspondiente. Las ventanas se pueden cancelar con el botón o Escape; ingreso y gasto mantienen borradores independientes. Las acciones de creación se bloquean al consultar como otro usuario.

## Categorías, presupuestos y gráficos

Las categorías financieras son independientes de las categorías de eventos. Se ofrecen siete categorías iniciales editables. Las antiguas etiquetas libres se convierten una sola vez en categorías, conservando movimientos e importes; renombrar o archivar no vuelve a crear la categoría original.

Cada presupuesto corresponde a una categoría de gasto y un mes. Cuenta únicamente los gastos registrados: no incluye reservas de ahorro, ingresos ni suscripciones pendientes de pago. Quitar el presupuesto conserva los movimientos. Tiene su selector mensual independiente del periodo de consulta. Los meses sin movimientos se muestran a cero en el gráfico. Seleccionar una barra muestra su detalle, sin cambiar el periodo del resto de la página.

## Movimientos recurrentes y calendario

Una nómina es un ingreso recurrente; gasolina, compra semanal y suscripciones son gastos recurrentes. La categoría se elige entre las del tipo correspondiente. El tipo se conserva al editar para no alterar su histórico. Las suscripciones anteriores se mantienen como gastos.

El primer vencimiento es la referencia de repetición. Semanal y cada dos semanas avanzan 7 y 14 días. Mensual, trimestral y anual avanzan 1, 3 y 12 meses conservando su día: un día 31 se ajusta al último día de los meses cortos y vuelve al 31 cuando existe. Las anuales conservan el 29 de febrero al volver a un año bisiesto.

Los avisos son eventos de todo el día, con nombre e importe. Usan «Gastos» o «Ingresos» según el tipo, con colores independientes en Configuración. El calendario y el selector de periodo generan solo los vencimientos consultados; recargar no los duplica.

Un aviso no es un movimiento registrado. «Marcar pagado» crea un gasto y «Marcar recibido» crea un ingreso, con fecha de hoy. «Ajustar importe o fecha» permite confirmar la cantidad y fecha reales, por ejemplo si la compra semanal costó menos de lo previsto. Si se indica una fecha futura, el movimiento queda programado y solo afecta al saldo al llegar ese día. El vencimiento conserva la previsión y su histórico muestra el importe/fecha registrados, distinguiendo lo programado de lo recibido/pagado. Repetir la confirmación no duplica el movimiento; eliminarlo vuelve a dejar el vencimiento pendiente.

La previsión muestra ingresos y gastos por separado, sin compensarlos ni alterar el disponible antes de confirmarlos. Incluye los pendientes desde hoy hasta dentro de 60 días y los de fechas pasadas de los últimos 31 días. El Panel Principal conserva una ventana de 30 días con próximos ingresos diferenciados de los pagos. Esta ventana depende de hoy, no del periodo consultado. Cada regla muestra su siguiente vencimiento sin confirmar; los adelantados ya confirmados se omiten. Las reglas pausadas no generan nuevos avisos futuros.

Editar una suscripción actualiza los avisos futuros pendientes; se conserva lo ya pagado y el histórico. Pausarla retira los avisos futuros pendientes. Editar o eliminar directamente un aviso desde el calendario no cambia la suscripción: para cambiar su vencimiento hay que editarla en Finanzas.

Estas reglas se aplican también a ingresos y otros gastos recurrentes: se conserva lo confirmado y el tipo de cada vencimiento. La edición y la pausa comprueban siempre el propietario.

El calendario exclusivo de Finanzas muestra movimientos manuales y recurrentes pendientes, incluso si se desmarca «Mostrar también en la agenda principal». Al confirmar una recurrencia, su previsión se sustituye por el movimiento en la fecha e importe registrados, evitando duplicados. Usa los colores de las categorías financieras y distingue «Registrado», «Programado» y «Pendiente de confirmar». No permite arrastrar fechas ni cantidades accidentalmente; la edición se hace mediante el enlace del detalle. No añade tablas ni una migración nueva.

## Evolución mensual con previsiones

La evolución mensual incluye nóminas, suscripciones y demás recurrentes pendientes, además de los movimientos programados. Las barras apilan el importe registrado (sólido) y el previsto/pendiente (rayado). El detalle de cada mes y «Ver datos mensuales» separan ambos importes y muestran el balance estimado, sin modificar el saldo efectivo, los presupuestos ni el gasto realizado por categoría. Para consultar próximos meses, seleccionar Año o un rango personalizado.

Las previsiones respetan la primera fecha, la frecuencia, el último vencimiento y las pausas. Un pago/cobro confirmado sustituye su previsión por el importe y fecha reales, incluso si pasa a otro mes o queda programado; eliminarlo reabre el vencimiento. Los pendientes históricos conservan su importe guardado. Se calculan también los meses sin vencimientos materializados, sin que el cálculo del gráfico cree pagos ni avisos de agenda. Esta mejora utiliza el esquema existente: no requiere otro script de TiDB; 004–008 están confirmados por el usuario.

## Estados y corrección de confirmaciones

Al crear o editar un movimiento se elige **Pendiente** o **Recibido/Pagado**, según sea ingreso o gasto. Las altas manuales mantienen como valor inicial Recibido/Pagado; se puede seleccionar Pendiente. Las recurrencias empiezan pendientes. El calendario muestra también estos estados.

Para corregir un cobro o pago marcado por error: entrar en **Movimientos**, seleccionar **Recibidos** o **Pagados**, localizarlo con la búsqueda y pulsar **Volver a pendiente**. También existe el botón en **Recurrentes → Vencimientos** para los confirmados. Se conservan el ID, importe, fecha, notas, categoría y vínculo con la recurrencia; se retira del saldo y presupuesto efectivo y vuelve a aparecer en las previsiones. No hay que eliminarlo.

**Marcar recibido/pagado** registra la confirmación con fecha de hoy. Para otro importe o fecha, utilizar Editar o Ajustar importe o fecha. Reconfirmar un recurrente reutiliza su movimiento, sin insertar otro; repetir el botón de confirmación no vuelve a sumar ni restar. Los pendientes vinculados se muestran una vez en calendario, previsión y lista unificada.

SQLite conserva el tratamiento de los movimientos antiguos añadiendo `estado='completed'`; reiniciar no sobrescribe estados pendientes. En TiDB hay que ejecutar [009_estados_movimientos_finanzas_tidb.sql](../sql/009_estados_movimientos_finanzas_tidb.sql), **pendiente**, después de 008 y antes de desplegar. No se ha ejecutado remotamente desde aquí.

## Aislamiento

Finanzas forma parte normal de la aplicación para las cuentas autenticadas, sin variable ni botón de activación. El modo de conexión sigue separado: SQLite local mediante `dev.py` y TiDB en producción con `MYPLANNER_DEV=0`. La fecha financiera utiliza `APP_TIMEZONE=Europe/Madrid` por defecto.

Las tablas se crean automáticamente mediante `sql/dev_finance_schema.sql` en `.dev/myplanner.sqlite`. Ese fichero no es una migración de TiDB y no debe ejecutarse allí. No se han publicado estos cambios en GitHub ni desplegado en Render durante esta tanda.

El usuario confirmó haber aplicado todos los scripts de TiDB 004–008; no se ha verificado remotamente. La ampliación de categorías, presupuestos e inicio corresponde a [007_categorias_presupuestos_finanzas_tidb.sql](../sql/007_categorias_presupuestos_finanzas_tidb.sql), después de 006, incluidas las filas de `sql_pendiente`. Conserva los movimientos e importes. Tener esas tablas en TiDB no publica el código en Render.

Los ingresos/gastos recurrentes corresponden a [008_movimientos_recurrentes_finanzas_tidb.sql](../sql/008_movimientos_recurrentes_finanzas_tidb.sql), después de 007. Añade el tipo a reglas y vencimientos, manteniendo las antiguas como gastos, y la categoría de calendario de ingresos al perfil, incluida la relación de `sql_pendiente`. SQLite se actualiza al arrancar: amplía el CHECK de frecuencias copiando la tabla dentro de un savepoint y conserva IDs, pagos y relaciones; esta reconstrucción no es necesaria ni se debe ejecutar en TiDB.

«Ver como usuario» permite consultar Finanzas, pero mantiene bloqueadas las modificaciones. Todas las acciones comprueban el propietario y exigen CSRF.

No se han conectado bancos, pasarelas ni servicios externos: registrar o marcar un movimiento no mueve dinero. El prototipo no hace cargos reales ni utiliza una API de IA.

El orden de SQL, diagnóstico y despliegue en Render están en [produccion.md](produccion.md). Con los scripts confirmados, queda publicar y desplegar el código. El diagnóstico es de solo lectura y muestra los objetos que faltan.

## Pruebas

### Demo local con contenido

Para `dev@example.com` se han cargado datos ficticios identificados con «Demo ·»: 43 movimientos de seis meses, siete categorías separadas, seis suscripciones con avisos de calendario, cinco presupuestos del mes actual y dos objetivos con 400 € de reservas en total. Hay pagos confirmados, próximos y uno vencido, además de presupuestos normales, cercanos al límite y superados. Conserva el saldo inicial y los ahorros anteriores; los nuevos movimientos y reservas sí modifican los totales mostrados.

El script utiliza exclusivamente `.dev/myplanner.sqlite`, guarda una copia previa y un manifiesto de IDs en `.dev/`, y evita duplicar una demo ya cargada:

```powershell
.\venv\Scripts\python.exe -B scripts/demo_finanzas.py --email dev@example.com

# Retirar los registros de la demo, sin restaurar ni borrar el resto de la base:
.\venv\Scripts\python.exe -B scripts/demo_finanzas.py --email dev@example.com --remove
```

La retirada se verificó sobre una copia temporal conservando los registros anteriores. También se comprobó en navegador el resumen del panel, los gráficos, los movimientos y los estados de presupuesto. Por petición posterior del usuario se ha retirado la demo de `dev@example.com`, incluidos sus avisos de calendario, conservando el saldo inicial y los ahorros anteriores. No requiere migración ni se ha ejecutado nada en TiDB.

### Pruebas de la aplicación

`tests/test_finance_recurring.py` añade once casos de frecuencias, ingresos recibidos, gastos variables, previsión separada, permisos, pausa/edición, inicio a cero, corrección del ahorro y actualización de bases antiguas. La batería completa suma 104 pruebas Python correctas. También se revisaron las ventanas de las acciones en escritorio y móvil; no se dejaron datos ficticios en la cuenta local.

`tests/test_finance_effective_dates.py` añade tres regresiones para movimientos de ayer, hoy y futuro, cambio de fecha efectiva, presupuestos, previsión, ahorro disponible y confirmaciones recurrentes futuras sin duplicados. El total pasa a 107 pruebas Python correctas. Se verificó en la cuenta local que el gasto existente del 23 de diciembre aparece programado sin restarse al saldo actual. Esta corrección no cambia el esquema ni requiere otra migración SQL.

`tests/test_finance_calendar.py` añade siete pruebas de aislamiento del calendario, filtros, confirmaciones sin duplicados, disponibilidad en PROD y fecha de Madrid al cruzar medianoche UTC. `tests/test_production.py` comprueba el pool TiDB con TLS y sin seleccionar SQLite, y el diagnóstico de configuración sin conexión ni contraseñas en pantalla. `tests/test_finance_trend.py` añade seis casos de previsiones mensuales, frecuencias, pausas, historial y confirmación sin duplicados. `tests/test_finance_status.py` añade nueve casos de estados reversibles, presupuesto/saldo, calendario, permisos y migración sin pérdidas. Total actual: 131 pruebas Python correctas. Se revisaron resumen, confirmación y vuelta a pendiente manual/recurrente, filtros, búsqueda y creación con estado; también el diseño a 390 px. Solo se usaron datos temporales en memoria.

`tests/test_finance_periods.py` aporta ocho casos de pestañas y periodos: años bisiestos, límites inclusivos, rangos inválidos, totales por año/trimestre, presupuestos mensuales independientes, aislamiento, vencimientos y conservación del contexto tras guardar. Se verificaron las cinco pestañas en navegador, junto con la vista anual, trimestre, rango personalizado y últimos 90 días; la distribución se revisó también a 390 px de ancho. La demo utilizada en esa revisión se ha retirado posteriormente a petición del usuario.

`tests/test_finance.py` aporta 12 pruebas automáticas sobre importes, movimientos, aislamiento, suscripciones, pagos, ahorro, permisos y bloqueo fuera de dev. `tests/test_finance_insights.py` añade 15 sobre el inicio sin doble contabilización, categorías, presupuestos, gráficos, ventanas de pagos y actualización de bases antiguas. También se ha comprobado en navegador el inicio, creación y edición de categorías conservando el borrador, gasto, aviso de presupuesto, gráfico y filtros; el popup y el gráfico se revisaron en móvil de 390 px. Los ejemplos creados para esa comprobación se han retirado de la base local, dejando el inicio disponible.

`tests/test_dashboard_finance.py` añade cuatro pruebas del resumen del panel: inicio sin datos, importes y ventanas de vencimiento, aislamiento fuera de dev y consulta como otro usuario. Se ha comprobado su distribución en escritorio y a 390 px de ancho. Esta incorporación no requiere nuevas tablas ni otra migración TiDB; 007 continúa pendiente para la ampliación anterior.

Quedan como posibles ampliaciones posteriores las cuentas múltiples, divisas e importación de extractos. El uso inicial acordado es un gestor manual local en euros.
