---
version: 1
slug: "frontend-src-features-dashboard-dashboardpage-tsx"
primary_target: "frontend/src/features/dashboard/DashboardPage.tsx"
related_targets: ["frontend/src/features/dashboard/api.ts","frontend/src/features/dashboard/InicioAdmin.tsx","frontend/src/features/dashboard/cifras.ts","frontend/src/features/dashboard/ReportesProgramados.tsx","frontend/src/features/campanas/PlantillasWhatsApp.tsx","frontend/src/features/dashboard/Saludo.tsx","frontend/src/features/dashboard/enPestana.ts"]
---

# Panel del equipo · Inicio (R2-PAN-04)

## Alcance y modo

El Inicio del panel: el tablero de administración, comercial y operaciones, y la jornada del
médico. Superficie dentro de la línea visual de Familias (`DESIGN.md`); el sorteo fue de
composición, no de identidad. Modo: Operate. Construcción: en código. El boceto elegido es
`docs/rediseno/boceto-inicio-linea-de-hoy.html` (copia versionada del de la página de decisión).

## Público, tarea y restricciones

- Desde el 2026-11-19, un Inicio por perfil (Sección 12, `docs/perfiles-y-permisos.md`; abajo,
  «Decisiones tomadas (2026-11-19)»). Gerencia, en la oficina: el tablero de la Sección 8 (las seis
  cifras con su evolución, filtros y exportables) y sus reportes programados. Comercial, Atención al
  cliente y Operaciones: la línea de hoy con solo su trabajo y, encima, sus cifras del mes. El
  administrador: lo que falta configurar.
- Médico, con el celular: su jornada (decidido con el usuario el 2026-11-13): su ruta de hoy, sus
  consultas sin firmar y sus tareas. El Inicio entra en su barra inferior.
- Indicadores con su evolución: el backend sirve la serie de 12 meses (`GET
  /dashboard/evolucion`, decidido con el usuario) con la misma fórmula y caché que `GET
  /dashboard/indicadores`.
- Restricciones: roles de color del manual (series `--serie-1` a `--serie-4`, nunca el rojo como
  serie), una sola acción verde por vista, controles de 44 px en táctil, WCAG 2.2 AA, cifras
  tabulares, definiciones de `docs/indicadores.md`.

## Direction contract

THESIS: El día del equipo es una línea de metro: lo vencido agrupado arriba, la marca de Hoy y
lo que viene, cada estación con su acción; las cifras del período van en una franja encima, cada
una con su serie. Rechaza el tablero de tarjetas de cifras sueltas con accesos rápidos y una
columna de alertas, donde nada dice qué hacer ni si va mejor o peor.

OWN-WORLD: El de `DESIGN.md`. Franja blanca de seis cifras separadas por hilos: etiqueta de 12 px,
cifra de 24 px tabular, variación contra el período comparable y su serie en línea fina de
`--serie-*`, con el último tramo en curso marcado. Línea vertical de 8 px marina con estaciones
de 24 px: vencida roja con alerta, Hoy como marca marina, la próxima con halo verde, lo que viene
en contorno.

STORY: Quien entra ve si el período va mejor o peor que el anterior, luego qué está vencido y
cuánto, y lo atiende desde su estación; después, qué servicios hay hoy y mañana. El médico ve lo
mismo contado a él: lo que tiene sin firmar o vencido, Hoy y las paradas de su ruta.

FIRST VIEWPORT: 1440×900. Barra marina con Inicio activo. Saludo en GeosansLight de 34 px con el
día, y a la derecha período, ciudad y descargar. Franja de seis cifras a todo el ancho. Debajo,
dos columnas: la línea «Hoy en la operación» (vencido agrupado con su acción, la primera en
verde; Hoy; los servicios de hoy y mañana) y, a 420 px, servicios completados por tipo y recaudo
contra facturado. A 390: saludo, cifras en dos columnas, la línea. Interacción propia, tomada
del «Cuadro» a petición del usuario: cada cifra de la franja es un botón que abre bajo la franja
su serie de 12 meses en grande (eje de meses y de valores, la variación y el mes en curso marcado
como parcial); la cifra abierta queda seleccionada en verde hondo y se cierra con otra pulsación
o con Escape. Cada estación vencida abre su módulo ya filtrado.

FORM: la línea de hoy, con el gesto del cuadro (la cifra abre su serie); candidato 7 de 7 de la lista ordenada (repartido por el sorteo junto al 2
y al 4; encabezaba la mano y lo eligió el usuario); seed:421eac1201a7e39d.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Decisiones tomadas (2026-11-13)

- **El médico tiene su Inicio de jornada**, no un salto a Rutas: lo eligió el usuario frente a la
  recomendación de entrar en Rutas (que ya resolvía su día).
- **Mismo tablero, orden por perfil.** Comercial ve primero vigentes, afiliaciones, recaudo y
  mora; operaciones, rutas y satisfacción; lo vencido también se ordena por perfil.
