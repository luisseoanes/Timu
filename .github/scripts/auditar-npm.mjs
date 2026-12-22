// `npm audit` de las herramientas (desarrollo y publicacion) con las excepciones escritas aqui.
//
// Uso: node .github/scripts/auditar-npm.mjs   (en el directorio del package.json que se audita)
//
// Falla si hay un aviso alto o critico que no esta en las excepciones de su paquete, y tambien si
// una excepcion ya no aparece: la lista solo encoge, y una que sobra se borra en vez de olvidarse.
// Las moderadas se listan sin fallar, como `npm audit --audit-level=high`.
//
// npm no tiene un `--ignore-vuln` como pip-audit. Una excepcion solo entra cuando el aviso no tiene
// version corregida (no hay a que actualizar ni que fijar con `overrides`) y nunca para lo que se
// despliega: el paso del panel en produccion sigue con `npm audit --omit=dev`, sin excepciones.
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'

// Por paquete (el `name` del package.json auditado), porque el script corre en dos directorios y
// una excepcion que sobra en uno lo haria fallar. Una nueva va con su motivo y su fecha:
// { 'GHSA-…': 'paquete: motivo, sin versión corregida' }.
// La de picomatch (GHSA-fc5q-39xc-vjpf, del 2026-11-17) dejo de salir el 2026-11-18.
const MOTIVO_TAR = 'tar en el npm de @semantic-release/npm: ningún npm trae la versión corregida'

const EXCEPCIONES_POR_PAQUETE = {
  'timu-frontend': {},
  'timu-release': {
    // 2026-12-01. El tar corregido (8.0.0) existe, pero este va empaquetado dentro de npm
    // (inBundle), que trae @semantic-release/npm: overrides no lo alcanza (comprobado), ningun npm
    // publicado trae tar 8 (hasta 12.2.3 llevan 7.5.22) y npm 11.19.0, con un tar anterior, suma
    // diez avisos altos. Ademas ese plugin no esta en release.config.js: no se carga.
    // Sale de aqui en cuanto npm publique una version con tar 8: el script falla si sobra.
    'GHSA-25mm-r35j-6hgm': MOTIVO_TAR,
    // 2026-12-03. Dieciocho avisos altos mas del mismo tar (se corrigen en 7.5.24, 8.0.0 u 8.0.2),
    // por la misma razon: ningun npm publicado trae un tar corregido (comprobado ese dia: hasta
    // 12.2.3, todos llevan 7.5.22).
    'GHSA-mhqm-9wj8-w7r4': MOTIVO_TAR,
    'GHSA-jmj2-9c5q-vw73': MOTIVO_TAR,
    'GHSA-hqgx-p3r3-2cfg': MOTIVO_TAR,
    'GHSA-gvrf-jx37-rjv5': MOTIVO_TAR,
    'GHSA-6wwr-g865-f46r': MOTIVO_TAR,
    'GHSA-4pf9-5fpx-xmr6': MOTIVO_TAR,
    'GHSA-3wwj-8j6r-q339': MOTIVO_TAR,
    'GHSA-98v3-7xjr-fg83': MOTIVO_TAR,
    'GHSA-wpwg-r92p-fjjh': MOTIVO_TAR,
    'GHSA-rgjp-p5j7-w36x': MOTIVO_TAR,
    'GHSA-qv2w-fc3h-pm27': MOTIVO_TAR,
    'GHSA-mpg7-vg3p-wc3m': MOTIVO_TAR,
    'GHSA-ffhw-4r4q-5cwv': MOTIVO_TAR,
    'GHSA-7c32-79xj-j3jp': MOTIVO_TAR,
    'GHSA-72fp-85cc-g945': MOTIVO_TAR,
    'GHSA-ph3c-p786-j4rp': MOTIVO_TAR,
    'GHSA-xm6h-2993-3ch9': MOTIVO_TAR,
    'GHSA-9hmx-4f52-v64x': MOTIVO_TAR,
    // 2026-12-05. Uno mas del mismo tar (se corrige en 8.0.0), por la misma razon: npm 12.2.3, el
    // ultimo publicado ese dia, sigue llevando tar ^7.5.22.
    'GHSA-9239-v992-p74f': MOTIVO_TAR,
    // 2026-12-08. Dos mas del mismo tar (se corrigen en 8.0.0), por la misma razon: npm 12.2.3, el
    // ultimo publicado ese dia, sigue llevando tar ^7.5.22.
    'GHSA-5qxq-cgm8-6j7r': MOTIVO_TAR,
    'GHSA-343g-5v7x-x325': MOTIVO_TAR,
    // 2026-12-22. promzard (inyeccion de codigo por los nombres de las propiedades de su contexto),
    // en el mismo npm empaquetado, que lo trae por init-package-json: overrides no lo alcanza, no
    // hay version corregida (la 4.0.0, la ultima, tambien esta afectada) y el plugin no se carga.
    'GHSA-fc4x-77cm-c82f': 'promzard en el npm de @semantic-release/npm: sin versión corregida',
  },
}

const { name: paquete } = JSON.parse(readFileSync('package.json', 'utf8'))
const EXCEPCIONES = EXCEPCIONES_POR_PAQUETE[paquete]
if (!EXCEPCIONES) {
  console.log(`El paquete ${paquete} no está en EXCEPCIONES_POR_PAQUETE: añádelo, aunque sea vacío.`)
  process.exit(1)
}

const GRAVES = new Set(['high', 'critical'])

let salida
try {
  salida = execFileSync('npm', ['audit', '--json'], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 })
} catch (e) {
  // `npm audit` sale con error si encuentra algo; el informe sigue en stdout.
  salida = e.stdout
}
const informe = JSON.parse(salida)

const avisos = new Map()
for (const [paquete, vuln] of Object.entries(informe.vulnerabilities ?? {})) {
  for (const via of vuln.via) {
    if (typeof via !== 'object') continue
    const id = via.url.split('/').at(-1)
    avisos.set(id, { paquete, gravedad: via.severity, titulo: via.title, rango: via.range })
  }
}

const bloquean = []
for (const [id, a] of avisos) {
  const marca = id in EXCEPCIONES ? 'excepción' : GRAVES.has(a.gravedad) ? 'BLOQUEA' : 'aviso'
  console.log(`${marca.padEnd(9)} ${a.gravedad.padEnd(8)} ${id} ${a.paquete} ${a.rango}: ${a.titulo}`)
  if (marca === 'BLOQUEA') bloquean.push(id)
}

const sobran = Object.keys(EXCEPCIONES).filter((id) => !avisos.has(id))
for (const id of sobran) console.log(`La excepción ${id} ya no aparece en este audit: bórrala de EXCEPCIONES_POR_PAQUETE.`)
if (bloquean.length) console.log(`Bloquean: ${bloquean.join(', ')}. Actualiza la dependencia o fija la transitiva con overrides.`)
process.exit(bloquean.length || sobran.length ? 1 : 0)
