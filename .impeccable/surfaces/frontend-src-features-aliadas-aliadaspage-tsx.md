---
version: 1
slug: "frontend-src-features-aliadas-aliadaspage-tsx"
primary_target: "frontend/src/features/aliadas/AliadasPage.tsx"
related_targets: ["frontend/src/features/aliadas/Remisiones.tsx","frontend/src/features/aliadas/Clinicas.tsx","frontend/src/features/aliadas/Liquidacion.tsx","frontend/src/features/aliadas/EditorAliado.tsx","frontend/src/features/aliadas/HorarioAliado.tsx","frontend/src/features/aliadas/EliminarAliado.tsx","frontend/src/features/aliadas/EmitirRemision.tsx","frontend/src/features/aliadas/Convenios.tsx"]
---

# Panel del equipo · Aliadas (R2-PAN-10, primera parte)

## Alcance y modo

Aliadas: las remisiones a clínicas aliadas, las clínicas con sus convenios y la liquidación del
período. Superficie dentro de la línea visual de Familias (`DESIGN.md`), sin sorteo: hereda los
patrones construidos (bandeja de Cartera, listado con ficha de Comercial). Modo: Operate.
Construcción: en código. Administración, la segunda parte de R2-PAN-10, tiene su propio contrato.

## Público, tarea y restricciones

- Operaciones, comercial, médicos y administración, en la oficina: emitir una remisión para una
  mascota, ver qué remisiones están por usar (y cuáles vencieron sin usarse) y anular la que no se
  usará.
- Administración: registrar clínicas y sus convenios, desactivar una clínica y liquidar lo que TIMU
  le debe a cada aliada en el período.
- Restricciones: roles de color del manual, una sola acción verde por vista, controles de 44 px en
  táctil, tablas apilables, WCAG 2.2 AA, Radix para lo interactivo. El panel no copia reglas del
  backend: la API dice de quién es cada remisión y si está vencida.

## Direction contract

THESIS: Las remisiones se trabajan como una bandeja: lo que está por usar arriba, la que vence
antes primero, cada fila dice de quién es (titular y mascota), adónde va y qué cubre, y la única
acción de la fila es anularla. Las clínicas se abren como un registro: sus datos, sus convenios y
lo que tiene pendiente. Rechaza la tabla con códigos sin nombre, el filtro de estado en una lista y
la anulación confirmada en verde.

OWN-WORLD: El de `DESIGN.md`. Bandeja: selector segmentado de vistas con recuento, tabla apilable a
todo el ancho de un panel blanco, lo vencido con icono, fecha y la palabra. Listado con ficha
(`.con-ficha`): filas con hilo, ficha blanca con el nombre a 34 px, datos en pares etiqueta/valor,
bloques con su h3 y una sola acción verde.

STORY: Operaciones abre Aliadas y ve en «Por usar» la remisión de Jorge Ramirez para Rocky a la
Clínica Veterinaria del Norte, con su cobertura y cuándo vence. Administración abre la clínica, ve
su convenio de radiografía y la remisión pendiente, y registra un convenio nuevo. A fin de mes
liquida el período y descarga el CSV.

FIRST VIEWPORT: 1440×900: pestañas Remisiones, Clínicas y convenios, Liquidación; en Remisiones, el
título con «Emitir remisión» en verde, las vistas Por usar, Utilizadas, Anuladas y Todas con su
recuento y la tabla. 390×844: las vistas en dos filas de dos y las filas apiladas.

FORM: bandeja heredada de Tareas, Cartera y Preventivos; listado con ficha heredado de Familias,
Comercial y Campañas; seed: none (pinned) — el usuario eligió «Bandeja y ficha» para Aliadas
(«Remisiones como bandeja: vistas Por usar, Utilizadas, Anuladas y Todas con recuento, tabla
apilable y Emitir remisión como verde. Clínicas en listado con ficha: la clínica abierta con sus
datos, sus convenios y sus remisiones. Liquidación sigue en su pestaña, con el período arriba y la
tabla apilable»), el 2026-11-14.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Decisiones tomadas (2026-11-14)

- **Aliadas en bandeja y ficha** (decidido con el usuario).
- **La API dice de quién es cada remisión** (titular, mascota y clínica en el listado), si está
  vencida (`vencida`: emitida y pasada su fecha) y cuántas hay en cada estado
  (`/aliadas/remisiones/recuentos`). «Por usar» ordena por la que vence antes.
- **Anular confirma en rojo** con «Mantenerla»; antes confirmaba en verde.
- **Activar o desactivar una clínica va en el menú**: es reversible y no compite con «Nuevo
  convenio».

## Pendiente

- Lo que quede, en las notas de cierre del rediseño (`docs/rediseno/notas-de-cierre.md`, «Lo que quedó de Aliadas y administración»).

## Decisiones tomadas (2026-12-20, unidad 72b parte 3: qué se remite)

Elegida por el usuario entre opciones (seed: none, pinned): «Un campo obligatorio "Qué se remite", sin
nada marcado, con "Consulta en clínica aliada" y "Atención en clínica aliada". Debajo, una ayuda que
cambia con lo elegido. Con la consulta dice "Gasta la consulta médica del plan y se cubre como dice el
plan. Con especialista no es esta, elige atención en clínica aliada". Con la atención dice que se cubre
según el convenio, como hoy.»

- **En «Emitir remisión»**, el selector va tras la mascota, a lo ancho, con los tipos activos de
  modalidad aliada, y su ayuda debajo (`campo-ayuda`, enlazada al campo). Nombra el beneficio que gasta
  el tipo, leído del catálogo, porque el Administrador de la plataforma lo puede cambiar.
