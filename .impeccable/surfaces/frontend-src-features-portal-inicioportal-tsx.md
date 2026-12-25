---
version: 1
slug: "frontend-src-features-portal-inicioportal-tsx"
primary_target: "frontend/src/features/portal/InicioPortal.tsx"
related_targets: ["frontend/src/features/portal/PortalLayout.tsx","frontend/src/features/portal/PeludosPortal.tsx","frontend/src/features/portal/LineaPortal.tsx","frontend/src/features/portal/CitasPortal.tsx","frontend/src/features/portal/PagosPortal.tsx","frontend/src/features/portal/DatosPortal.tsx"]
---

# Portal de familias · Inicio, cada peludo y navegación (R3-POR-01)

## Alcance y modo

Estructura del portal (`PortalLayout`), el inicio (`InicioPortal`) y la ficha de cada peludo
(`PeludosPortal`). Mascotas, citas, pagos, datos y «Agregar un peludo» heredan estos patrones
(R3-POR-02 incluido, en `CitasPortal`, `PagosPortal` y `DatosPortal`), sin sorteo propio.
`PortalPages.tsx`, el fichero original de la superficie, se repartió por pantalla en R3-POR-02. Modo: Operate. Construcción en código: el boceto elegido es
`docs/rediseno/boceto-portal-hoy-estas-aqui.html` (copia versionada del de la página de
decisión).

## Público, tarea y restricciones

- Familias afiliadas, desde el celular y a menudo desde un enlace de WhatsApp; en escritorio,
  lo mismo en más ancho.
- Tarea: saber en qué está su plan y sus peludos y hacer lo que toca (pagar, agendar, ver el
  carnet) sin llamar.
- Restricciones: el sistema de `DESIGN.md` (la línea de metro) sin cambios; voz cercana y
  tuteo, condiciones de frente, nada de «ilimitado»; con el plan congelado o en mora no se
  agenda (la elegibilidad del backend), así que la interfaz lo dice antes de ofrecerlo.

## Direction contract

THESIS: El inicio es la línea de la familia abierta en «Hoy», como el «usted está aquí» de un
plano de metro: encima lo vencido, debajo lo que viene. Rechaza el tablero de accesos en
mosaico y tarjetas sueltas, donde el estado del plan es una pastilla sin explicar.

OWN-WORLD: El de `DESIGN.md`: barra marina, lienzo y superficies blancas planas, línea de 8 px
del color del plan, estaciones de 24 px (hecha llena, vencida roja con icono, próxima con
halo, futura en contorno), marca de «Hoy» marina, etiquetas de 12 px en mayúsculas, Inter y
GeosansLight en el saludo.

STORY: La familia lee en una frase por qué su plan está como está y qué hacer; ve lo vencido
agrupado (las cuotas en una estación, los preventivos en otra, con cuántos por peludo) y lo
próximo, y actúa desde la estación. Cada peludo abre su propia línea con su carnet y su
historia.

FIRST VIEWPORT: 390×844. Barra marina con el logo y la cuenta. «Hola, Ana» a 34 px; el plan
(cuadrado del color y nombre) con su estado y la frase que lo explica; los peludos como
accesos con lo que tienen vencido. Debajo, la línea vertical en un panel blanco: estaciones
vencidas con su acción (pagar lo pendiente, la única verde), la marca «Hoy · jue 12 nov» y la
próxima. Barra inferior de cinco destinos. En escritorio, la línea en una columna de lectura y
el plan y los peludos al lado. Interacción propia: la línea abre en «Hoy» y lo vencido se
agrupa, así que «Hoy» siempre está en la primera pantalla.

FORM: «Hoy, estás aquí»; candidato 3 de 7 de la lista ordenada (repartido por la tirada; la
principal era el 7, «La conversación»); seed: 333dd5f645937a6a.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Decisiones tomadas (2026-11-12)

- **Sorteo de superficie en modo Operate**, con alcance inicio, ficha del peludo y navegación;
  el resto del portal hereda. Decidido con el usuario.
- **La línea llega al portal por un endpoint propio** (`GET /portal/linea`), con la misma forma
  que la del panel y el alcance de la familia. Decidido con el usuario.

## Decisiones tomadas (2026-12-15, unidad 8c, pedir que TIMU lo revise)

Decididas con el usuario, con todo lo recomendado (problema de diseño 14, 6.5-03).

