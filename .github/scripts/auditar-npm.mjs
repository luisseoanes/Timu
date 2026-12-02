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
const EXCEPCIONES_POR_PAQUETE = {
  'timu-frontend': {},
  'timu-release': {
    // 2026-12-01. El tar corregido (8.0.0) existe, pero este va empaquetado dentro de npm
    // (inBundle), que trae @semantic-release/npm: overrides no lo alcanza (comprobado), ningun npm
    // publicado trae tar 8 (hasta 12.2.3 llevan 7.5.22) y npm 11.19.0, con un tar anterior, suma
    // diez avisos altos. Ademas ese plugin no esta en release.config.js: no se carga.
    // Sale de aqui en cuanto npm publique una version con tar 8: el script falla si sobra.
    'GHSA-25mm-r35j-6hgm': 'tar en el npm de @semantic-release/npm: ningún npm trae la versión corregida',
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
