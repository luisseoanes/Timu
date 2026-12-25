# Componentes

Inventario de lo que una pantalla reutiliza: la clase o el componente, cuándo va y qué regla
no se rompe. El aspecto y sus razones están en [`DESIGN.md`](../../DESIGN.md); aquí, cómo se
usa en el código. Las clases viven en
[`componentes.css`](../../frontend/src/styles/componentes.css) (y las de una vista concreta en
`vistas.css`). Si una pantalla necesita algo que no está aquí, se agrega a ese fichero y a
este documento, no dentro de la vista.

## Botones — `.btn`

| Variante | Clase | Cuándo |
| --- | --- | --- |
| Principal | `.btn-primario` | Verde lleno con texto marino. La acción que la pantalla quiere que ocurra. **Una sola por vista** (manual, sección 11); una ventana abierta es su propia vista. |
| Secundario | `.btn-secundario` | Blanco con borde. Alternativa de igual peso que no es la principal. |
| Suave | `.btn-suave` | Verde muy claro. Acciones secundarias: «Gestionar afiliación», «Registrar pago» dentro de una pestaña, «Agregar mascota». |
| Plano | `.btn-plano` | Sin fondo. Acciones terciarias y de fila (*Ficha*, *Historia*, *Editar*). |
| Plano de acción | `+ .btn-accion` | Acción de una fila que no es la principal, en el color de enlace para que no parezca deshabilitada: «Pagar esta», «Comprobante» en el portal. |
| Plano de peligro | `+ .btn-plano-peligro` | Acción destructiva dentro de una fila (*Dar de baja*, *Quitar*): rojo, para que no pese como las demás. |
| Peligro | `.btn-peligro` | Rojo lleno. **Confirmar** algo destructivo en una ventana (*Confirmar baja*, *Quitar contacto*). |
| Bloque | `+ .btn-bloque` | Ocupa todo el ancho. |
| Icono | `.boton-icono` | Cuadrado sin texto ni borde (cerrar una ventana, volver). **Exige `aria-label`.** |
| Variante de icono | `+ .btn-icono` | Un botón o enlace de la variante que sea, solo con icono, cuadrado de 40 px (44 en táctil): llamar y «Más acciones» en una parada. **Exige `aria-label`.** |

El texto dice exactamente lo que pasa: *Registrar pago*, *Abrir consulta de Luna*. Nunca
*Aceptar* ni *Enviar*. Deshabilitados, todos los llenos usan el mismo gris; durante el envío
el texto cambia a gerundio (*Registrando…*). En pantallas táctiles miden 44 px de alto.

## Campos — `.campo` + `.input`

`.campo` es la etiqueta más el control; la etiqueta siempre es visible, nunca solo un marcador
de posición. La ayuda va en `.campo-ayuda`, enlazada con `aria-describedby`. Un `.campo` no se
estira si su vecino de fila es más alto (`align-content: start`).

- `.input` — caja con borde, radio de campo y foco en azul. Es el estándar, también para
  `select`, `textarea` y el campo de archivo, cuyo botón toma la forma del secundario
  (`::file-selector-button`). La lista (`select`) lleva su propia flecha, dos degradados del
  rol de texto suave, y el calendario de los campos de fecha es una máscara pintada con el
  mismo rol: ninguno enseña el control del navegador. En pantallas táctiles, 44 px de alto y letra de 16 px (si no, iOS
  amplía la página al enfocar).
- `.buscador` — la misma forma que `.input`, con lupa y campo transparente. En la barra del
  panel y en los filtros de listado.
- `.campo-adorno` — el campo con su icono a la izquierda y, si hace falta, un botón de icono a la
  derecha (`.campo-accion`). Solo en las pantallas de acceso. Dentro de un `.campo` no hereda la
  letra de la etiqueta.
- `CampoClave` (`features/auth`) — la contraseña con su botón para verla y su ayuda enlazada
  (`aria-describedby`). La comparten el ingreso y la pantalla del enlace.
- `.campo > .error` — el error de un campo, debajo de él, en `texto-error` a peso normal; el
  campo lleva `aria-invalid` y lo enlaza con `aria-describedby`.
- Una casilla entre campos va en `label.acciones`; dentro de un `.formulario` se alinea con la
  base de los campos.

