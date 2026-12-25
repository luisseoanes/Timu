---
version: 1
slug: "frontend-src-features-servicios-serviciospage-tsx"
primary_target: "frontend/src/features/servicios/ServiciosPage.tsx"
related_targets: ["frontend/src/features/servicios/ServicioDetallePage.tsx","frontend/src/features/servicios/FichaServicio.tsx","frontend/src/features/tareas/TareasPage.tsx"]
---

# Panel del equipo · Servicios y tareas (R2-PAN-05)

## Alcance y modo

El listado de servicios, la ficha de un servicio (pensada primero para el celular), el alta de un
servicio, los pendientes, las franjas de agenda y Tareas. Superficie dentro de la línea visual de
Familias (`DESIGN.md`), sin sorteo: la hoja de ruta no lo pide para esta unidad y hereda los
patrones construidos. Modo: Operate. Construcción: en código.

## Público, tarea y restricciones

- Operaciones y administración, en la oficina: ven la agenda del día y los siguientes, a quién se
  atiende y en qué estado está cada servicio, agendan, reprograman, cancelan y gestionan pendientes
  y franjas.
- Médico, con el celular: llega a la ficha desde su parada de Rutas («Registrar la atención») o
  desde Servicios, avanza el servicio y registra los pasos de la atención, y vuelve a su ruta.
- Comercial y operaciones en Tareas: lo que hay por resolver, quién lo tiene y qué vence.
- Restricciones: roles de color del manual, una sola acción verde por vista, controles de 44 px en
  táctil, tablas apilables, WCAG 2.2 AA, Radix para lo interactivo.

## Direction contract

THESIS: Un servicio se lee como una parada de la ruta: a quién se atiende (la mascota y su
familia), cuándo y en qué estado, con la acción que toca arriba y los pasos de la atención como
una lista que se completa. Rechaza la tabla de códigos sin nombres y la ficha de datos sueltos con
las acciones al final y dos verdes a la vez.

OWN-WORLD: El de `DESIGN.md`. Listado con ficha (`.con-ficha`): filas de 12 px de relleno con hilo,
el servicio y su hora tabular, «Mascota · Titular», distintivo de estado por tono e icono. Ficha
blanca en panel de 12 px: título de 24 px, identidad («Mascota (especie) · Titular») en 14 px y
color de texto, no en 13 px suave (el médico la lee de pie, con el celular), acción de estado en verde
lleno (una), el resto suaves, secundarias o planas. Pasos como estaciones: hecho lleno, el que
falta en contorno, el obligatorio pendiente dicho en texto.

STORY: Quien coordina abre Servicios y ve de un vistazo a quién se atiende hoy y qué falta por
autorizar; abre uno y lo reprograma o lo cancela sin perder el listado. El médico abre la ficha
desde su parada, ve qué pasos faltan, los registra uno a uno, termina la atención y vuelve a su
ruta.

FIRST VIEWPORT: 1440×900: pestañas Servicios, Pendientes y Franjas; listado de 420 px con
filtros (estado, ciudad, desde y hasta) y «Agendar servicio»; la ficha abierta a la derecha con el
servicio, la mascota y la familia, la hora, el estado y su acción, y debajo los pasos y los
pendientes. 390×844: la ficha sola, con volver, la acción de estado de 48 px a todo el ancho y
los pasos que faltan inmediatamente debajo.

FORM: listado con ficha heredado de Familias, Rutas y Clínica; seed: none (pinned) — el usuario
eligió «Listado con ficha» («la plantilla de Familias, Rutas y Clínica: el listado a la izquierda
y el servicio abierto a la derecha; en el celular, uno u otro»), el 2026-11-14.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Decisiones tomadas (2026-11-14)

- **Los pasos de un servicio que no es consulta se registran en su ficha**, pensada primero para
  el celular; Rutas sigue llevando ahí con «Registrar la atención». Decidido con el usuario (antes
  se había dejado abierto en el cierre de Rutas). La consulta sigue registrándose al firmar la
  consulta clínica (`R2-PAN-07`).
