# Capturas para el revisor final

Cada superficie del rediseño se cierra con el agente `impeccable-finish-reviewer`, que no tiene
navegador: juzga solo por las capturas que se le pasan. **Una captura inválida le cuesta una
ronda entera**, porque responde `recapture` y no puntúa nada hasta tenerla. Este documento junta
lo aprendido al cerrar Familias, Rutas, Clínica, el portal, el Inicio y Servicios (2026-11-10 a
2026-11-14). El orden de las unidades está en la [hoja de ruta](../hoja-de-ruta-rediseno.md).

## Qué se captura

- **Una carpeta por superficie**: `.impeccable/review/<superficie>/` (ignorada por git), con el
  nombre `perfil-estado-ancho.png` (`administracion-abierto-1440.png`). Las de Familias están
  sueltas en `.impeccable/review/`.
- **Los cuatro anchos**: 1440, 1180, 900 y 390 px (alto 900, o 844 a 390), con cada perfil que
  usa la pantalla. El barrido responsive mide 375, 768, 900 y 1280 (el de 900 desde el 2026-11-16);
  aquí se ve además la composición, que el barrido no juzga.
- **Cada estado que importa**, no solo el reposo: la ficha abierta, cada pestaña, la ventana
  abierta, el error. Al pasárselas al revisor, se le dice cuáles son obligatorias.
- **Página completa para leer la composición; solo el viewport para probar posición.** Una
  afirmación del tipo «la ficha queda a la vista al abrir la última fila» no la acepta con una
  captura de página completa: hace falta la del viewport, tomada tras la acción.

## Cómo se toman sin que salgan mal

- **Esperar a un elemento de la pantalla (su título), no solo a la red.** La espera de sesión no
  se distingue por texto (el lema va dentro del SVG del logo) y una captura tomada antes enseña
  el esqueleto. Y después, a que no quede ninguno:
  `page.waitForFunction(() => !document.querySelector('.esqueleto'))`. El título llega antes que
  lo que carga aparte (la línea del Inicio): con solo él, la captura salió a medio cargar
  (2026-12-09).
- **Volver arriba antes de una de página completa** (`window.scrollTo(0, 0)`): si la página quedó
  desplazada, la barra fija sale pintada a media página. A 390 la barra inferior sale pintada a
  844 px de alto; es un artefacto conocido de la página completa y se le avisa al revisor.
- **Abrir y validar cada fichero antes de mandarlo**: que no esté en blanco, que enseñe lo que
  dice su nombre y que no se haya quedado a medio cargar.

## Sesiones y cupos

- **El ingreso por script es un formulario**: `request.post('/api/v1/auth/login', { form: {
  username, password } })`. Con `data` (JSON) responde 422.
- **Una sesión por perfil, guardada en un fichero** y reutilizada en vez de ingresar en cada
  script: el ingreso y la renovación admiten 10 por minuto por IP.
- **Tras cada contexto del navegador se vuelve a guardar su `storageState`**: la renovación rota
  el token, y si el siguiente contexto carga uno ya rotado, el backend lo trata como robo y
  cierra todas las sesiones del usuario.
- **Con una sesión guardada hace más de 30 minutos, el token de acceso ha vencido**: antes de
  pedir nada con `page.request`, carga una pantalla y espera a `networkidle` para que se renueve.
  (En el e2e no pasa: las sesiones son recién creadas.)
- **Las páginas sin sesión (el acceso) no necesitan gastar el cupo**: cada carga pregunta por
  `/auth/me` y prueba una renovación, que cuenta en el límite de 10 por minuto. Interceptar las dos
  con un 401 (`page.route`) deja capturar todas las que hagan falta; el estado del enlace
  (`/auth/enlace`) se simula igual.
- **Lotes por usuario con un minuto entre lotes**: la API admite 120 peticiones por minuto por
  usuario, y una carga del panel gasta de 8 a 12. No captures con los usuarios de la e2e justo
  antes de correrla, que los deja sin cupo (429). Cada pantalla, con el perfil que la usa
  ([perfiles y permisos](../perfiles-y-permisos.md)).
- **Los cuatro anchos sin recargar**, se abre cada estado una vez (la ficha, la ventana) y se
  captura a 1440, 1180, 900 y 390 con `page.setViewportSize`, que no hace peticiones. Así se
  capturaron los seis estados de la solicitud (unidad 8b) en una sola sesión, sin 429.
- **Un dato que la captura necesita y `datos_demo` no deja** (una solicitud) se crea por la API al
  empezar el script y se cierra al terminar (la solicitud se rechaza), para no dejarle a la e2e
  contra el stack algo abierto que no espera.