- **Tras el revisor, decidido con el usuario ese día**: la ayuda de la consulta dice «se cubre con el
  porcentaje y el tope del plan», que es lo que hace (el copago es de la unidad 15); y el campo
  «Convenio» se oculta en una consulta, porque ya no decide la cobertura.
- La descripción de la ventana ya no dice «el beneficio se aplica según el convenio».

## Decisiones tomadas (2026-12-21, unidad 72b parte 4a: emitir sobre una solicitud)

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

## Decisiones tomadas (2026-12-24, el editor de aliados, parte 3)

Aprobadas por el usuario el 2026-12-21 y el 2026-12-23 (seed: none, pinned): «Una sola ventana "Editar
aliado" con apartados, que sustituye a "Editar cómo sale en la portada"», «Una sola, que se recorre hacia
abajo, y la misma para crear. Con pestañas se esconden los errores. Apartados: Qué es, Dónde atiende,
Contacto, Horario, En la portada», «Preguntar antes de perderlos», «Una fila por día y otra de festivos, con
"Copiar a otros días"» y «"Aliados" en el menú, la pestaña y los botones, porque hay peluquerías y
farmacias. A la familia se le sigue diciendo "clínica aliada"».

- **Hereda** la ventana de «Datos de TIMU» (apartados en un solo recorrido, con su título) y, para leer lo
  que se escribe, la caja en palabras del editor de reglas. El texto del horario lo arma la API.
- **«Editar» es secundario** junto al verde de «Nuevo convenio», y la ficha dice arriba qué es y en qué ciudad.
  El bloque «En la portada» ya solo se lee.
- **El horario** lleva por fila el día, cómo abre (Sin decir, Abierto, 24 horas, Cerrado), sus horas y sus tres
  puntos, con «Agregar otro horario ese día» y «Copiar a otros días». «Sin decir» no es «Cerrado». Por
  debajo de 900 px las horas bajan a su línea.
- **El error al guardar va en el pie**, que siempre se ve, porque el formulario mide varias pantallas.
- **Una ventana sobre otra** (salir sin guardar) oscurece también la de debajo.
- **El logo** se sube y se quita al guardar, no al pulsar. Si mide menos de 400 px avisa y deja guardarlo.
- **Tras el revisor (2026-12-24)**: un hilo entre los apartados, la descripción dice qué es obligatorio y ningún
  campo lleva «(opcional)», el error dice qué campo es y lo lleva allí, cada hora se lee entera, y si los datos
  se guardan pero el logo no, la ventana lo dice y no asusta al salir.

## Decisiones tomadas (2026-12-24, el editor de aliados, parte 4)

Aprobadas por el usuario ese día (seed: none, pinned): «La misma ventana, sin botón rojo, con "Desactivar" si
está activo», «Un botón rojo, "Eliminar aliado", junto a "Conservarlo". Sin escribir el nombre ni un
motivo», «Vuelve a la lista con "Se eliminó Berny"», «El campo se llama "A quién se remite", porque AnesVet
no es clínica. Se activa al elegir mascota y qué se remite», «Mostrar solo los convenios que valen para ese
plan» y «todo el Valle de Aburrá debería ver todos los convenios con cosas del Valle de Aburrá».

- **Eliminar va en el menú de tres puntos**, en rojo y tras un separador. Hereda la confirmación destructiva de
  «Anular remisión».
- **La ventana pregunta a la API antes de ofrecer nada**. Mientras no responde, o si falla, no hay botón rojo.
- **Con remisiones abiertas dice quién las cierra**, porque Administración elimina y no ve las remisiones. «Desactivar»
  va en secundario, porque lo que desactiva no se confirma en verde (`DESIGN.md`).
- **Al terminar se cierra la ficha** y el aviso de la lista recibe el foco. Se va al abrir otro aliado.
- **En «Emitir remisión»**, «A quién se remite» va a lo ancho, con el municipio de cada uno y qué es si no es una
  clínica. «Convenio» sale debajo al elegirlo, solo cuando lo decide el convenio, y también a lo ancho.
- **Sin nadie a quien remitir**, el campo lo dice y debajo va el porqué y quién lo arregla.
- **Tras el revisor (2026-12-24)**: lo que va a pasar se anuncia y describe al botón rojo, que no pierde el foco si
  falla. Mientras elimina, la ventana no se cierra. Si no se pudo cargar a quién se remite, lo dice con
  «Reintentar». Las opciones de los menús miden 44 px en táctil.

## Decisiones tomadas (2026-12-24, el editor de aliados, parte 5)

Aprobadas por el usuario ese día (seed: none, pinned): «Todo, en la misma ventana de crear», «Deja de servir en
ese momento, se confirma en rojo y no se reactiva», «Un menú de tres puntos en cada convenio, con "Corregir" y
"Terminar" en rojo», «Arriba los vigentes y los que aún no empiezan. Los vencidos y terminados, plegados en "Ya
no valen"», «Tarifa opcional, y diciendo que es solo informativa», «Con varios convenios obligar a elegir. Con
uno solo, se aplica ese y se muestra cuál es» y «Quitar "Nuevo convenio" a quien no se le remite».

- **La vigencia dice cómo está**, sin otra columna. «Desde el…», «Empieza el…», «Venció el…», «Terminó el…».
- **Uno vencido solo se corrige** (la fecha podía estar mal), y uno terminado no lleva menú.
- **«Vigente hasta» es opcional**, y vacío no tiene fin.
- **Hereda** la tabla apilable de la ficha, el menú de tres puntos y la confirmación en rojo de «Anular remisión».
- **La ficha de una peluquería no lleva verde**, porque su única acción es «Editar».