- **El listado trae a quién se atiende**: `GET /servicios` devuelve el titular y la mascota de
  cada servicio, en lote. Decidido con el usuario.
- **Servicios usa el listado con ficha**, como Familias, Rutas y Clínica. Decidido con el usuario.

- **Atrasados encima de hoy** (decidido con el usuario el 2026-11-14, tras la primera revisión):
  sin filtros, la agenda pinta antes de Hoy lo anterior que sigue abierto (`abiertos=true`).
- **La bandeja de tareas dice a quién afecta** (decidido con el usuario): titular y, si es de un
  servicio, su tipo y su mascota, con enlace a cada uno.
- **Icono propio para En ruta, En atención y la prioridad Alta** (decidido con el usuario): los
  tonos no cambian; se distinguen sin leer la palabra. Afecta a todas las superficies.
- **El barrido responsive no mide 900 px**: añadirlo sumaría a `PENDIENTES` fallos de módulos sin
  rediseñar, y esa lista solo puede encoger. Los 900 px de esta superficie se comprueban en las
  capturas del revisor.

- **Revisión final (2026-11-14)**: `ship` tras dos pasadas de arreglos (Tareas a 900, atrasados,
  pestañas con la ficha abierta, a quién afecta cada tarea, la ficha traída a la vista, iconos de
  estado, la identidad a 14 px con su motivo; después, «Operaciones» partido a 390, el recuento con
  los atrasados y el separador de la fecha vencida).

## Decisiones tomadas (2026-12-15, unidad 8b: la solicitud)

Decididas con el usuario, con todo lo recomendado (problema de diseño 14, 6.5-03).

- **La solicitud se registra en «Agendar servicio»**, con el segmentado «Con fecha» / «Sin fecha
  todavía». Sin fecha se ocultan el día, la franja y la autorización, aparece «¿Por dónde lo
  pidió?», la mascota es obligatoria y el botón dice «Registrar solicitud». Si el plan no lo cubre,
  el aviso rojo ofrece «Registrarla como solicitud» (secundario, apilado bajo el texto), y en «Sin
  fecha todavía» el mismo aviso pasa a alerta, porque ya no es un error.
- **Las solicitudes van en un grupo «Solicitudes sin fecha · N» arriba de la agenda**, con el patrón
  de «Atrasados», y cada fila dice «Pedida el {fecha}» en lugar de la hora.
- **La ficha de una solicitud** dice «Pedida {canal} el {fecha}» y, si no estaba cubierta, el aviso
  de alerta con los motivos. Acciones: «Programar» (verde, con el `SelectorFranja` compartido con
  agendar, que también programa lo autorizado), «Rechazar» y «Cancelar solicitud» (rojo plano).
  Cuando la ficha es estrecha (a 900 px), las acciones toman la composición del celular.
- **No se muestra quién registró la solicitud** (queda en la base).
- **«Solicitado» sigue siendo la etiqueta**, con icono propio (`entrante`) y el tono informativo.
  «Pendiente» choca con la pestaña «Pendientes» y se resuelve en la unidad 9.
- **Cancelar no promete un aviso a la familia**, que nada manda (problema 16).
- **Revisión final (2026-12-15)**: `ship` tras dos pasadas de arreglos (el aviso en alerta cuando
  ya se puede registrar, la medida del aviso de motivos, el foco al pasar a «Sin fecha todavía», las
  acciones de la ficha a 900 px, los botones apagados sin motivo, la fecha de la solicitud en su
  línea a 390 px, el icono de «Solicitado» y los motivos anunciados como obligatorios). Queda como
  recomendación una pista visible del mínimo de 3 caracteres del motivo, que decide el usuario.

## Decisiones tomadas (2026-12-15, unidad 8b-2, los motivos)

Decididas con el usuario, con todo lo recomendado.