- **Ana queda congelada a la semana de sembrar** (`datos_demo` la deja debiendo, y la mora corre). Una
  captura del portal que necesita agendar simula su plan activo interceptando `/portal/plan` y se le
  dice al revisor (pasó el 2026-12-15, en la 8c).

- **Una captura en blanco sin error en la consola** puede ser la red del equipo: al cambiar
  (`ERR_NETWORK_CHANGED`), Chrome corta las conexiones, Vite recarga y la página se queda a medio
  cargar (2026-12-21). Se escucha `requestfailed` y se repite, y el script falla si el `body` casi no
  tiene texto.
- **Sin cupo de consulta en la base local** (la gasta cada siembra) se sube un momento
  `beneficios_plan.cupo` de `consulta_medica`, guardando antes los valores, y se devuelve al terminar.

## Páginas públicas (sin sesión)

Lo aprendido con la encuesta, el carnet y el registro en línea (`R3-PUB-03` y `R3-PUB-02`), y lo
que necesitará la portada:

- **Sin sesión y sin gastar el cupo de ingresos**: un `page.route` que responde 401 a
  `/api/v1/auth/*` (cada carga pregunta por `/auth/me` y prueba una renovación).
- **En español, también lo que pinta el navegador**: `newContext({ locale: 'es-CO' })` y
  `chromium.launch({ args: ['--lang=es-CO'] })`. Sin `--lang`, Chromium sin interfaz escribe
  «Choose File» en un campo de archivo aunque el `locale` sea `es-CO`.
- **Lo que la página guarda en la pestaña** (el token del registro en `sessionStorage`) se pone
  antes de cargar con `context.addInitScript(() => sessionStorage.setItem('timu-registro', '…'))`.
- **Lo que necesita un pago real** (el resultado del registro, el formulario de la familia) se
  simula interceptando `POST /afiliaciones/registro/consulta` con un registro realista; sin la
  pasarela de pruebas de Wompi no hay otro camino, y se le dice al revisor qué capturas son
  simuladas.
- **Un enlace con token que solo está en la base** (una encuesta) se lee de la base para capturar
  en local (`psql` sobre `db`); el barrido contra el stack no puede abrirlo y lo mide `e2e/` con
  la API interceptada.
- **Un botón de opción oculto se pulsa por su etiqueta** (`getByText('Por WhatsApp', { exact: true })`).
  Los del segmento de la recuperación tienen el `input` oculto y sin eventos de puntero, y pulsarlo
  por su rol deja la captura esperando 30 segundos (2026-12-16).
- **Un recorrido que pasa por varios pasos** (el registro) se escribe como un script que pulsa por
  rol y etiqueta, con una captura tras cada paso; una opción con el `input` escondido se pulsa por
  su texto (`getByText('Mi Amigo Fiel', { exact: true })`).

Y lo aprendido con la portada (`R3-PUB-04`):

- **Una sección larga se mira sola**: `page.locator('#aliadas').screenshot(...)`, con la barra sacada
  del flujo (`page.addStyleTag({ content: '.publica-barra { position: static !important; }' })`);
  si no, la barra pegada arriba sale pintada encima de la sección.
- **Las imágenes de abajo van con `loading="lazy"`**: antes de la página completa, se fuerzan
  (`for (const img of document.images) { img.loading = 'eager'; await img.decode() }`) o salen en
  blanco.
- **Cada color de plan se captura**: la línea del plan y las pastillas cambian con `color`, y el
  revisor pide verlas en los tres.

## Estados que los datos no tienen

- **Los que gastan datos** (una parada que se cierra, una consulta que se firma) se capturan en el
  orden en que los datos lo permiten: primero lo que exige el estado anterior.
- **Los que `datos_demo` no tiene** (una familia al día, citas en camino, un pago rechazado) se
  simulan interceptando la API con `page.route` en el script, y se le dice al revisor qué capturas
  son simuladas. La respuesta simulada tiene que ser realista: un 503 sin cuerpo, no uno con un
  `detail` inventado, que el revisor toma por texto del servidor.
  **Un comodín que responde `[]` a todo lo no simulado rompe una pantalla que espera un objeto**
  (el carnet de un peludo): se ve en blanco y parece un fallo de la pantalla. El comodín va primero
  y cada respuesta que es un objeto se simula aparte; ante una pantalla en blanco, se leen los
  `pageerror` antes de darla por rota (pasó el 2026-12-05 con la ficha del peludo).
- **Los que dependen de la hora** (un servicio de hoy que aún no llega, de noche) se capturan con
  el reloj del navegador fijado: ``page.clock.setFixedTime(new Date(`${hoy}T13:00:00Z`))`` antes
  de `page.goto`. Los datos siguen siendo los reales.