Los errores van en `.error` bajo el campo, dicen qué pasó y cómo resolverlo, y no piden
disculpas: *El correo o la contraseña no coinciden. Intenta de nuevo.*

## Tarjetas — `.tarjeta`

Superficie blanca y radio de panel, sin sombra (las superficies son planas). Contenedor de un
bloque de contenido. El título de una tarjeta de primer nivel es un `h2` en `.tarjeta-cabeza` (con
aspecto de encabezado de bloque, en Inter) y sus apartados, `h3`: el barrido de
`e2e-stack/responsive.spec.ts` falla si los encabezados de una pantalla saltan un nivel. Dentro de la ficha de familia pierden fondo y relleno: blanco sobre
blanco solo añadía sangría.

- `.tarjeta-cabeza` — título a la izquierda y enlace, dato o acción a la derecha.
- `.bloque` — un apartado dentro de una tarjeta (título `h3` y su tabla o lista), separado del
  anterior.

## Insignias de estado — `Insignia` y `Distintivo`

`src/components/Distintivo.tsx`. **Todo estado lleva icono y texto, nunca solo color**
(manual, regla 4). `<Insignia tono="alerta">En mora</Insignia>` pinta la pastilla con su
icono; `<Distintivo dominio="servicio" valor="agendado" />` toma etiqueta y tono del mapeo
único de `src/lib/estados.ts`, para que un estado se vea igual en todos los módulos. Un
estado que el mapeo no conozca sale en tono neutro en vez de romper la pantalla. Tonos: `ok`,
`alerta`, `info`, `peligro`, `neutro`. Cada tono trae su icono; un estado que comparte tono con
otros declara el suyo en el mapeo (`icono`: En ruta, En atención, la prioridad Alta), y
`<Insignia icono="…">` lo admite también fuera de un dominio.

Un estado derivado se calcula en `lib/estados.ts`, no en la pantalla: `estadoCuota(cuota)`
devuelve `vencida` para una cuota pendiente o parcial con días de mora, que la API no guarda
como estado.

## Tablas — `.tabla` y `.tabla-apilable`

Cabeceras en versalitas apagadas, filas separadas por línea suave. La primera columna lleva
`.principal`, los números `.numero`, y la tabla va siempre dentro de `.scroll-x` para que se
desplace ella y no la página.

**Una tabla nueva es `tabla tabla-apilable`.** Cuando su contenedor mide menos de 640 px (no
la ventana: junto al listado, la ficha es estrecha también en un escritorio), cada fila se
vuelve un bloque: la primera celda es el título y el resto, pares etiqueta y valor. Para eso
cada celda lleva `data-etiqueta` con el texto de su cabecera, y la de acciones va en
`td.tabla-acciones` (sin etiqueta), que se pasa a una fila de botones debajo. Apilado, el valor va
a la derecha de su etiqueta; si es largo y se parte, sus líneas empiezan a la izquierda. Una
columna de acciones que en una vista siempre estaría vacía no se pinta (Remisiones utilizadas,
vencidas y anuladas).

## Ventanas — `Modal`

`src/components/Modal.tsx`, sobre Radix Dialog. Cabecera y pie fijos, y **solo el cuerpo se
desplaza**: la acción principal se ve siempre. En pantallas de hasta 600 px es una hoja que
sube desde abajo.

El formulario de una ventana lleva un `id` y el botón de guardar, en el `pie`, lo envía con
`form="<id>"`. Los campos vacíos no viajan (`undefined`, no `""`). Mientras guarda, el botón
dice «Guardando…» y queda deshabilitado; el error del servidor aparece con `role="alert"`
dentro del formulario, y al cerrar se limpia (`mutation.reset()`).

**Un formulario de varias pantallas** (`EditorAliado`) cambia dos cosas. El error del servidor va en el `pie`,
junto a «Guardar» (`.aliado-error`), porque al final del cuerpo no se vería, y el campo que la API no aceptó se
marca con `aria-invalid`, se enlaza con ese error y recibe el foco. Y cerrarla con cambios pregunta antes, en
una segunda ventana («Seguir editando» y «Salir sin guardar» en rojo). El velo de una ventana abierta sobre
otra tapa también la de debajo (`.modal ~ .velo`). Al editar manda solo lo que cambió, y ahí un campo vacío
viaja como `null`, que es como se borra.

