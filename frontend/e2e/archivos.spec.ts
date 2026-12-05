import { expect, test } from '@playwright/test'

import { obligacion } from '../src/test/obligacion'

// Unidad 63e-2 (decidido con el usuario el 2026-12-05): la foto que llega por WhatsApp se ve en
// línea, en miniatura y sin recortar. jsdom no aplica el CSS: el tamaño se mide aquí, con una foto
// mucho más grande que la miniatura.

const FAMILIA = {
  id: 'f1',
  titular_nombre: 'Ana Ruiz',
  tipo_documento: 'CC',
  documento: '1020304050',
  email: null,
  telefono: '573001112233',
  ciudad: 'Bogotá',
  barrio: 'Chapinero',
  direccion: null,
  latitud: null,
  longitud: null,
  geo_precision: null,
  origen: 'manual',
  estado: 'activa',
  notas: null,
  dada_de_baja_en: null,
  motivo_baja: null,
  usuario_portal_id: null,
  mascotas: [],
}

const FOTO = '/almacenamiento-de-prueba/foto.svg'

const MENSAJE = {
  id: 'm1',
  familia_id: 'f1',
  canal: 'whatsapp',
  direccion: 'entrante',
  destino: '+573001112233',
  plantilla: null,
  contenido: 'Mira cómo tiene la pata',
  estado: 'recibido',
  intentos: 0,
  error: null,
  masivo: false,
  enviado_en: null,
  entregado_en: null,
  leido_en: null,
  created_at: '2026-12-04T15:32:00Z',
  archivo_tipo: 'image/jpeg',
  archivo_url: FOTO,
}

test('la foto de un mensaje se ve en miniatura en la ficha de la familia', obligacion('6.19-08', 'los archivos de la conversación'), async ({ page }) => {
  // El último handler registrado gana: primero el comodín, luego lo de la prueba.
  await page.route('**/api/v1/**', (r) => r.fulfill({ json: [] }))
  await page.route('**/api/v1/auth/me', (r) =>
    r.fulfill({ json: { id: 'u1', email: 'atencion@timu.co', nombre: 'Mariana Ortiz', rol: 'atencion_cliente', activo: true } }),
  )
  await page.route('**/api/v1/familias/f1', (r) => r.fulfill({ json: FAMILIA }))
  await page.route('**/api/v1/familias/f1/linea', (r) => r.fulfill({ json: { familia_id: 'f1', planes: [], estaciones: [] } }))
  await page.route('**/api/v1/cartera/familias/f1/estado-cuenta', (r) =>
    r.fulfill({ status: 404, json: { detail: 'La familia no tiene contrato' } }),
  )
  await page.route((url) => url.pathname === '/api/v1/familias', (r) =>
    r.fulfill({ json: { items: [FAMILIA], total: 1, limit: 25, offset: 0 } }),
  )
  await page.route((url) => url.pathname === '/api/v1/comunicaciones/mensajes', (r) =>
    r.fulfill({ json: { items: [MENSAJE], total: 1, limit: 20, offset: 0 } }),
  )
  // Una foto apaisada de 1200 × 900, la de un celular reducida.
  await page.route(`**${FOTO}`, (r) =>
    r.fulfill({
      contentType: 'image/svg+xml',
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="900"><rect width="1200" height="900" fill="#888"/></svg>',
    }),
  )
  await page.goto('/panel/familias/f1')
  await page.getByRole('tab', { name: 'Comunicaciones' }).click()

  const foto = page.getByRole('img', { name: 'Foto del mensaje' })
  await expect(foto).toBeVisible()
  await expect.poll(() => foto.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1200)
  const caja = (await foto.boundingBox())!
  // Hasta 240 px de ancho, sin recortar: conserva la proporción 4:3.
  expect(caja.width).toBeLessThanOrEqual(240)
  expect(Math.round((caja.width / caja.height) * 100) / 100).toBeCloseTo(4 / 3, 1)
  await expect(page.getByRole('link', { name: 'Foto del mensaje' })).toHaveAttribute('target', '_blank')
  await expect(page.getByText('Mira cómo tiene la pata')).toBeVisible()
})

// Los cuatro fallos que enseñaron las capturas del 2026-12-05 contra el stack: el audio, aplastado
// en una burbuja que se ajusta a su contenido; la foto, que al cargar empujaba la conversación; el
// título de la conversación, que `scrollIntoView` sacaba de la vista al desplazar también la ventana;
// y, a 390, la foto al lado de su texto en la tabla apilada de la familia.