- **Si `datos_demo` se sembró otro día**, la ruta de la médica no aparece: vuelve a correr
  `docker compose exec -T api python -m scripts.datos_demo`.

## El script

Vive en el scratchpad y se copia a `frontend/` solo para ejecutarlo (`eslint .` lo recogería y
`verificar` fallaría); se borra al terminar. Sin copiarlo: escrito como CommonJS (`.cjs`, con
`require('@playwright/test')`), corre desde el scratchpad con `NODE_PATH=<repo>/frontend/node_modules
node <script>.cjs`; un `.mjs` no lee `NODE_PATH` (así se tomaron las capturas de la unidad 70). Como `/tmp` se vacía al reiniciar, este es el que se usó
para Aliadas y Administración. Los lotes van en un JSON aparte (`{"lote": [entradas]}`), un lote por
usuario y tanda:

```js
// Uso: SESIONES=<carpeta con sesiones/> node _capturar.mjs <salida> <lotes.json> [lote...]
// Entrada: [perfil, estado, ancho, url, {clics, soloViewport, reloj, rutas}]
//   clics: [rol, nombre, exacto?] pulsa por rol y nombre (^… es una expresión regular);
//          ['escribir', etiqueta, texto] y ['seleccionar', etiqueta, valor] rellenan un campo.
//   rutas: [patrón de la ruta de la API, cuerpo JSON] simula un estado que datos_demo no tiene.
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

import { chromium } from '@playwright/test'

const [OUT, FICHERO, ...ELEGIDOS] = process.argv.slice(2)
const LOTES = JSON.parse(readFileSync(FICHERO, 'utf8'))
const BASE = 'http://localhost:5173'
const ALTOS = { 1440: 900, 1180: 900, 900: 900, 390: 844 }
mkdirSync(OUT, { recursive: true })

const navegador = await chromium.launch()
for (const [n, lote] of (ELEGIDOS.length ? ELEGIDOS : Object.keys(LOTES)).entries()) {
  if (n) await new Promise((r) => setTimeout(r, 65000)) // un minuto entre lotes: el cupo de la API
  for (const [perfil, estado, ancho, url, op = {}] of LOTES[lote]) {
    const sesion = join(process.env.SESIONES, 'sesiones', `${perfil}.json`)
    const ctx = await navegador.newContext({ storageState: sesion, viewport: { width: ancho, height: ALTOS[ancho] } })
    const page = await ctx.newPage()
    try {
      if (op.reloj) await page.clock.setFixedTime(new Date(op.reloj))
      for (const [patron, cuerpo] of op.rutas ?? []) {
        // Solo rutas de la API: la URL de la página no se intercepta.
        await page.route((u) => u.pathname.startsWith('/api/') && new RegExp(patron).test(u.pathname + u.search), (r) =>
          r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(cuerpo) }),
        )
      }
      await page.goto(BASE + url)
      await page.waitForSelector('.contenido h1', { timeout: 20000 }) // un elemento, no solo la red
      await page.waitForLoadState('networkidle')
      for (const [rol, nombre, valor] of op.clics ?? []) {
        if (rol === 'escribir') await page.getByLabel(nombre).first().fill(valor)
        else if (rol === 'seleccionar') await page.getByLabel(nombre).first().selectOption(valor)
        else await page.getByRole(rol, { name: nombre.startsWith('^') ? new RegExp(nombre) : nombre, exact: !!valor }).first().click()
        await page.waitForLoadState('networkidle')
        await page.waitForTimeout(300)
      }
      if (!op.soloViewport) await page.evaluate(() => window.scrollTo(0, 0))
      await page.screenshot({ path: join(OUT, `${perfil}-${estado}-${ancho}.png`), fullPage: !op.soloViewport })
    } catch (e) {
      console.log('FALLO', perfil, estado, ancho, e.message.split('\n')[0])
    }
    await ctx.storageState({ path: sesion }) // la renovación rotó el token
    await ctx.close()
  }
}
await navegador.close()
```

**Una ventana larga desplaza solo su cuerpo**: la página completa no la recorre. Antes de capturar
se quita el foco (`document.activeElement.blur()`, si no el cuerpo queda desplazado hasta el último
campo escrito) y se captura el cuerpo arriba, en tramos intermedios y al fondo, con solape
(`.modal-cuerpo`, `scrollTo`), para que el revisor vea todo sin huecos. Lo aprendido con el editor
de reglas (`DEU-8`): el revisor rechazó la primera serie porque no se veía el principio.

Un resultado que sale más abajo del primer viewport (el de «Probar» en una regla) se captura a página
completa: con `soloViewport` queda fuera. Antes de mandar una captura, comprueba que es posterior al
último cambio del fichero que enseña (`ls --time-style=+%T`): el revisor lo mira y pide recapturar.