Una confirmación no lleva cuerpo: título, descripción con lo que pasa y, en el pie, las dos salidas
(«Mantenerla», «Dejarlo activo» y la acción). Sin `children`, la ventana no pinta el cuerpo. Lo que no
se deshace confirma con `btn-peligro`; lo que se deshace (activar, desactivar un plan) va en el menú de
tres puntos y no confirma.

**Lo que se aprendió al confirmar algo que no se deshace** (`EliminarAliado` y `TerminarConvenio`, 2026-12-24).
- El botón rojo usa `aria-disabled` mientras espera, no `disabled`, que le quita el foco. Si falla, se repite desde
  ahí. Y la ventana no se cierra a mitad, porque parecería que no se hizo.
- Si lo que va a pasar lo dice la API, el rojo no sale hasta que responde bien (`isSuccess`, no `data`, que React
  Query conserva tras un fallo). El texto va en una región `aria-live` y describe al botón.
- Lo que la ventana dice de los demás se cuenta sin contar con el suyo (`x.id !== c.id`), porque la lista se recarga
  con ella abierta.
- Si hay dos con el mismo nombre, el título dice cuál.

## Capas — `--capa-*`

Todo `z-index` sale de la escala de `tokens.css`: `--capa-elevada` (algo que pisa a sus
vecinos, como una estación sobre su línea), `--capa-barra` (barras fijas), `--capa-velo`,
`--capa-ventana` y `--capa-menu` (un menú abierto desde una ventana). La guarda de tokens
rechaza un número suelto.

## Menús — Radix DropdownMenu

`.menu` y `.menu-item` (en `vistas.css`): el «Más» de la barra, la cuenta y «Gestionar
afiliación». `.menu-item-peligro` para una entrada destructiva, tras un `.menu-separador`. Un
submenú (`Menu.Sub`, con `.menu-item-sub` y la flecha `derecha`) elige entre varios sin abrir una
ventana: «Asignar a…» en Tareas. En una fila, el de tres puntos lleva lo que no es la acción del día:
«Dar de baja» en la tabla de Mascotas de la ficha, «Iniciar» y «Asignar a…» en Tareas.
Lo raro o destructivo va en un menú, no junto a la acción principal: una fila deja a la vista una
sola acción, la que le toca a quien mira.

## Carga de una pantalla — `CargandoPantalla`

El paquete va partido: las páginas públicas y el ingreso cargan con la app; cada módulo
del panel, el portal y la clínica aliada, al abrirse (`lazy` en `App.tsx`). Mientras llega su código,
la pantalla pinta `CargandoPantalla` (el esqueleto de `Consulta`) dentro de su layout, que no
desaparece: el `Suspense` va alrededor del `Outlet` de `AppLayout` y de `PortalLayout`. Una
página nueva entra en `App.tsx` con `perezosa(<módulo>, '<Página>')`, nunca con un import estático.

## Saltar al contenido — `SaltarAlContenido`

`src/components/SaltarAlContenido.tsx`: el primer elemento de `AppLayout`, `PortalLayout` y
`MiClinicaPage`, que solo se ve al enfocarlo con el teclado y pasa el foco al `main` (`id` en
`ID_CONTENIDO`, con `tabIndex={-1}`). Un espacio con sesión nuevo lo lleva igual.

## Menú de la cuenta — `MenuCuenta`

El de la barra marina de los tres espacios (`AppLayout`, `PortalLayout` y `MiClinicaPage`):
`nombre`, `detalle` (el perfil, «Portal de familias» o la clínica y su ciudad) y `alSalir`. Pinta
las iniciales en `.cuenta` y el menú con quién es y «Cerrar sesión». Una opción nueva de la cuenta
se añade aquí, no en cada layout.

## Logo — `MarcaTimu`

`src/components/MarcaTimu.tsx` pinta el SVG del vector de TIMU: completo (con lema y
siluetas) o `compacta` (solo el logotipo, donde el lema no se leería, por debajo de unos
60 px de alto), y a color o `claro` (en blanco) sobre la superficie de marca. Nunca se dibuja
con texto ni se recolorea. Cómo se regeneran los SVG: `src/assets/marca/README.md`.

## Línea de la familia — `LineaFamilia` y `LineaMini`