- **Los cinco motivos de la ficha son un mismo `CampoMotivo`** (cancelar, reprogramar, rechazar la
  solicitud, el no del profesional y el de la familia), con la pista «Al menos 3 caracteres.» bajo
  el campo, enlazada con `aria-describedby`, y el botón apagado hasta cumplirla, nunca el globo del
  navegador. Que nadie lo vuelva a partir en cinco variantes.
- **La fecha de Reprogramar lleva su pista**, «Con el día y la hora.» (Chrome no da el valor hasta
  tener los dos), y el botón se apaga también sin ella.
- **Cada modal se vacía al guardar**, no solo al cerrarlo con la X o Escape.
- **Revisión final (2026-12-15)**, `ship` tras una pasada de arreglos (el vaciado al guardar y la
  pista de la fecha).
- **El aviso al cancelar** (problema 16). Si aplica y puede salir, la descripción es «El cupo se
  libera.» y la casilla «Avisar a la familia por WhatsApp» sale marcada, con «Se le envía el aviso de
  la cita cancelada, sin el motivo.» (desmarcada, «No se le avisa. Avísale tú si hace falta.»). Si
  aplica y hoy no puede, sale apagada, con la etiqueta también apagada y su porqué en la ayuda. Si no
  aplica (una solicitud o una atención empezada), no hay casilla y queda el texto de antes. Mientras
  pregunta a la API, la descripción no promete nada y «Confirmar cancelación» espera.
- **Revisión final del aviso (2026-12-15)**, `ship` tras una pasada (la etiqueta de la casilla
  apagada, que se leía activa). Queda como observación el foco inicial en la X del modal, que ya estaba antes.

## Decisiones tomadas (2026-12-19, unidad 9b, la confirmación)

Decididas con el usuario, con todo lo recomendado (problema de diseño 2, 6.5-13 y 6.10-05).

- **«La cita con la familia» va bajo «Autorizaciones», con sus mismas filas.** «Confirmación» dice «Sin
  confirmar» con «Registrar» (suave), o «Confirmó el {fecha}, {medio}» en verde. «Indicaciones» dice el
  texto que lee la familia, o «Ninguna», con «Cambiar» o «Escribir» (plano). Una remisión a una aliada
  no lleva el bloque, y lo cerrado solo lo enseña.
- **Registrar pide por dónde respondió**, como la autorización de la familia, y dice que con otra fecha
  hay que confirmarla otra vez.
- **Las indicaciones no son las observaciones.** Las observaciones llevan ahora su nombre en la ficha,
  porque quedan justo debajo, y «Agendar servicio» tiene un campo para cada una.

## Decisiones tomadas (2026-12-19, unidad 9d, las palabras del documento)

- **Los estados se dicen con las palabras del documento de requerimientos** (6.10), Pendiente, Programado,
  Confirmado y Realizado, en lugar de Solicitado, Agendado y Completado. El grupo de arriba sigue
  llamándose «Solicitudes sin fecha», que es lo que son. «Pendiente» convive con la pestaña
  «Pendientes», que son los de una atención (aceptado por el usuario).
- **«Confirmado» lleva el visto**, para distinguirlo de «Programado» sin leer.
- **El filtro de estado tiene también Autorizado, Confirmado y No autorizado.**
- **Cancelar dice si una regla le escribe a la familia** (IP-32), por su nombre, también con la casilla
  desmarcada y en una solicitud. Si la pregunta falla, no afirma nada.

## Decisiones tomadas (2026-12-21, unidad 72b parte 4a: la solicitud de una clínica aliada)

Aprobadas por el usuario (seed: none, pinned): «"Emitir remisión" en la ficha abre la ventana de hoy, con
familia, peludo y tipo ya puestos y lo que escribió la familia como motivo», y «un campo opcional de
indicaciones al emitir, que la familia lee en su cita».

- **En la ficha de la solicitud, «Emitir remisión» ocupa el lugar verde de «Programar»**. Quien no emite
  (Administración) lee «La remisión la emite Atención al Afiliado.».
