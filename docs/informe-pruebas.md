# Informe de pruebas de MyPlanner

Fecha de revisión: 17 de diciembre de 2026. Código revisado: rama `dev`, sobre el commit `c260c89`, incluyendo la evolución mensual, los estados financieros reversibles y la vista ordenada de Finanzas.

## Resultado de la revisión

Se han vuelto a ejecutar las pruebas para preparar este informe.

| Archivo | Pruebas Python | Resultado |
| --- | ---: | --- |
| [test_auth.py](../tests/test_auth.py) | 20 | Todas correctas |
| [test_features.py](../tests/test_features.py) | 14 | Todas correctas |
| [test_view_as.py](../tests/test_view_as.py) | 6 | Todas correctas |
| [test_recurrence.py](../tests/test_recurrence.py) | 14 | Todas correctas |
| [test_finance.py](../tests/test_finance.py) | 12 | Todas correctas |
| [test_finance_insights.py](../tests/test_finance_insights.py) | 15 | Todas correctas |
| [test_dashboard_finance.py](../tests/test_dashboard_finance.py) | 4 | Todas correctas |
| [test_finance_periods.py](../tests/test_finance_periods.py) | 8 | Todas correctas |
| [test_finance_recurring.py](../tests/test_finance_recurring.py) | 11 | Todas correctas |
| [test_finance_effective_dates.py](../tests/test_finance_effective_dates.py) | 3 | Todas correctas |
| [test_finance_calendar.py](../tests/test_finance_calendar.py) | 7 | Todas correctas |
| [test_production.py](../tests/test_production.py) | 2 | Todas correctas |
| [test_finance_trend.py](../tests/test_finance_trend.py) | 6 | Todas correctas |
| [test_finance_status.py](../tests/test_finance_status.py) | 9 | Todas correctas |
| **Total** | **131** | **0 fallos y 0 errores** |

La ejecución completa de Python ha durado **27,006 segundos** en este equipo, incluyendo la evolución mensual y los estados financieros reversibles. La duración puede variar entre ejecuciones. Entorno usado: Python 3.13.17 y Node.js 24.17.0, en Windows.

También han pasado los dos scripts de comprobación de JavaScript:

- [planner-ui.test.js](../tests/planner-ui.test.js): preferencias del calendario, escala, fechas, navegación y «Todo el día».
- [categories.test.js](../tests/categories.test.js): peticiones del popup de categorías y manejo de errores.

Se ha comprobado además la sintaxis de `scripts.js`, `categories.js`, `planner-ui.js`, `recurrence.js`, `finance.js` y `finance-calendar.js`. Los dos scripts JavaScript contienen varias comprobaciones cada uno; no se suman como si fueran dos casos equivalentes a los 131 de Python.

Registro completo de esta ejecución: `.dev/all-new-features-tests.log`. Es un archivo local ignorado por Git.

## Qué es una prueba automática

Es código que prepara una situación, ejecuta una parte de MyPlanner y comprueba que el resultado coincide con lo esperado. Puede repetir esa comprobación después de cada cambio.

Por ejemplo, para el error de las fechas que comentaste:

1. Se prepara un evento que empieza el día 01 a las 20:00 y termina el día 04 a las 08:00.
2. Se intenta crearlo y editarlo mediante la aplicación.
3. Se comprueba que se acepta, porque el final ocurre después del inicio.
4. Se prueba también un final el mismo día a las 08:00 y se comprueba que se rechaza.

Una comprobación concreta se llama *aserción*: por ejemplo, «el resultado debe ser válido» o «la respuesta debe tener código 403, acceso prohibido». Si el resultado cambia inesperadamente, la prueba falla y muestra dónde ha ocurrido.

Las pruebas que tenemos combinan:

- **Pruebas de una función:** comprueban directamente una regla, como comparar fechas o validar una imagen.
- **Pruebas de integración:** recorren varias partes juntas, como una petición a Flask, la sesión, los permisos, las consultas SQL y la respuesta. Gran parte de nuestras pruebas Python son de este tipo.
- **Pruebas de regresión:** reproducen un fallo que ya encontramos para detectar si vuelve a aparecer. «Regresión» describe su finalidad; puede ser una prueba de función o de integración.

## Dónde están y dónde se ejecutan

El código de las pruebas está en la carpeta `tests/` y se guarda en GitHub junto al resto del proyecto. Las ejecutamos desde la terminal, en la carpeta raíz de MyPlanner, utilizando el Python del entorno `venv`.