`features/familias/LineaFamilia.tsx`, el componente propio de la dirección «la línea de
metro». `LineaFamilia` dibuja el año de una familia: estaciones como botones (llena = hecha,
anillo marino = próxima, roja con icono = vencida), «Hoy» marcado, lo del mismo día en una
estación y las hechas antiguas plegadas en «N hechas». Mide su propio ancho y pasa a vertical
cuando las paradas no caben con su rótulo (`orientacion` en `linea.ts`). `LineaMini` es la
miniatura de una fila del listado, con su resumen en `aria-label`. El color es el del plan
(`data-color`), gris sin plan.

## Línea de la ruta — `LineaRuta` y `LineaRutaMini`

`features/rutas/LineaRuta.tsx`. La ruta del día como una lista vertical de estaciones (`ol` con
`aria-label="Paradas de la ruta"`): las hechas plegadas tras la pastilla «N hechas» (un
interruptor con `aria-expanded` que no desaparece), la que toca abierta con su
dirección como `h3` y sus acciones (`AccionesParada`), las que faltan con un botón de resumen
(`aria-expanded`) que las abre en su sitio, y las omitidas aparte. Qué parada toca, el avance y
los enlaces de navegación y WhatsApp salen de `ruta.ts`, sin React, con sus pruebas.
`LineaRutaMini` es la miniatura de una fila del listado de rutas, con su resumen en
`aria-label`. La línea es marina (`--ruta-recorrida` y `--ruta-pendiente`), nunca del color de un
plan.

## Línea del portal — `LineaPortal`

La línea de la familia contada a la familia (`features/portal`): vertical, abierta en «Hoy», lo
hecho plegado y lo vencido agrupado con su acción. Qué estaciones salen y qué acción es la
verde lo decide `linea.ts` (`recorrido`, `accionPrincipal`), que se prueba aparte; la ficha de
un peludo usa la misma con sus estaciones (`delPeludo`). Detalle en `DESIGN.md`.

## Acceso a un peludo — `AccesoPeludo`

Tarjeta enlace con la foto (o la huella), el nombre y lo que tiene vencido. Sin la línea
cargada (`vencidos: null`) no dice «Al día»: no lo sabe.

## Filas del portal — `.portal-lista` y `.citas`

Qué a la izquierda, su estado y su acción a la derecha; en un contenedor de 480 px o menos la
acción baja a su fila, alineada a la derecha. Las de citas llevan delante el día y la hora
(`.cita-cuando`).

## Consulta guiada — `ConsultaGuiada`

`features/clinica/ConsultaGuiada.tsx`. La consulta clínica como una línea de cinco estaciones
(`ol` con `aria-label="Apartados de la consulta"`, cada estación un botón con su estado en el
nombre accesible y `aria-current="step"` en la actual), un apartado por pantalla con su título
como etiqueta del campo y su ayuda como descripción, y el pie con «Anterior» y «Siguiente:
<apartado>» o «Firmar consulta». La lógica (qué falta para firmar, qué cambió, dónde abrir, la
consulta anterior de referencia) está en `consulta.ts`, sin React, con sus pruebas. La lectura
de una consulta firmada y sus adjuntos están en `LecturaConsulta.tsx`.

## Estados de carga, error y vacío — `Consulta`

Los tres son obligatorios en cualquier pantalla que consulte la API. `src/components/
Consulta.tsx` los resuelve: recibe la consulta de React Query y los textos, y entrega los
datos al contenido.

- **Cargando** — esqueleto (`.esqueleto`) con el texto para lectores de pantalla en
  `role="status"`.
- **Error** — la causa que devuelve el servidor (`detail`, ya escrita para quien usa el
  sistema) y «Reintentar» solo ante un fallo pasajero.
- **Vacío** — texto que explica por qué no hay nada y qué hacer: *Ninguna familia coincide
  con el filtro.* Nunca una tabla en blanco.

## Formularios — `.formulario`

Rejilla de dos columnas; `.ancho` hace que un campo ocupe la fila completa. Bajo 900 px pasa
a una columna. El resultado de guardar se dice con `.error` o `.exito`, nunca solo con color.

## Ficha de datos — `.ficha`

Lista de definiciones (`<dl>`) para mostrar un registro: etiqueta en versalitas y valor en
tinta. Se acomoda sola en tantas columnas como quepan.

## Acciones — `.acciones`

