# Asistente de IA para MyPlanner: propuesta y pasos

Revisado el 16 de diciembre de 2026. Esta guía describe la integración propuesta; todavía no añade un chat ni realiza llamadas de pago.

## Qué construir

La primera versión puede usar un modelo externo mediante API y las funciones de MyPlanner. No hace falta entrenar un modelo desde cero para interpretar peticiones de calendario.

Propuesta: un botón «Asistente» que abra un panel de conversación. El usuario escribe, por ejemplo:

> Añade entreno los martes, jueves y viernes de 20:00 a 21:30, desde la próxima semana y sin fecha de fin.

El asistente interpreta la petición y presenta una propuesta: nombre, primera fecha, días, horario, categoría y repetición. MyPlanner aplica los cambios después de que el usuario revise esa propuesta. Si faltan datos o hay varios eventos posibles, el asistente pregunta antes de actuar.

Para empezar, propongo **OpenAI mediante Responses API y function calling**. Function calling permite que el modelo solicite funciones concretas de la aplicación con argumentos estructurados; el servidor decide cómo ejecutarlas. [Guía oficial de function calling](https://developers.openai.com/api/docs/guides/function-calling).

## Cómo encaja con este proyecto

```mermaid
flowchart LR
    U[Usuario de MyPlanner] --> C[Panel del asistente]
    C --> F[Servidor Flask con sesión]
    F --> M[Modelo por API]
    M --> P[Propuesta de acción]
    P --> V[Validación y revisión del usuario]
    V --> E[Funciones de eventos y series]
    E --> D[(SQLite en dev / TiDB en producción)]
    E --> R[Calendario actualizado]
```

El navegador enviaría mensajes al servidor Flask. Flask enviaría al proveedor el mensaje y el contexto de agenda necesario. Las funciones de creación, edición y eliminación se ejecutarían dentro de MyPlanner, utilizando los datos del usuario autenticado.

La IA no recibirá credenciales de TiDB ni ejecutará SQL. La identidad y el rol se obtienen de la sesión validada; un `usuario_id` escrito por el modelo nunca concede permisos. En la vista «Ver como usuario» se mantendrá el bloqueo de cambios.

## Herramientas que ofrecer al modelo

| Función propuesta | Qué haría MyPlanner |
| --- | --- |
| `buscar_eventos` | Buscar por nombre y rango entre los eventos del usuario actual; devolver IDs y detalles mínimos. |
| `proponer_creacion` | Preparar un evento único o una serie semanal, sin guardarlo todavía. |
| `proponer_edicion` | Preparar cambios sobre un ID previamente localizado, con alcance `one` o `future` para series. |
| `proponer_eliminacion` | Enumerar lo que se eliminaría, con el mismo alcance de series. |

Estas herramientas utilizarían esquemas de argumentos definidos, validación en Python y una lista cerrada de acciones. La confirmación ejecutaría una propuesta ya guardada en el servidor; el texto «sí» por sí solo no sería una instrucción libre para ejecutar cualquier acción nueva.

Conviene extraer un servicio común de eventos para la interfaz y el asistente, aprovechando las validaciones de `db.py`, los permisos de las rutas y la lógica de `recurrence.py`. Así ambos caminos comparten las reglas de fechas, categorías, propiedad y series.

Ejemplo de propuesta interna para el entreno:

```json
{
  "accion": "crear",
  "nombre": "Entreno",
  "fecha_evento": "<primera fecha acordada con el usuario>",
  "hora_evento": "20:00",
  "hora_fin": "21:30",
  "todo_el_dia": false,
  "repeticion": {
    "frecuencia": "semanal",
    "dias": [1, 3, 4],
    "hasta": null
  }
}
```

Los días usan la convención del servidor: lunes `0`, martes `1`, hasta domingo `6`. La fecha del ejemplo es un marcador explicativo, no un valor que deba enviarse a la API de eventos.

## Preparación de tu cuenta de API

1. Acceder a la plataforma del proveedor, crear un proyecto para MyPlanner y configurar su facturación.
2. Crear una clave de API para el servidor. Guardarla en `.env.dev` para pruebas y en las variables de entorno de Render para producción.
3. Elegir un modelo disponible en esa cuenta que admita las herramientas necesarias. Mantener el nombre del modelo configurable para poder comparar calidad, rapidez y coste con los casos de MyPlanner.
4. Probar primero en SQLite local con cuentas de desarrollo y datos ficticios.

La guía oficial muestra cómo crear la clave, instalar el SDK de Python y hacer una primera petición. El uso de la API se factura por separado de ChatGPT. [Inicio rápido de OpenAI](https://developers.openai.com/api/docs/quickstart).

Variables propuestas, todavía sin consumo en el código actual:

```dotenv
OPENAI_API_KEY=<clave privada del proyecto>
OPENAI_MODEL=<modelo elegido tras las pruebas>
AI_ENABLED=false
```

La clave debe permanecer en el servidor y no aparecer en JavaScript, GitHub ni en las respuestas del chat. No es necesario pegarla en esta conversación.

## Qué implementar, en orden

### 1. Interpretar y presentar propuestas

Crear un endpoint de conversación autenticado y protegido por CSRF. Enviar el mensaje a la API y convertir su respuesta en una propuesta validada. Mostrar qué cambiará antes de guardar nada. Cuando falte la fecha, la categoría o el evento objetivo, preguntar.

### 2. Crear eventos

Añadir una acción de confirmación que use el servicio de eventos existente, incluida la repetición semanal. Asociar la propuesta a la sesión y al usuario, ponerle caducidad y marcarla como consumida al aplicarla para evitar duplicados por reintentos o doble clic.

### 3. Editar y eliminar

Añadir búsqueda de eventos y selección inequívoca. «Borra el entreno» puede significar una sesión, varias coincidencias o una serie: mostrar las coincidencias y preguntar el alcance. Para una serie ofrecer «Solo esta sesión» y «Esta y las siguientes»; las eliminaciones deben mostrar el alcance antes de confirmarse.

### 4. Control de consumo y registro

Aplicar un límite de peticiones por usuario, un tamaño máximo de conversación, límite de salida y tiempo de espera. Registrar IDs de propuestas, acción, propietario y resultado, evitando guardar credenciales o conversaciones completas innecesarias. Configurar avisos de gasto en el proveedor y, si se necesita un tope operativo, controlarlo también en MyPlanner.

La facturación depende del modelo y de los tokens de entrada/salida; la cantidad de eventos modificados por sí sola no determina el precio. Comprobar las tarifas vigentes antes de elegir modelo y presupuesto. [Precios oficiales de la API](https://developers.openai.com/api/docs/pricing).

### 5. Comprobar con peticiones reales

Preparar ejemplos como «mañana», «el próximo martes», «cada martes y jueves», «muévelo media hora», «cancela solo el viernes» y «cambia las siguientes sesiones». La interpretación de esas expresiones debe usar fecha actual y zona horaria explícitas; inicialmente podemos trabajar con `Europe/Madrid`, dejando previsto que cada usuario elija su zona.

## Reglas de funcionamiento a probar

- El usuario solo consulta y modifica sus eventos, aunque el mensaje incluya IDs de otra cuenta.
- Las fechas y las horas vuelven a validarse en el servidor, igual que en los formularios.
- Una descripción de evento se trata como contenido, aunque incluya frases que parezcan instrucciones para el asistente.
- Ante varias coincidencias o datos incompletos, se pregunta antes de ejecutar.
- Cancelar una propuesta deja la agenda intacta; confirmarla dos veces no duplica cambios.
- Editar o eliminar una serie respeta el alcance elegido y conserva las sesiones anteriores.
- Si falla la API, la aplicación explica el fallo y no afirma que un evento se haya guardado sin comprobar el resultado.
- «Ver como usuario» sigue siendo de consulta.
- Los tests de integración simulan la API para no consumir dinero; se reserva una tanda pequeña de comprobaciones con el proveedor real para evaluar interpretación y coste.

## Alternativa con un modelo alojado por nosotros

También puede usarse un modelo con pesos disponibles y un servidor de inferencia propio. El contrato de herramientas y las validaciones anteriores seguirían siendo necesarios. Cambiaría la llamada al proveedor, además de tener que administrar el alojamiento y evaluar sus recursos, rendimiento y mantenimiento.

Para la primera versión de MyPlanner, propongo empezar por una API externa y medir los resultados con ejemplos reales antes de asumir esa infraestructura. El adaptador del proveedor puede quedar separado del servicio de eventos para facilitar un cambio posterior.

## Próximo paso

Configurar un proyecto de API y decidir el presupuesto de prueba. Después se puede implementar el panel de conversación en `dev`, empezando por propuestas de creación y confirmación. Esta guía no ha creado claves, contratado servicios ni activado consumo.