La herramienta que organiza las de Python es `unittest`, incluida con Python. Busca los archivos `test_*.py`, encuentra los métodos cuyo nombre empieza por `test_` y los ejecuta.

Para probar las rutas, Flask ofrece un cliente de pruebas que hace peticiones dentro del proceso Python. Por eso **no hace falta arrancar `dev.py` ni abrir el puerto 5100** para ejecutar la batería automática.

Cada prueba de cuentas, funcionalidades o consulta de usuarios prepara una base SQLite en memoria con datos ficticios. Al terminar se cierra esa base; la siguiente prueba empieza con sus propios datos. Hay también una prueba de aislamiento que crea un archivo SQLite en un directorio temporal para comprobar la persistencia y el arranque repetido.

Estas pruebas **no utilizan `.dev/myplanner.sqlite`, no cambian las cuentas locales que usas para entrar y no ejecutan sus consultas contra TiDB**. Las cuentas `dev@example.com` y `admin.dev@example.com` son independientes de las cuentas temporales de las pruebas.

El acceso a Google se simula: las peticiones HTTP de ese flujo reciben respuestas preparadas por el test. Se generan tokens firmados con una clave de pruebas y se utiliza la validación del código de autenticación. Así podemos comprobar firmas incorrectas, caducidad y otros errores sin iniciar sesión en una cuenta real de Google.

Los scripts JavaScript se ejecutan con Node.js y simulan las partes del navegador que necesitan. Las comprobaciones visuales, como abrir el popup en una pantalla estrecha, se hacen además en el navegador.

## Por qué las hacemos y por qué aumenta el número

Sirven para detectar errores antes de subir o desplegar cambios, repetir comprobaciones anteriores sin hacerlas todas a mano y dejar escritas reglas de funcionamiento del producto.

Cuando añadimos una regla importante, un permiso o corregimos un fallo que puede repetirse, conviene añadir un caso que lo compruebe. Después se conserva y se vuelve a ejecutar con los siguientes cambios. Por eso el conjunto suele crecer.

En esta última tanda, Python pasó de **34 a 40** al añadir las **6 pruebas de «Ver como usuario»**. Cubren la separación entre administrador y usuario, las acciones bloqueadas y la vuelta a la cuenta original.

Después se han añadido **14 de recurrencias y 12 de Finanzas**, pasando de **40 a 66**. Comprueban reglas nuevas y casos como la generación sin duplicados, que una sesión borrada no reaparezca y que confirmar un pago dos veces no duplique el gasto.

La ampliación de Finanzas añade **15 casos**, pasando de **66 a 81**. Se comprueba especialmente que el saldo inicial no se duplique al añadir ahorros, que un presupuesto avise en los límites correctos y que la actualización conserve las etiquetas y cantidades de bases antiguas.

El resumen de Finanzas del Panel Principal añade **4 casos**, de **81 a 85**: cifras, periodos de vencimiento, aislamiento entre cuentas y disponibilidad en producción. La prueba que originalmente exigía exclusividad de dev se ha adaptado al alcance final solicitado.

La navegación por pestañas y los periodos financieros añaden **8 casos**, de **85 a 93**. Se comprueba que un rango incluya ambos extremos, que los gráficos no cuenten movimientos ajenos al periodo y que los límites mensuales de presupuesto no se mezclen con una consulta anual.

Ingresos/gastos recurrentes y corrección de ahorros añaden **11 casos**, de **93 a 104**. Cubren la confirmación sin duplicados, importes reales variables, previsiones separadas del saldo, nuevas frecuencias, permisos, conservación de datos antiguos y ajustes de ahorro sin crear ingresos ni gastos.

La corrección del gasto manual futuro añade **3 casos**, de **104 a 107**. Las pruebas anteriores no detectaban que un movimiento manual futuro cambiara el saldo inmediatamente. Los escenarios históricos de importes ahora utilizan fechas pasadas; las simulaciones de periodos futuros indican explícitamente su fecha de corte. La web utiliza siempre el día actual para el saldo efectivo.

El calendario financiero y la preparación de PROD añaden **9 casos**, de **107 a 116**: contenido separado de la agenda, aislamiento, filtros, confirmaciones, disponibilidad en producción y configuración de TiDB/TLS. Se prueba también la fecha de Madrid cuando el servidor UTC aún está en el día anterior y el diagnóstico de configuración sin abrir conexiones ni mostrar contraseñas. El alcance final elimina la activación opcional: se adaptan cuatro pruebas existentes a la disponibilidad normal de Finanzas, conservando login, CSRF, permisos e aislamiento; no aumenta el total por retirar este bloqueo.