Fila de botones de una tarjeta o una ficha. En la cabecera de una ficha, `.ficha-acciones`:
una sola fila que se pliega en orden, alineada a la izquierda, con la principal primero.

## Pestañas — `Pestanas`

Sobre Radix Tabs (`src/components/Pestanas.tsx`): flechas, roles `tab`/`tabpanel` y foco los
pone Radix. Admite modo controlado (`valor`, `onCambio`) para que otra parte de la pantalla
abra una pestaña. En pantallas estrechas se desplazan en una sola fila: si no caben, el borde por
el que sigue la tira se desvanece (`data-desborda` en `.pestanas-lista`, «derecha», «izquierda» o
«ambos»), y la pestaña activa se trae a la vista al montarse y al cambiar. Son secciones de un
registro, no navegación entre módulos.

## Conversación — `BurbujaMensaje`

`src/components/BurbujaMensaje.tsx`: un mensaje de WhatsApp en una lista `.comercial-mensajes`, lo
que escribió la persona a la izquierda y lo que le escribimos a la derecha. La usan la ficha del
interesado y la conversación que abre un mensaje en Mensajes, que marca con `destacado` (y
`aria-current`) el mensaje del que se partió.

## Campo con su acción — `.campo-con-accion`

Un campo de hasta 360 px y su botón en una línea, alineados abajo para que el botón quede a la
altura del campo y no de la etiqueta; el error baja a su fila. «Buscar» en Supresión de datos y
«Guardar» del tope de la IA.

## Historial — `.historial`

Lista de cambios de un registro: lo más reciente primero, fecha a la izquierda y qué cambió a
la derecha, con los campos por su nombre legible.

## Paginación — `Paginacion`

Para listados que devuelven `Page<T>`: rango visible (*1–50 de 120*) y botones *Anterior* y
*Siguiente*. No aparece cuando todo cabe en una página.

## Filas — `.fila`

Lista compacta: icono cuadrado, cuerpo con título y subtítulo, y un dato o insignia a la
derecha (próximos servicios, movimientos de cartera). La fecha de la derecha se parte en dos
líneas antes de apretar el texto.

## Avisos — `.aviso`, `.aviso-error`, `.aviso-ok`, `.aviso-info`, `.aviso-alerta`

Bloque informativo dentro de una tarjeta, o resultado de una acción en las páginas de acceso.
`.aviso-alerta` es lo que pide actuar sin ser un error (en la encuesta: qué hacer si es urgente).
`.aviso-info` es una consecuencia que conviene saber antes de seguir (qué cupo gasta una cita al moverla),
con la misma caja que los otros tres, porque se alternan en el mismo sitio.
Una condición que exige acción va con su botón, bajo el texto (`.aviso-con-accion`), y varias, en
`.aviso-acciones`. El texto de un aviso y el de `.error` no pasan de `60ch` (unos 70 caracteres por línea); una lista
de fallos dice cada motivo una vez, con lo que falló por él (`agruparPorMotivo`, en Administración). El icono no encoge (`flex-shrink: 0`) y el texto va
en un solo elemento: el aviso es flex, y un `span` suelto (un teléfono con `.sin-cortes`) pasaría a
ser otra columna.

## Calificación — `.calificacion` y `.calificacion-seguimiento` (encuesta)

Opciones de radio en tarjetas: el `input` se oculta y se marca pulsando la etiqueta (por eso se
prueba en `e2e/publicas.spec.ts`, no en jsdom). `.calificacion`, cinco en fila con número y
palabra; `.calificacion-seguimiento`, tres filas de 48 px con icono y frase, y la novedad elegida
con el tinte de alerta. El `legend` va sin relleno, alineado con las etiquetas de los campos.

## Planes del registro — `.registro-plan` y `.registro-cobertura`

El plan se elige como pastilla en su color (borde del color; elegida, llena con su par de texto
`--plan-*-texto`), nunca en un desplegable, en tres columnas también en el celular. El elegido se
abre con «Lo que cubre <plan>»: cabecera del color del plan, cada beneficio con su texto de la API
(`texto`: «1 al mes», «2 al año · cubre el 40 %») y sus condiciones (carencia, lo que no cubre y
términos) solo si el catálogo las tiene. El comparador (`.registro-comparador`, `features/publico/Comparador.tsx`)
pone el precio, cada servicio, los beneficios adicionales y las condiciones lado a lado; lo que es
igual en todos lo dice una vez, centrado sobre las columnas con fondo hundido, y se apila bajo 480 px
de contenedor con el plan en color en cada valor. Lo usan el registro y la portada, los
dos en `publico`: por eso no sube a `src/components/`.