- **Ya remitida, la ficha no ofrece acciones de estado**. Dice «Remitida el 21 dic» en vez de una hora
  falsa (también en su fila), y que la anula Atención al Afiliado, con el enlace a quien puede. Quien trabaja las
  remisiones lee además a qué clínica va, con qué código y hasta cuándo (4b). No lleva «Autorizaciones», porque emitirla es la
  autorización y la da Atención, y de «La cita con la familia» solo las indicaciones.
- **La ventana sobre una solicitud** cambia los tres selectores por lo que se remite, y la familia va en la
  descripción. Es la misma de Aliadas (`EmitirRemision`).
- **En «Agendar servicio»**, un tipo de clínica aliada no pregunta si tiene fecha ni dice su duración. Donde
  la consulta en la clínica es en una aliada, el aviso trae «Pasar a Consulta en clínica aliada» en lugar de
  «Registrarla como solicitud», que dejaba una que nadie podía programar.

## Pendiente

- Lo que quedó, en las notas de cierre del rediseño (`docs/rediseno/notas-de-cierre.md`, «Lo que quedó de Servicios y Tareas tras cerrar `R2-PAN-05`»).

## Decisiones tomadas (2026-12-25, unidad 13 parte 2: el cupo, el día de la cita)

Aprobadas por el usuario (seed: none, pinned): «Panel, al agendar y al reprogramar: A», «El aviso va bajo el día y
cambia con él», con los textos de su tabla («Veo bien todos los textos, solo cuidado con las tildes y los
textos»). Los textos los escribe la API (`aviso`).

- **El aviso del plan va entre el día y las franjas** (`AvisoDelPlan`, en `SelectorFranja`), porque responde a ese
  día. En verde, «El plan de Rocky lo cubre. Le queda 1 de 1 en enero.». En alerta si otro día sí, con «Ir al
  1 de enero» y «Registrarla como solicitud». En rojo solo si ninguna fecha lo arregla.
- **Un día que el plan no cubre no enseña franjas**, y el verde del pie se apaga. Ya no se descubre al guardar.
- **Registrada como solicitud desde ese día**, lo lleva y el aviso sigue siendo el de ese día.
- **«Toda la familia» desaparece.** Con un peludo sale elegido, y con varios dice «Elige la mascota».
- **Programar una solicitud** lleva el mismo aviso.
- **Reprogramar elige una franja**, como agendar, en vez de un campo libre de fecha y hora (deja de valer la
  pista «Con el día y la hora.» de la 8b-2). Se abre en el día de la cita.
- **A otro mes con cupo**, aviso informativo (`aviso-info`), «Gasta un cupo de enero y libera uno de
  diciembre.». **A uno gastado**, en alerta, «… Si la mueves aquí, tendrá 2 ese mes.», y el verde dice
  «Reprogramar sin cupo». Sin cobertura no se mueve, y lleva al día en que vuelve.
- **El foco va al día** cuando desaparece el botón que lo cambió.
- **Primera revisión (2026-12-25)**, `fix`. Reprogramar se monta al abrirse, así que reabre en el día nuevo. Sin la
  respuesta del plan el botón no se enciende, y en el sitio del aviso va «No fue posible consultar el plan.» con
  «Reintentar» (texto aprobado por el usuario ese día). Un envío rechazado vuelve a preguntar. «Ir al» no sale si es
  el día puesto. En rojo también en Reprogramar si ninguna fecha lo arregla. De un día vacío o pasado no se
  pregunta nada.
- **Revisión final (2026-12-25)**, `ship` tras esa pasada. Al reintentar, el foco va al día.

## Decisiones tomadas (2026-12-25, unidad 13 parte 3: la carencia)

Solo cambian los textos del aviso del plan, aprobados por el usuario (seed: none, pinned). En alerta, «Lola está en
carencia. Su plan cubre Consulta médica desde el 24 de enero, 30 días después de afiliarse (25 de diciembre).», con
«Ir al 24 de enero» y «Registrarla como solicitud». En Reprogramar no hay «Reprogramar sin cupo», porque en carencia
no la mueve nadie. En Aliadas, al emitir, es el error de la API.