La evolución mensual con recurrentes añade **6 casos**, de **116 a 122**: previsiones sin escrituras, confirmación sin duplicados, fechas/importes reales, pausas, frecuencias y rangos, conservación del histórico y un gráfico visible aunque todavía no haya registros. Los saldos efectivos y presupuestos conservan su cálculo anterior.

Los estados reversibles añaden **9 casos**, de **122 a 131**. Cubren la corrección de un cobro/pago sin borrar datos, su efecto en saldo y presupuesto, la reconfirmación sin duplicados, permisos, fechas y la migración SQLite de registros existentes. Se adapta la comprobación anterior del calendario para mostrar «Recibido» en lugar del estado genérico «Registrado».

No añadimos necesariamente una prueba por cada implementación. Los cambios de estilo, un label o un ajuste de espaciado suelen comprobarse visualmente. Por ejemplo, el buscador de usuarios y la eliminación del recuadro se verificaron en el navegador; el total de Python siguió siendo 40.

El número cuenta métodos de prueba, no usuarios, páginas ni líneas revisadas. Un método puede tener varias aserciones o repetir el mismo escenario con diferentes entradas, mediante subcasos. La utilidad depende de los comportamientos que cubre; no se ha medido un porcentaje de cobertura del código.

## Inventario de las pruebas Python

### Cuentas, acceso y SQL: 20

Archivo: [tests/test_auth.py](../tests/test_auth.py). Contiene 19 pruebas de cuentas y una del script de eliminación de la cuenta antigua.

| Nº | Comportamiento comprobado |
| ---: | --- |
| 1 | Registro e inicio de sesión por email; contraseña guardada como hash; cambiar el nombre conserva la identidad y la relación con sus tareas. |
| 2 | Un email ya registrado no puede duplicarse cambiando sus mayúsculas. |
| 3 | Registro rechaza email, nombre, contraseña o confirmación inválidos. |
| 4 | Dos cuentas pueden compartir nombre visible; el HTML introducido en un nombre se muestra escapado. |
| 5 | Formularios de cuentas exigen el token CSRF que protege frente a envíos no autorizados desde otra página. |
| 6 | Un intento con contraseña incorrecta no invalida una sesión legítima existente. |
| 7 | Se rechazan emails desconocidos y el acceso por contraseña a cuentas que solo tienen Google. |
| 8 | Una sesión inactiva o una cuenta eliminada deja de acceder a páginas privadas. |
| 9 | Cambiar una contraseña existente exige la contraseña actual correcta. |
| 10 | El flujo Google simulado crea una cuenta y reutiliza su identidad en accesos posteriores. |
| 11 | Google rechaza una solicitud con estado incorrecto, caducado o reutilizado. |
| 12 | Google rechaza datos inválidos en el token, como email no verificado, destinatario incorrecto o token caducado. |
| 13 | Google rechaza un token firmado con una clave incorrecta. |
| 14 | Una cuenta local con el mismo email requiere vinculación explícita para usar Google. |
| 15 | Vincular Google con un email diferente al de la cuenta se rechaza. |
| 16 | Una cuenta Google solo puede añadir contraseña después de un acceso reciente. |
| 17 | Desactivar la configuración de Google mantiene disponible el acceso por email. |
| 18 | La sesión caduca al superar su duración máxima de 24 horas. |
| 19 | Cerrar sesión revoca el acceso privado de esa sesión. |
| 20 | El bloque de borrado de `sql/002_eliminar_cuenta_antigua_tidb.sql`, adaptado a SQLite de pruebas, elimina solo la cuenta antigua indicada y sus datos; conserva otras cuentas y puede repetirse. |

### Calendario, categorías, avatar y entorno: 14

