import { expect, test, type Page } from '@playwright/test'

// Unidad 59 (12-09): la franja de cifras del Inicio llena su rejilla sin celdas vacías. Pensada
// para dos o tres, Atención tiene una y el tablero de Administración cuatro; antes la rejilla dejaba
// gris lo que sobraba. jsdom no aplica el CSS: se mide aquí.

const INDICADORES = {
  periodo: { desde: '2026-10-01', hasta: '2026-10-24', ciudad: null },
  indicadores: {
    recaudo: 15300000,
    facturado: 18000000,
    recaudo_del_facturado: 0.85,
    mora: { contratos_en_mora: 21, saldo_vencido: 1890000, porcentaje: 0.062 },
    cumplimiento_rutas: { paradas_planeadas: 120, paradas_completadas: 111, cumplimiento: 0.925, puntualidad: 0.8 },
    servicios_por_tipo: { consulta_domiciliaria: 40, vacunacion: 25 },
    satisfaccion: { enviadas: 60, respondidas: 42, promedio: 4.6, tasa_respuesta: 0.7 },
  },
}

async function abrirInicio(page: Page, rol: string, ruta = '/panel') {
  // El último handler registrado gana: primero el comodín, luego lo de la prueba.
  await page.route('**/api/v1/**', (r) => r.fulfill({ json: [] }))
  // Los listados paginados de la línea del día, vacíos.
  for (const listado of ['tareas', 'cartera/contratos', 'servicios', 'preventivos']) {
    await page.route((url) => url.pathname === `/api/v1/${listado}`, (r) => r.fulfill({ json: { items: [], total: 0, limit: 1, offset: 0 } }))
  }
  await page.route('**/api/v1/auth/me', (r) =>
    r.fulfill({ json: { id: 'u1', email: 'laura@timu.co', nombre: 'Laura Gómez', rol, perfiles: [rol], activo: true } }),
  )
  await page.route('**/api/v1/dashboard/indicadores**', (r) => r.fulfill({ json: INDICADORES }))
  await page.route('**/api/v1/dashboard/evolucion**', (r) =>
    r.fulfill({ json: { anterior: { periodo: INDICADORES.periodo, indicadores: INDICADORES.indicadores }, meses: [] } }),
  )
  await page.route('**/api/v1/preventivos/bandeja/recuentos', (r) =>
    r.fulfill({ json: { por_autorizar: 0, por_agendar: 0, agendados: 0, todos: 0 } }),
  )
  await page.goto(ruta)
  const franja = page.getByRole('list', { name: 'Cifras del período' })
  await expect(franja).toBeVisible()
  return franja
}

/** Las cajas de la franja y de cada cifra. */
async function medidas(franja: ReturnType<Page['getByRole']>) {
  return franja.evaluate((ul) => ({
    ancho: ul.getBoundingClientRect().width,
    cifras: [...ul.children].map((li) => {
      const r = li.getBoundingClientRect()
      return { arriba: Math.round(r.top), ancho: r.width }
    }),
  }))
}

test('la única cifra de Atención ocupa la fila entera', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  const { ancho, cifras } = await medidas(await abrirInicio(page, 'atencion_cliente'))
  expect(cifras).toHaveLength(1)
  expect(cifras[0].ancho).toBeGreaterThan(ancho - 2)
})

for (const [nombre, viewport, filas] of [
  ['en el escritorio ancho, en una fila', { width: 1440, height: 900 }, 1],
  ['en el celular, dos por fila', { width: 390, height: 844 }, 2],
] as const) {
  test(`las cuatro cifras del tablero de Administración, ${nombre}`, async ({ page }) => {
    await page.setViewportSize(viewport)
    const { ancho, cifras } = await medidas(await abrirInicio(page, 'administracion', '/panel?perfil=tablero'))
    expect(cifras).toHaveLength(4)
    expect(new Set(cifras.map((c) => c.arriba)).size).toBe(filas)
    // Cada fila se llena: las cifras de una fila suman el ancho de la franja.
    const porFila = 4 / filas
    expect(cifras.slice(0, porFila).reduce((s, c) => s + c.ancho, 0)).toBeGreaterThan(ancho - porFila * 2)
  })
}