- **La evolución la sirve el backend**: siempre 12 meses, que terminan en el mes del período
  elegido (el último marcado como parcial si no ha terminado), más el período comparable: el
  mismo tramo del mes (o del año) anterior, o los mismos días justo antes.
- **Ajuste del usuario sobre la carta elegida**: la cifra de la franja abre su serie en grande,
  para que la evolución sea un gráfico de verdad y no solo líneas en miniatura. «Mora al cierre» pasa a ser histórica: lo pagado después del
  cierre cuenta como pendiente ese día (antes, una serie habría mostrado meses pasados sin mora).

- **Revisión final (2026-11-13)**: `ship` tras dos pasadas de arreglos. En la primera se añadieron
  recaudo contra facturado en la columna, el mes en curso en la miniatura, la acción y el médico
  en cada estación de servicio, lo de hoy ya pasado antes de Hoy («sin atender»), la variación y el
  año en el panel de la serie, la comparación en la línea del saludo y un solo control
  «Descargar». En la segunda, la acción del día agrupado, el gráfico de recaudo que no se repite
  con la serie abierta y la línea base de la variación.

## Decisiones tomadas (2026-11-19): un Inicio por perfil

seed: none (pinned). Palabras del usuario que fijan la composición: «cada perfil debería ver lo suyo y
ya, en sincronía con los requisitos»; y, a pregunta, «el Inicio de Comercial, Atención al cliente y
Operaciones es la línea de hoy de cada uno… encima tres o cuatro cifras suyas» y «el Inicio del
administrador dice lo que falta configurar». Sustituye a «Mismo tablero, orden por perfil».

- **Gerencia**: el tablero tal cual; en lugar de «Hoy en la operación», sus reportes programados
  (Gerencia mide y no opera).
- **Comercial, Atención y Operaciones**: el saludo con su perfil y el mes, la franja con sus cifras
  (Comercial vigentes y afiliaciones; Atención recaudo, mora y satisfacción; Operaciones rutas,
  satisfacción y servicios completados; la franja ocupa la fila con dos o tres) y la línea de hoy con
  lo suyo: Comercial las conversaciones que esperan y las renovaciones; Atención la mora, sus tareas
  y los preventivos por autorizar; Operaciones sus tareas y la agenda de servicios. Sin filtros ni
  descargas: los cortes son de Gerencia.
- **Administrador** (`InicioAdmin.tsx`): «Lo que falta configurar», una fila por cosa, lo que bloquea
  primero y en tono de alerta; en el celular la acción baja a lo ancho. Todas las acciones iguales,
  suaves, sin verde (el usuario, 2026-11-20: «el primer botón es diferente a los demás cuando
  deberían ser todos iguales»). Una plantilla que citan las reglas y no está en el catálogo dice «no
  está registrada» y «Registrarla» abre la ventana de Plantillas con su código y su nombre; la que
  está y espera a Meta dice «no está aprobada en Meta» y lleva a la lista.

## Pendiente

- Lo que quedó, en las notas de cierre del rediseño (`docs/rediseno/notas-de-cierre.md`, «Lo que quedó del Inicio tras cerrar `R2-PAN-04`»).


## Decisiones tomadas (2026-12-09, unidad 59c: una persona con varios perfiles)

Palabras del usuario que fijan la composición (seed: none, pinned): «Su Inicio: una pestaña por
perfil, abriendo el del perfil principal. El tablero de Administración va como una pestaña más de su
Inicio», «con las pestañas se arregla la franja de cifras del Inicio», y elegidas por él entre
opciones: el componente `Pestanas` bajo el saludo con la elegida en `?perfil=`, y el tablero aparte
con la franja de cada línea en tres cifras como mucho.

- **Con varios perfiles**, el saludo (h1) va arriba con el día y los perfiles de la persona; debajo,
  una pestaña por perfil (la del principal primero y abierta) y «Tablero» si lleva Administración.
  Dentro de cada pestaña, el Inicio de ese perfil sin repetir el saludo: lo que resume la pestaña,
  sin el nombre del perfil, que ya dice la pestaña. Con un solo perfil y sin tablero, sin pestañas.
- **El tablero de Administración**: período y ciudad, la franja de sus cuatro cifras (recaudo,
  mora, rutas, satisfacción) con su serie, y sus dos paneles (servicios por tipo, recaudo contra
  facturado) lado a lado a lo ancho; sin exportar ni reportes, que son de Gerencia.
- **La franja**: la línea de Administración lleva recaudo, mora y rutas; la de Atención, su única
  cifra a todo el ancho; cuatro, dos por fila y en el escritorio ancho las cuatro.
- **Revisión final (2026-12-09)**: `ship` tras una pasada de arreglos: a 390 la tira de pestañas
  aprieta su relleno, y la tercera ya no queda cortada con un perfil de nombre largo.