Las sesiones se crean una vez con el ingreso por formulario de arriba (`request.newContext` y
`ctx.storageState({ path })`), y un id real (`:id`) se pide a la API con `page.request` después de
cargar una pantalla.

## Lo que se le pasa al revisor

La petición original, las respuestas que dio el usuario, el contrato de la superficie
(`.impeccable/surfaces/`), los ficheros del artefacto, la lista de capturas con lo que enseña cada
una (y cuáles son simuladas), los hallazgos del hook y la ruta de
`.claude/skills/impeccable/reference/craft-floor.md`. Sin comp aprobado (construcción en código),
la referencia de crítica es el boceto elegido en el sorteo o, si no hubo sorteo, las superficies
ya cerradas del mismo mundo. Tras un `fix`, los arreglos se recapturan sobre los mismos ficheros y
se le piden puntuados (resolved, partial o unresolved) al mismo revisor.

**Las promesas de la superficie** (decidido con el usuario el 2026-12-15, problema de diseño 16). El
encargo le pide que cada texto que promete algo (un aviso, un mensaje, un plazo, alguien que escribe o
revisa) esté en el registro (`backend/tests/promesas.py`) con su veredicto, que uno que depende de algo
lo diga o se pregunte a la API, y que nombre como arreglo material la promesa nueva que no esté. La
guarda solo busca frases, y el revisor lee el sentido.

**Si corre una suite del backend mientras revisa, el encargo le prohíbe ejecutar `pytest` o
cualquier cosa contra `db-test`**: su `pytest` recrea el esquema y la suite en marcha deja de valer
(pasó el 2026-11-18). Vitest y la lectura de código sí puede usarlos.

## La skill

- `impeccable concept-seed --help` no imprime la ayuda: ejecuta una tirada sin modo. La forma del
  payload de la página de decisión la da `serve-question --schema`.
- `serve-question --wait --key <k>` sale con 3 cada 60 s sin respuesta: se repite en bucle en
  segundo plano hasta que salga 0.
- **Sin generación de imágenes** (este entorno), un sorteo de superficie se presenta con un boceto
  HTML por carta: la primera pantalla, autocontenida, con contenido real del producto y sin
  JavaScript, declarada como `html` en el payload (con `"htmlFrame": "390x844"` si la superficie se
  piensa primero para el celular) y sin `toggle` en `buildPath`. La página se abre con
  `xdg-open <url>`. El boceto elegido se copia a `docs/rediseno/boceto-<superficie>.html`:
  `.impeccable/mocks/` no se versiona.

## Auditoría renderizada (`/impeccable audit` y `critique`)

El detector sobre el código (`impeccable detect --json frontend/src`) no ve lo que solo existe al
pintar: el contraste real, los encabezados de cada pestaña, una tabla que no cabe. La auditoría de
`R4-CIE-02` ([lo que encontró](../rediseno/auditoria-r4-cie-02.md)) se midió así, con las
sesiones de arriba:

- **El detector sobre la página pintada, por CDP.** Chromium de Playwright lanzado con
  `chromium.launch({ args: ['--remote-debugging-port=9222'] })`, una sola página abierta a la vez,
  y por cada ruta, pestaña y ficha `impeccable detect --cdp 9222 --target <ruta de la URL> --json`
  (sale con 2 cuando hay hallazgos). Antes de fiarse de un resultado vacío, se inyecta en la
  página un texto en degradado y otro gris sobre gris: si el detector no los ve, no está leyendo
  la página. Con dos agentes a la vez, un puerto cada uno.
- **axe con todas las reglas**: `new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa',
  'wcag21a', 'wcag21aa', 'wcag22aa'])`, lo mismo que pide el barrido de `e2e-stack/`. Con un
  resultado de cero, comprueba que ninguna ruta acabó en `/login`: una sesión caída mide el
  ingreso y da un cero falso.
- **Los objetivos táctiles a 390 px**, con `getBoundingClientRect` de lo que se toca: por debajo
  de 24 px falla WCAG 2.5.8, y por debajo de 44 incumple el criterio del sistema (`R1-CMP-01`).
  El enlace de una fila de listado mide 22 px, pero su `::after` cubre la fila: no cuenta.
- **El informe.** `impeccable audit-storage` no existe en la versión instalada (`critique-storage`
  sí, y guarda en `.impeccable/critique/`, fuera del repositorio): el informe de una auditoría va
  a `docs/rediseno/`. Los scripts de una medición viven en el scratchpad de `/tmp`, que se vacía
  al reiniciar el equipo: lo que deba sobrevivir, al repositorio.