## Indicadores — `.indicadores` / `.indicador`

Tarjetas de cifra: título en versalitas, valor grande (`--t-cifra`, números tabulares) y una
línea de detalle. La fórmula va en `title`. Con dos o tres cifras sueltas, `.indicadores-pocos`
las deja a su medida (hasta 260 px) en vez de estirarlas a todo el ancho.

## Fila de cifras — `.cifras`

Dos a cuatro importes que se leen juntos (en Mi clínica, lo que cuesta, lo que cubre TIMU y lo que
paga la familia, o los totales del mes; en Administración, lo gastado en IA y lo que queda): celdas blancas iguales en una fila, separadas por hilos, con la etiqueta en
versalitas y la cifra a 24 px. Ocupan el ancho de lo que acompañan, para que cada hilo caiga en el
hueco de sus columnas. En un contenedor de menos de 480 px (quien la usa declara `container-type`) pasan a filas de libro de cuentas: la
etiqueta a la izquierda y el importe a la derecha, en columna. Sin datos (un mes sin atenciones) no
se pintan ceros: basta la frase del vacío.

## Gráficos — `GraficoSerie`, las barras del Inicio y `.barra-presupuesto`

`GraficoSerie` (`features/dashboard`) pinta la evolución de una o varias series en el tablero de
Gerencia, con leyenda solo si hay más de una; las barras del Inicio (`.inicio-barras`) comparan
magnitudes de una sola serie (`--serie-1`) con el valor rotulado y sin leyenda, y
`.barra-presupuesto` dice cuánto del tope mensual de la IA va gastado. Las series salen de los
roles `--serie-*`, nunca del color de un plan ni de un estado. El aspecto, en `DESIGN.md`.

## Bandejas — `.bandeja-*`

La pieza común de Tareas, Cartera, Preventivos, Conversaciones (Comercial), Remisiones (Aliadas), Usuarios y los eventos de la pasarela (Administración): `.bandeja-filtros` con el selector segmentado de
vistas (`.segmento.bandeja-vistas`; `.bandeja-vistas-tres` si son tres, que caben en una fila del
celular) y su recuento (`.segmento-recuento`, separado del nombre por un espacio para que el nombre
accesible sea «En mora 1»), `.bandeja-filtro` para el buscador y las listas, y en la tabla
`.bandeja-tabla` (la primera celda apilada es un bloque), `.bandeja-titulo`, `.bandeja-detalle` y
`.bandeja-vencida` (icono, fecha y la palabra, que bajan de línea enteras).

## Línea de etapas y conversación — `FichaInteresado`

`features/comercial/FichaInteresado.tsx`: `LineaEtapas` (`ol.comercial-etapas`) pinta el embudo
con la geometría de la guía de la consulta (`consulta-estacion`), sin botones; la actual lleva
`aria-current="step"`. La conversación (`.comercial-conversacion`, `.comercial-mensaje` con
`data-direccion`) se abre en lo último y se refresca cada 15 s mientras la ficha está abierta;
con mensajes anteriores fuera de la vista lleva `data-anteriores` y lo alto se desvanece en el
fondo de la caja. En la bandeja de Mensajes de Campañas, la dirección va con palabra e icono
(`entrante` en el azul de info, `saliente`).
Los teléfonos se escriben con `telefono()` de `lib/formato.ts` («+57 300 444 5588»).

## Acciones de un preventivo — `AccionesPreventivo`

`features/preventivos/AccionesPreventivo.tsx`: las ventanas de autorizar (varios a la vez, todo
marcado), agendar (contra las franjas de la ciudad de la familia), registrar una aplicación sin
visita y cancelar. `GestionarPreventivo` abre el paso que toca a los preventivos de una estación de la
línea de Familias; lo inyecta `App.tsx` en `FamiliaDetallePage` (prop `GestionarPreventivo`, con su
tipo `GestionarPreventivoProps` exportado por `familias`) para que `familias` no importe `preventivos`.

## Ventana de pago — `RegistrarPagoModal`