const TEXTO = (n: number, direccion: string) => ({
  ...MENSAJE,
  id: `t${n}`,
  direccion,
  contenido: `Mensaje de texto número ${n}, para que la conversación no quepa sin desplazarse.`,
  archivo_tipo: null,
  archivo_url: null,
  created_at: `2026-12-0${1 + (n % 3)}T1${n % 10}:00:00Z`,
})
const AUDIO = { ...MENSAJE, id: 'a1', contenido: '[audio]', archivo_tipo: 'audio/ogg', archivo_url: '/almacenamiento-de-prueba/audio.ogg', created_at: '2026-12-04T15:30:00Z' }
// Como la da la API: el más nuevo primero. La conversación la invierte, y el mensaje desde el que se
// abre, el más nuevo, queda al final.
const CONVERSACION = [MENSAJE, AUDIO, ...Array.from({ length: 8 }, (_, n) => TEXTO(7 - n, n % 2 ? 'entrante' : 'saliente'))]

async function conSesion(page: import('@playwright/test').Page, rol: string, mensajes: unknown[]) {
  await page.route('**/api/v1/**', (r) => r.fulfill({ json: [] }))
  await page.route('**/api/v1/auth/me', (r) =>
    r.fulfill({ json: { id: 'u1', email: `${rol}@timu.co`, nombre: 'Valentina Ríos', rol, activo: true } }),
  )
  await page.route((url) => url.pathname === '/api/v1/comunicaciones/mensajes', (r) =>
    r.fulfill({ json: { items: mensajes, total: mensajes.length, limit: 200, offset: 0 } }),
  )
  // La foto llega tarde, como desde el almacenamiento: la conversación ya se desplazó.
  await page.route(`**${FOTO}`, async (r) => {
    await new Promise((listo) => setTimeout(listo, 700))
    await r.fulfill({
      contentType: 'image/svg+xml',
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="900"><rect width="1200" height="900" fill="#888"/></svg>',
    })
  })
  await page.route('**/almacenamiento-de-prueba/audio.ogg', (r) => r.fulfill({ status: 404, body: '' }))
}

test('la conversación de la traza abre con su título a la vista, la foto entera y el audio con su ancho', obligacion('6.19-08', 'los archivos de la conversación'), async ({ page }) => {
  await conSesion(page, 'comercial', CONVERSACION)
  await page.goto('/panel/mensajes')
  await page.getByRole('button', { name: /Mira cómo tiene la pata/ }).click()
  const dialogo = page.getByRole('dialog')
  const foto = dialogo.getByRole('img', { name: 'Foto del mensaje' })
  await expect.poll(() => foto.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1200)
  // La foto, la del mensaje desde el que se abrió, entera dentro de la lista.
  const lista = (await dialogo.getByRole('list', { name: /Mensajes con/ }).boundingBox())!
  const caja = (await foto.boundingBox())!
  expect(caja.y).toBeGreaterThanOrEqual(lista.y)
  expect(caja.y + caja.height).toBeLessThanOrEqual(lista.y + lista.height + 1)
  await expect(dialogo.getByRole('heading', { name: /Conversación con/ })).toBeInViewport()
  const audio = (await dialogo.locator('audio').boundingBox())!
  expect(audio.width).toBeGreaterThanOrEqual(240)
})

test.describe('a 390 px', () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test('en la ficha de la familia la foto va encima de su texto', async ({ page }) => {
    await conSesion(page, 'atencion_cliente', [MENSAJE])
    await page.route('**/api/v1/familias/f1', (r) => r.fulfill({ json: FAMILIA }))
    await page.route('**/api/v1/familias/f1/linea', (r) => r.fulfill({ json: { familia_id: 'f1', planes: [], estaciones: [] } }))
    await page.route('**/api/v1/cartera/familias/f1/estado-cuenta', (r) =>
      r.fulfill({ status: 404, json: { detail: 'La familia no tiene contrato' } }),
    )
    await page.route((url) => url.pathname === '/api/v1/familias', (r) =>
      r.fulfill({ json: { items: [FAMILIA], total: 1, limit: 25, offset: 0 } }),
    )
    await page.goto('/panel/familias/f1')
    await page.getByRole('tab', { name: 'Comunicaciones' }).click()
    const foto = page.getByRole('img', { name: 'Foto del mensaje' })
    await expect.poll(() => foto.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1200)
    // El nodo de texto en sí: el elemento que lo contiene puede contener también la foto.
    const [fondoFoto, arribaTexto] = await page.locator('td[data-etiqueta="Mensaje"]').first().evaluate((td) => {
      const img = td.querySelector('img')!
      const recorrido = document.createTreeWalker(td, NodeFilter.SHOW_TEXT)
      let nodo = recorrido.nextNode()
      while (nodo && !nodo.textContent?.includes('Mira cómo tiene la pata')) nodo = recorrido.nextNode()
      const rango = document.createRange()
      rango.selectNodeContents(nodo!)
      return [img.getBoundingClientRect().bottom, rango.getBoundingClientRect().top]
    })
    expect(arribaTexto).toBeGreaterThanOrEqual(fondoFoto - 1)
  })
})