Archivo: [tests/test_features.py](../tests/test_features.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 21 | Crear y editar eventos de varios días compara fechas y horas completas; se consulta también su solapamiento con el rango visible. |
| 22 | Se pueden crear, editar y eliminar eventos pasados por la API, con y sin «Todo el día». |
| 23 | El formulario acepta eventos pasados y sigue rechazando un final anterior al inicio. |
| 24 | «Todo el día» incluye ambas fechas, guarda 00:00–23:59 y mantiene el evento editable. |
| 25 | Crear «Todo el día» desde el formulario vuelve al calendario. |
| 26 | Crear y eliminar tareas/eventos desde formularios vuelve al calendario independientemente de la entrada de origen comprobada. |
| 27 | Las categorías conservan color y propietario; se rechazan categorías ajenas y los eventos vuelven al color predeterminado al eliminar la categoría. |
| 28 | Subir avatar conserva la preferencia personalizada frente a Google; se convierte a WebP de 256×256 y se puede restaurar. |
| 29 | El avatar rechaza archivos inválidos o demasiado grandes; se rechaza una URL de foto Google de dominio ajeno. |
| 30 | `/eventos` redirige al calendario y el menú no presenta las antiguas entradas de Eventos/Categorías. |
| 31 | La gestión de categorías devuelve fragmentos y respuestas JSON para crear, editar y eliminar, incluyendo errores por nombre duplicado. |
| 32 | Las páginas y el fragmento del evento comprobados responden correctamente; sus scripts JavaScript en línea tienen sintaxis válida. |
| 33 | La función que compara rangos acepta y rechaza correctamente diferentes combinaciones de fechas y horas. |
| 34 | El entorno dev usa SQLite persistente en un directorio temporal, admite reinicios y no intenta crear conexiones MySQL. |

La prueba 32 comprueba que los scripts se pueden analizar; no ejecuta todas las interacciones de esas páginas. La prueba 31 comprueba las respuestas del servidor; conservar visualmente los campos del formulario se revisa también en el navegador.

### Ver como usuario: 6

Archivo: [tests/test_view_as.py](../tests/test_view_as.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 35 | La vista muestra los eventos, categorías y permisos del usuario elegido; conserva ambas sesiones y permite volver al administrador. |
| 36 | Iniciar la vista exige administrador, petición POST, token CSRF y una cuenta existente. |
| 37 | En modo consulta se bloquean las peticiones de escritura comprobadas y el flujo Google; salir exige CSRF. |
| 38 | Si se elimina la cuenta consultada, se vuelve a la cuenta administradora. |
| 39 | Quitar el rol de administrador o revocar su sesión invalida la vista. |
| 40 | Cerrar sesión mientras se consulta otra cuenta cierra la del administrador y conserva la del usuario consultado. |

### Repeticiones semanales: 14

Archivo: [tests/test_recurrence.py](../tests/test_recurrence.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 41 | Entreno de martes, jueves y viernes de 20:00 a 21:30, con fecha final inclusiva. |
| 42 | Serie sin final: genera un rango lejano sin crear infinitos registros ni duplicar al recargar. |
| 43 | La fecha inicial actúa como límite; no añade una sesión en un día no seleccionado. |
| 44 | Editar solo una sesión conserva las demás y no restaura la fecha original. |
| 45 | Editar esta y las siguientes conserva el historial y modifica también futuras sesiones aún no generadas. |
| 46 | Cambiar la fecha para esta y las siguientes desplaza los días de semana y el final. |
| 47 | Una sesión eliminada individualmente permanece omitida al volver a consultar. |
| 48 | Eliminar esta y las siguientes corta la regla y conserva las anteriores. |
| 49 | Las sesiones omitidas siguen omitidas tras editar el futuro de una serie. |
| 50 | Repetición de varios días de «Todo el día», incluido el último día en consultas solapadas. |
| 51 | Reglas incompletas, días inválidos o final incorrecto se rechazan sin series parciales. |
| 52 | Un fallo al generar sesiones revierte la creación de la serie. |
| 53 | Propiedad de la serie y color predeterminado para sesiones futuras al eliminar una categoría. |
| 54 | Creación desde formulario y rechazo de consultas de calendario malformadas o demasiado amplias. |

### Finanzas: 12

Archivo: [tests/test_finance.py](../tests/test_finance.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 55 | Finanzas está disponible en producción: admite movimientos y aparece en el menú, manteniendo el inicio de sesión obligatorio para leer y escribir. |
| 56 | Conversión exacta a céntimos, formato en euros y rechazo de importes inválidos. |
| 57 | Crear, editar y eliminar movimientos y calcular el saldo y resumen mensual. |
| 58 | Los movimientos de otro usuario no se muestran ni pueden eliminarse. |
| 59 | Avisos mensuales del día 31, ajuste en meses cortos, color elegido, sin duplicados y sin registrar gastos automáticamente. |
| 60 | Vencimiento anual del 29 de febrero conserva su referencia al volver a un año bisiesto. |
| 61 | Confirmar un pago dos veces genera un único gasto; eliminarlo reabre el vencimiento. |
| 62 | Pausar suscripción retira solo avisos futuros pendientes y conserva pagos. |
| 63 | Editar la suscripción conserva el importe histórico ya pagado. |
| 64 | Ahorro reserva saldo sin generar gastos y respeta límites de aportación, retirada y archivo. |
| 65 | CSRF y «Ver como usuario» protegen los cambios financieros. |
| 66 | Suscripción sin aviso y con fecha de fin genera únicamente los vencimientos previstos. |

Las pruebas nuevas continúan usando SQLite temporal. No contienen transacciones bancarias ni conexiones a un proveedor de IA.

### Inicio y análisis de Finanzas: 15

Archivo: [tests/test_finance_insights.py](../tests/test_finance_insights.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 67 | Empezar con disponible y ahorros separa correctamente el saldo, no genera ingresos/gastos y rechaza repetir la configuración. |
| 68 | Ahorros negativos o una meta menor que la reserva se rechazan sin cambios parciales; se puede empezar a cero. |
| 69 | Crear, editar, archivar y restaurar categorías; rechazar nombres duplicados y cambios de tipo. |
| 70 | Las etiquetas antiguas migran una sola vez; renombrar no resucita la categoría original. |
| 71 | Una suscripción marcada expresamente sin categoría permanece sin clasificar. |
| 72 | No se pueden usar categorías de otra cuenta ni del tipo de movimiento incorrecto. |
| 73 | Presupuestos distinguen 79,99 %, 80 %, 100 % y exceso de un céntimo; el aviso aparece en la página. |
| 74 | Los presupuestos se guardan por mes, admiten categorías archivadas en su histórico y se borran sin eliminar gastos. |
| 75 | Ingresos, reservas y pagos pendientes no consumen presupuesto; un pago confirmado sí. |
| 76 | Evolución de seis meses conserva los meses a cero, cruza el año y separa los datos de las cuentas. |
| 77 | Próximos pagos respeta los límites de 31 días vencidos y 60 futuros y omite los ya pagados. |
| 78 | El siguiente vencimiento omite pagos adelantados; una suscripción pausada no presenta un próximo pago activo. |
| 79 | Categorías financieras disponibles en producción; se mantienen CSRF y modo de solo consulta. |
| 80 | La página financiera con datos se renderiza; su JSON y scripts en línea se pueden analizar. |
| 81 | Actualizar dos veces una base SQLite antigua conserva saldo y movimientos, migra etiquetas y reconoce una cuenta ya configurada. |

Además se revisó en navegador el inicio con 1.200 € disponibles y 500 € ahorrados, el popup conservando el borrador, creación y edición de categoría, un gasto de 90 € frente a un presupuesto de 100 €, selección del gráfico y filtros de vencimientos. Popup y gráfico se comprobaron a 390 px de ancho. Los ejemplos se retiraron de SQLite al terminar, dejando el inicio sin configurar para la cuenta dev.

### Resumen financiero del Panel Principal: 4

Archivo: [tests/test_dashboard_finance.py](../tests/test_dashboard_finance.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 82 | Una cuenta sin configurar muestra el enlace al inicio, conserva el resumen semanal y coloca Finanzas antes del calendario; una cuenta configurada a cero muestra el estado vacío correcto. |
| 83 | Saldo, ahorros, pagos confirmados y pendientes se separan; la ventana incluye hoy y el día 30, muestra tres próximos pagos y cuenta vencidos recientes sin duplicar registros. |
| 84 | En producción, el Panel Principal muestra el resumen financiero real de la cuenta, con disponible y ahorro separados. |
| 85 | «Ver como usuario» muestra dinero y pagos de la cuenta consultada y mantiene bloqueadas las escrituras. |

La distribución se revisó también en navegador, en escritorio y con ancho de 390 px, usando los datos locales existentes sin modificarlos. Este cambio de resumen no requiere otra migración SQL.

### Pestañas y periodos financieros: 8

Archivo: [tests/test_finance_periods.py](../tests/test_finance_periods.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 86 | Mes bisiesto, año natural, trimestre que termina al cambiar de año y ventana de últimos 90 días. |
| 87 | Rango personalizado inclusivo, incluso de un solo día; rechazo de fechas inválidas, rangos invertidos, demasiado amplios y periodos desconocidos. |
| 88 | Cada pestaña renderiza únicamente su contenido y sus enlaces conservan el periodo elegido. |
| 89 | Totales y gráfico de año/trimestre corresponden al periodo, mientras el presupuesto conserva su cálculo mensual; el saldo actual no cambia al filtrar. |
| 90 | El rango recorta los meses parciales del gráfico y los movimientos; conserva la separación entre cuentas. |
| 91 | Vencimientos de suscripción incluyen el último día del rango sin registrar gastos automáticamente. |
| 92 | Guardar o rechazar un movimiento conserva pestaña, rango y mes independiente del presupuesto. |
| 93 | Una consulta inválida muestra un aviso y vuelve al resumen del mes actual sin generar un rango desmesurado. |

En navegador se revisaron las cinco pestañas, año, trimestre, rango personalizado y últimos 90 días, el retorno tras guardar un movimiento demo sin modificar sus valores y los enlaces antiguos a secciones. A 390 px se comprobó la distribución de pestañas y controles, sin desbordamiento de la página. La demo se retiró posteriormente a petición del usuario, conservando el saldo inicial y los ahorros anteriores. Este cambio no modifica el esquema y no requiere otra migración TiDB.

### Recurrentes de Finanzas y corrección del ahorro: 11

Archivo: [tests/test_finance_recurring.py](../tests/test_finance_recurring.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 94 | Semanas, periodos de 14 días y trimestres conservan el ancla, ajustan meses cortos e incluyen el último día permitido. |
| 95 | Una nómina prevista no aumenta el saldo; confirmarla suma un ingreso, repetir no duplica y eliminar el movimiento reabre el vencimiento. |
| 96 | Un gasto semanal admite cantidad/fecha reales; el presupuesto cuenta el gasto en su mes real y el histórico distingue previsto y registrado. |
| 97 | Previsión de ingresos/gastos separada, colores propios en el calendario y saldo sin cambios hasta confirmar. |
| 98 | Las categorías y vencimientos de ingresos respetan el propietario y el tipo. |
| 99 | Editar y pausar ingresos conserva importes y tipos ya confirmados y modifica solo pendientes futuros. |
| 100 | Importe o fecha inválidos al confirmar no dejan movimientos parciales. |
| 101 | Inicio a cero sin objetivos ficticios; formularios de ingreso/gasto recurrente fijan el tipo y ofrecen las frecuencias y acciones de confirmación. |
| 102 | Corregir ahorro escribe la diferencia, admite cero y no altera el saldo total ni genera ingresos/gastos; repetir no duplica ajustes. |
| 103 | Corregir ahorro respeta límites, propietario y modo de solo consulta; este también bloquea crear ingresos recurrentes. |
| 104 | Actualizar dos veces una base SQLite antigua conserva IDs de reglas, vencimientos y pagos, incorpora los tipos y permite nuevas frecuencias sin romper relaciones. |

Se revisaron en navegador los botones y ventanas de ingreso, gasto, recurrentes, presupuesto y objetivo; el cambio de categorías por tipo y los borradores independientes. Las ventanas se comprobaron también a 390 px, con cierre y desplazamiento, y sin errores de consola. La revisión no añadió movimientos ni recurrencias ficticios a la cuenta local. El usuario confirmó después haber aplicado las migraciones 004–008 en TiDB; las pruebas no las han ejecutado allí.

### Fecha efectiva de los movimientos: 3

Archivo: [tests/test_finance_effective_dates.py](../tests/test_finance_effective_dates.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 105 | Ayer y hoy afectan al saldo, gasto realizado, gráfico y presupuesto; mañana permanece programado. Al simular la fecha siguiente se incorpora una única vez, respetando cambios de mes. |
| 106 | Los movimientos manuales futuros aparecen en la previsión y siguen editables, pero no permiten reservar un ingreso que todavía no está disponible. Se respeta el propietario. |
| 107 | Confirmar una recurrencia con fecha futura la programa sin afectar al saldo ni duplicar la previsión; al llegar su fecha se hace efectiva una sola vez. Su histórico distingue «Programado». |

En navegador se comprobó el gasto existente del 23 de diciembre: el panel mantiene el saldo actual, muestra ese gasto como pendiente sin descontar, y Movimientos lo identifica como programado con gasto efectivo cero hasta hoy. No se modificó ni se eliminó el movimiento del usuario. La aplicación trabaja con fechas, sin hora: el corte es diario. No hay migración SQL adicional para esta corrección.

### Calendario financiero y preparación de producción: 9

Archivos: [tests/test_finance_calendar.py](../tests/test_finance_calendar.py) y [tests/test_production.py](../tests/test_production.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 108 | El calendario solo devuelve movimientos propios; no incluye eventos de agenda ni datos financieros ajenos, y distingue registrado/programado. |
| 109 | Una recurrencia sin aviso en la agenda sigue en el calendario financiero; confirmarla sustituye la previsión por el importe real sin duplicarla. |
| 110 | Filtros de ingresos/gastos, fechas ISO con zona, límites de rango, validación y autenticación. |
| 111 | El calendario financiero está disponible en producción sin configuración de activación y devuelve los movimientos de la cuenta, sin etiquetas de prototipo. |
| 112 | Ver como usuario consulta el calendario de la cuenta seleccionada y bloquea escrituras. |
| 113 | La página monta un calendario independiente y carga su script, sin reutilizar el de agenda. |
| 114 | La fecha de Madrid es correcta al cruzar medianoche desde UTC, tanto en verano como en invierno. |
| 115 | Producción selecciona el pool MySQL/TiDB, no SQLite, conserva transacciones y activa TLS con validación de certificado/host y CA Linux por defecto. |
| 116 | El diagnóstico valida configuración sin conectar ni imprimir contraseñas y rechaza SQLite de dev o una zona horaria inválida. |

Se comprobó en navegador el movimiento existente del día 23, sus filtros, detalle, enlace a edición, vista semanal y distribución a 390 px sin desbordamiento de la página. No se modificaron ni generaron movimientos de usuario. TiDB sigue pendiente de comprobación real: el test del pool es simulado; el SQL de diagnóstico y scripts 005/007/008 no se han ejecutado remotamente desde aquí.

### Evolución mensual con recurrentes: 6

Archivo: [tests/test_finance_trend.py](../tests/test_finance_trend.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 117 | Nómina y suscripción aparecen en los seis meses según su inicio, sin datos de otras cuentas ni creación de vencimientos, eventos o movimientos. |
| 118 | Confirmar con otro importe o fecha sustituye la previsión sin duplicarla; un registro futuro sigue programado, se hace efectivo a su fecha y eliminarlo reabre el vencimiento. |
| 119 | Pausar conserva pendientes pasados materializados y deja de proyectar meses futuros. |
| 120 | Un rango parcial respeta sus extremos, frecuencias semanal/quincenal/mensual/trimestral/anual, final de regla y 29 de febrero. |
| 121 | Editar una regla conserva el importe histórico pendiente y proyecta el nuevo importe en los meses siguientes, sin escrituras del cálculo. |
| 122 | El Resumen muestra barras y detalle con solo recurrentes, sin alterar disponible, ingresos/gastos efectivos ni gasto por categoría. |

Se comprobó además en navegador una vista temporal con base en memoria: cinco meses registrados y siete previstos, rayado, cambio del detalle al seleccionar mes y tabla mensual. A 390 px, gráfico y tabla tienen desplazamiento horizontal propio y la página no se desborda (375 px de contenido para 390 px de viewport). Sin errores JavaScript. No se modificó `.dev/myplanner.sqlite` ni TiDB. No se necesita una migración nueva; el usuario confirmó los scripts 004–008.

### Estados financieros reversibles: 9

Archivo: [tests/test_finance_status.py](../tests/test_finance_status.py).

| Nº | Comportamiento comprobado |
| ---: | --- |
| 123 | Ingresos/gastos pendientes no afectan al saldo ni al gasto realizado; confirmar y volver a pendiente conserva IDs, fecha e importe y recalcula las cifras. |
| 124 | Deshacer un pago recurrente conserva vínculo y valores reales; reconfirmarlo y repetir la confirmación no crea duplicados. |
| 125 | Un pendiente no se hace efectivo al llegar su fecha; un confirmado futuro conserva el corte por fecha efectiva. |
| 126 | El pendiente vinculado aparece una vez en calendario, previsión y lista unificada, con su importe real. |
| 127 | El presupuesto solo consume gastos pagados; editar sin enviar estado conserva el pendiente y deshacer devuelve el consumo a cero. |
| 128 | Rechazo de estado inválido, ausencia de CSRF, movimientos de otro usuario y peticiones sin sesión. |
| 129 | «Ver como usuario» mantiene bloqueados los cambios de estado. |
| 130 | Movimientos incluye recurrentes pendientes y los controles de búsqueda, estado y corrección de confirmaciones. |
| 131 | Migrar una base SQLite antigua conserva los registros como confirmados; reiniciar conserva los estados pendientes elegidos después. |

Verificación en navegador con datos temporales en memoria: pago manual y recurrente → pendiente → confirmado, saldo/importe efectivo actualizado, mismo número de movimientos, filtros y búsqueda funcionales, estado en nuevo ingreso y editor. Se comprobó el resumen y el editor a 390 px, sin desbordamiento ni errores JavaScript. No se modificaron los datos del usuario. La migración TiDB 009 está preparada y pendiente de aplicación después de 008.

## Qué comprueba JavaScript

| Archivo | Comprobaciones principales |
| --- | --- |
| `tests/planner-ui.test.js` | Guardar vista y fecha del calendario por usuario; conservar escala al cambiar de vista; validar porcentajes y cálculo de altura; manejar datos almacenados inválidos; comparar rangos; volver al calendario; activar/desactivar «Todo el día» y recuperar horas anteriores. |
| `tests/categories.test.js` | Guardar en la URL correcta aunque haya un botón llamado `action`; distinguir guardar de eliminar; enviar la acción correspondiente; restaurar los botones; mostrar mensajes comprensibles ante HTML inesperado o sesión caducada. |

El segundo script protege específicamente frente al fallo que vimos de «Unexpected token … is not valid JSON» al editar una categoría.

## Cómo ejecutarlas

Desde la carpeta del proyecto, en PowerShell, con las dependencias de `requirements.txt` instaladas en `venv` y Node.js disponible:

```powershell
# Todas las pruebas Python
.\venv\Scripts\python.exe -B -W ignore::DeprecationWarning -m unittest discover -s tests -v

# Solo las pruebas de Ver como usuario
.\venv\Scripts\python.exe -B -m unittest discover -s tests -p test_view_as.py -v

# Pruebas JavaScript
node tests/planner-ui.test.js
node tests/categories.test.js

# Comprobación de sintaxis de los scripts principales
node --check static/js/scripts.js
node --check static/js/categories.js
node --check static/js/planner-ui.js
node --check static/js/recurrence.js
node --check static/js/finance.js
```

La opción `-v` muestra cada prueba por su nombre. `OK` significa que todas las ejecutadas han pasado. `FAIL` indica que un resultado no coincide con lo esperado; `ERROR` indica una excepción que impidió completar una prueba. En ambos casos hay que leer el detalle y resolver la causa antes de dar el cambio por verificado.

Actualmente las lanzamos desde la terminal durante el trabajo y antes de subir cambios relevantes. **No hay un workflow de GitHub Actions versionado en este repositorio que las ejecute en cada push.** Guardar los tests en GitHub no hace que se ejecuten automáticamente.

## Qué queda fuera y cómo completar la revisión

- **Aspecto real del navegador:** posición del popup, capas, tamaños, contraste, scroll y respuesta a distintas resoluciones requieren comprobación visual. Las pruebas Python no dibujan la página.
- **Integración real con Google:** la configuración OAuth, las credenciales de despliegue y las redirecciones deben probarse en el entorno correspondiente; aquí Google está simulado.
- **Esquema y comportamiento de TiDB:** la batería usa SQLite. No comprueba que las migraciones estén aplicadas en producción ni todas las diferencias entre ambos motores. El error que vimos de `avatar_google_url` ausente en TiDB es un ejemplo: una batería correcta con el esquema de pruebas completo puede coexistir con una migración pendiente en Render/TiDB.
- **Carga y concurrencia:** no hay una batería de rendimiento con muchos usuarios simultáneos ni medición sistemática de tiempos de respuesta.
- **Cobertura completa del producto:** no se ha medido qué porcentaje del código está cubierto, y los casos escritos no recorren todas las combinaciones posibles. La recuperación de contraseña por correo sigue fuera del alcance acordado y no está implementada.

Para cada cambio se seleccionan comprobaciones según lo que afecte: reglas y permisos con pruebas automáticas, interfaz con revisión en navegador e integración externa en su entorno. Si aparece un fallo repetible importante, se añade una prueba de regresión cuando permite detectarlo de forma útil.

## Cómo se explicarán las pruebas en los siguientes cambios

Al ejecutar pruebas se indicará qué comportamiento se está comprobando y por qué. Al terminar se resumirán el resultado y los límites relevantes. Si aumenta el número, se explicará qué casos nuevos se han añadido, evitando confundir cantidad de pruebas con porcentaje de cobertura.

Este informe es una fotografía del estado indicado al principio. Debe actualizarse cuando cambien los casos o se incorpore ejecución automática en GitHub.