`features/cartera/RegistrarPagoModal.tsx`, exportada por `cartera`: pago recibido fuera de la
pasarela. La usan la ficha de Familias (desde una cuota de la línea o la pestaña Cartera) y la bandeja
de Cartera, que le pasa el titular para el título y la cuota más antigua.

## Selector de familia — `SelectorFamilia`

`features/familias/SelectorFamilia.tsx`, exportado desde `@/features/familias`: widget del
dominio (consulta familias), así que no sube a `src/components/`. Buscar y elegir una familia
dentro de un formulario (servicios, tareas, remisiones, orientación virtual). Con `enfocar`, la
búsqueda toma el foco al montarse (lo usa «Agendar servicio», donde la familia es lo primero que se
llena). La familia elegida dice documento y ciudad en una sola línea (`.seleccion-dato`).

## Día y franja de una cita — `SelectorFranja` y `AvisoDelPlan`

`features/servicios/SelectorFranja.tsx`, en las tres ventanas del panel que ponen fecha (agendar, programar
una solicitud y reprogramar). Entre el día y las franjas va lo que el plan dice de ese día
(`AvisoDelPlan`), con el texto que escribe la API (`aviso`) y, si otro día sí se puede, «Ir al {día}». Un
día que el plan no cubre no enseña franjas. La pregunta lleva la hora de la franja elegida o, sin ella,
el final del día (`paraElPlan`), y al cambiar de día conserva la respuesta anterior hasta tener la nueva,
con el botón apagado mientras tanto. El portal tiene el suyo, `SelectorCupo` (`features/portal/Agenda.tsx`),
que cambia los horarios por el porqué.

## Franjas y opciones — `.cupo`

Chips con `aria-pressed` para elegir un horario disponible, un estado o una ciudad en un
filtro. Los agotados quedan deshabilitados. `.cupos-rejilla` los pone en tres columnas iguales,
solo cuando cada franja es una hora suelta (la ventana de agendar un preventivo): las franjas que
dicen el rango («10:00 a. m. – 11:00 a. m.») se partirían.

## Borrador de IA — `.borrador-ia`

Recuadro punteado en tono informativo para todo lo que sugiere la IA. Siempre dice que el
profesional lo revisa y nunca se envía solo.

## Utilidades de `src/lib/`

- **`formato.ts`**: moneda, fechas (`fecha`, `fechaCorta`, `fechaLarga`, `fechaHora`), horas y
  franjas (`hora`, `rangoHoras`: «10:00 – 11:00 a. m.»), `edad` de una mascota, `peso` («8,4 kg»),
  porcentajes, `telefono` (el celular «+57 300 444 5588» y el fijo «601 765 4321») y `dolares` («US$
  50,00», el gasto de la IA), como en Colombia. `telefonoNacional` quita el +57 donde se lee en
  Colombia (la portada, los aliados), y `horasSinPartir` evita que «6:00 p. m.» se corte entre renglones.
- **`errores.ts`**: `mensajeError` para mostrar un fallo, `camposConError` y `codigoError` para marcar el
  campo que la API no aceptó, y `esErrorPasajero` y `esConflicto` para decidir qué hacer.
- **`useRetrasado.ts`**: el valor tras una pausa, para lo que se consulta mientras se escribe.
- **`useTraerALaVista.ts`**: trae a la vista la ficha que se abre desde el final de un listado. La ficha
  necesita su `scroll-margin-top`, o la tapa la barra fija.
- **`estados.ts`**: el mapeo único de estados a etiqueta y tono, y los estados derivados
  (`estadoCuota`).
- **`permisos.ts`**: `puede(usuario, accion)` decide qué se muestra e `inicioDeRol(rol)` a
  dónde va cada perfil al ingresar. El mapa repite los roles que exige el backend en cada
  `requiere(...)`: si cambia allá, se cambia aquí en el mismo commit. Ocultar un botón no
  autoriza nada; el servidor sigue respondiendo 403.
- **`enlaces.ts`**: `enlaceWhatsApp(telefono)` abre una conversación con un teléfono guardado en
  E.164 (Rutas y la bandeja de Preventivos).
- **`descargas.ts`**: `descargar(ruta, params, nombrePorDefecto)` baja un CSV, Excel o PDF con
  la sesión del usuario y respeta el nombre de `Content-Disposition`.