- **Al elegir peludo y «Qué necesitas»**, «Agendar una cita» pregunta a la API si puede. Si no, en el
  sitio de las franjas sale el porqué con las palabras de la familia, en un aviso de alerta que se
  anuncia (`role="status"`), un párrafo si es un motivo y una lista si son varios, con «escríbenos
  por WhatsApp» como enlace. El verde del pie pasa a «Pedir que TIMU lo revise», con las
  observaciones, y no hay botón si no se puede pedir (plan en pausa o vencido) o si ya se pidió («Ya
  le pediste a TIMU que revise esta cita. Verás la respuesta en «Tus citas».»).
- **La confirmación** es «Listo. Le pedimos a TIMU que revise tu solicitud. Verás la respuesta en «Tus
  citas».», sin prometer que le escribirán.
- **En «Tus citas»**, la solicitud sale en Próximas con «Por confirmar», «Recibida» y «TIMU la está
  revisando.». Una cita cerrada sin fecha dice «Sin fecha», y «No autorizada» lleva «No se autorizó.
  Si tienes dudas, escríbenos por WhatsApp.», sin decir quién.
- **Revisión final (2026-12-15)**, `ship` tras tres pasadas (el «Por confirmar» de lo cerrado, los
  enlaces de WhatsApp, el anuncio del aviso, la sangría de la lista y la separación dentro del aviso).
  El aviso `sin_cambios` de cada cita («Faltan menos de 4 horas…») quedó sin enlace hasta la 72b (2026-12-21).

## Decisiones tomadas (2026-12-19, unidad 9b, confirmar la cita)

Decididas con el usuario, con todo lo recomendado (problema de diseño 2, 6.5-13 y 6.10-05).

- **«Confirmar cita» es la primera acción de la cita**, en suave, porque el verde de la vista sigue
  siendo «Agendar una cita». La API dice en cuáles sale, en la clínica desde que se programa y en casa
  cuando la visita ya tiene ruta. Confirma sin ventana intermedia. En el celular ocupa su línea, y
  «Cambiar la fecha» y «Cancelar» van debajo.
- **La respuesta sale en la misma cita**, «Listo. Tu cita quedó confirmada.», y recibe el foco porque el
  botón desaparece. Si TIMU movió la cita mientras la miraba, no confirma la otra fecha, lo dice en rojo
  y la lista se vuelve a pedir.
- **El estado es «Confirmada»**, con el tono y el visto de «Programada».
- **Las indicaciones** salen bajo el estado, con su nombre, mientras la cita no esté cerrada.

## Decisiones tomadas (2026-12-19, unidad 9c, la franja de la visita)

- **La cita en casa con ruta dice «Llegamos entre 8:30 a. m. y 9:30 a. m., con {quién va}.»**, bajo el
  estado y antes de las indicaciones, según la ruta de ahora. Sin ruta no sale. Si cambia la hora se le
  avisa por WhatsApp. Si solo cambia quien va, no, y el mensaje puede decir otro nombre.

## Decisiones tomadas (2026-12-21, unidad 72b parte 4b: la consulta en una clínica aliada)

Aprobadas por el usuario (seed: none, pinned): «Dentro de "Agendar una cita", como una opción más. Al
elegirla sale tu texto aprobado en lugar del calendario, con el botón "Pedir la consulta"» y, emitida,
«"Aprobada", con "Hasta el 14 ene" en el lugar de la fecha y "Tu consulta es en {clínica}, {dirección}.
Muestra el código {código}"».

- **En «Agendar una cita»**, donde la consulta en clínica es en una aliada (lo dice la API,
  `consulta_en_aliada`), la opción va con su nombre, sin «en casa» ni «en la clínica». Si no le queda cupo,
  el porqué ocupa el sitio del texto y el verde pasa a «Pedir que TIMU lo revise», como en la 8c.
- **En «Tus citas»**, la remitida no lleva hora, porque la que guarda es la de emitirla. Añade el teléfono de
  la clínica, que se marca. Las indicaciones siguen con su nombre y, como el
  código, solo mientras sirve.
- **El código solo sale mientras la clínica lo recibe.** Sin cobertura la cita dice «En pausa» y por qué, y
  vencida pasa a Pasadas como «Vencida». Atendida dice el día en que la atendieron y dónde.
- **No se cancela sola**, con «Para cancelarla, escríbenos por WhatsApp.». Ese aviso (`sin_cambios`) lleva ahora
  su enlace en todas las citas, que era lo que quedaba anotado de la 8c.
- **En la línea del inicio** va en su último día, «Último día de la consulta en clínica aliada», con «Aprobada».

## Decisiones tomadas (2026-12-25, unidad 13 parte 2: el mes gastado)

Aprobadas por el usuario (seed: none, pinned): «Portal con el mes gastado: A», «El calendario se abre donde hay
cupo», con los textos de su tabla («Veo bien todos los textos, solo cuidado con las tildes y los textos»).

- **En «Agendar una cita»**, si hoy el plan no lo cubre y otro mes o año sí, el calendario se abre en el
  primer día con cupo. Encima del día, un aviso informativo dice el porqué y «Estos horarios son desde el 1 de
  enero.», con «La necesito antes», que lleva el día a hoy.
- **En un día sin cupo**, el porqué ocupa el sitio de los horarios, en alerta, con «Ver horarios desde el 1 de
  enero», y el verde del pie pasa a «Pedir que TIMU lo revise». La solicitud lleva ese día. No es la salida
  principal, porque el equipo tampoco puede programarla en un mes gastado.
- **Las dos acciones del aviso son secundarias, bajo su texto**, y al desaparecer dejan el foco en el día.
- **Un preventivo sigue el mismo camino**, sin «La necesito antes» ni «Pedir que TIMU lo revise».
- **En «Cambiar la fecha»**, a un mes gastado dice por qué al elegir el día, con «Elige otra fecha o, si tiene
  que ser esta, escríbenos por WhatsApp.», porque ese cambio lo hace el equipo.
- **Primera revisión (2026-12-25)**, `fix`. «Cambiar la fecha» se abre en el día de la cita y no en hoy, que podía
  ser de un mes gastado. El día que se propone tiene horarios de verdad (el 1 de enero puede estar bloqueado).
  Y al buscarlo no cuenta la propia cita, que dentro de su mes se mueve siempre.
- **En la consulta en una aliada** no hay fecha que elegir. Con el cupo gastado, el porqué y «Pedir que TIMU lo
  revise», como se decidió en la 72b.
- **Revisión final (2026-12-25)**, `ship` tras una pasada de arreglos. Queda anotado que un preventivo con el mes
  gastado y sin horarios en 31 días solo enseña el porqué, sin salida.

## Decisiones tomadas (2026-12-25, unidad 13 parte 3: la carencia)

Aprobadas por el usuario (seed: none, pinned): «apruebo la composición A», entre dos bocetos dibujados sobre la
pantalla real. En la A cada beneficio conserva su sitio. En la B iban en grupos por fecha.

- **En «Su plan» de cada peludo**, un beneficio en carencia dice lo que da y desde qué día, «Consulta médica: 1 al
  mes desde el 9 de enero», con el icono del calendario en texto suave en vez del visto verde. Encima de la lista,
  «Rocky entró al plan el 11 de octubre. Lo que lleva fecha empieza ese día.», solo si hay alguno. Los que ya
  cubren no cambian.
- **Al agendar**, la misma caja y el mismo calendario que con el mes gastado. Se abre en el día en que acaba la
  carencia, «El plan de Rocky cubre Consulta médica desde el 9 de enero, 90 días después de afiliarse. Estos
  horarios son desde ese día.». Si ese día no hay horarios, dice desde cuál.
- **Si elige un día anterior**, el porqué va en alerta con «Si la necesita antes, puedes pedirla por WhatsApp como
  servicio particular, con su costo.» y «pedirla por WhatsApp» como enlace (decidido con el usuario ese día, sobre
  la respuesta 48). A ese aviso lleva «La necesito antes», como con el mes gastado.
- **No se ofrece «Pedir que TIMU lo revise»**, porque el equipo tampoco puede adelantarla.
- **La consulta en una aliada** no tiene fecha que elegir. Dice el porqué y «Podrás pedirla desde ese día.», sin
  botón en el pie.
- **Revisión final (2026-12-25)**, `ship` tras una pasada de arreglos. «Rocky entró al plan el…» no sale si el
  contrato aún no ha empezado. Quedan anotados, de antes, el visto verde de un cupo gastado («le quedan 0 de 2») y la
  orientación virtual, que se ofrece sin mirar su beneficio (unidad 14).
