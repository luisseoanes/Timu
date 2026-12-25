import { expect, test } from '@playwright/test'

// Los beneficios de un plan en el celular (revisor de diseño de la unidad 13, parte 3): con la carencia, la
// tercera columna se salía por la derecha sin que nada lo dijera. jsdom no aplica el CSS: se mide aquí.

const ADMIN = {
  id: '00000000-0000-0000-0000-000000000001',
  email: 'admin@timu.co',
  nombre: 'Administrador TIMU',
  rol: 'admin',
  perfiles: ['admin'],
  activo: true,
}
const beneficio = (n: number, nombre: string, extra = {}) => ({
  id: `b${n}`, beneficio_codigo: `b${n}`, nombre, cupo: 2, periodo_cupo: 'mensual', cobertura_pct: 40, copago: '0.00', tope_episodio: null, carencia_dias: 90, detalle: null, ...extra,
})
const PLAN = {
  id: 'p1', codigo: 'mi_amigo_fiel', nombre: 'Mi Amigo Fiel', descripcion: null, activo: true, color: 'verde', especies: [], ciudades: ['Medellín'],
  carencia: null, exclusiones: null, terminos_url: null, adicionales: [], tarifas_periodicidad: [],
  tarifas: [1, 2, 3, 4].map((peludos) => ({ peludos, valor: '69000.00' })),
  beneficios: [beneficio(1, 'Atención en clínica aliada', { tope_episodio: '800000.00' }), beneficio(2, 'Orientación veterinaria virtual', { cupo: null, periodo_cupo: 'anual', carencia_dias: 1 })],
}

test.use({ viewport: { width: 390, height: 844 } })

test('los beneficios de un plan con carencia caben en el celular', async ({ page }) => {
  await page.route('**/api/v1/**', (ruta) => ruta.fulfill({ json: [] }))
  await page.route('**/api/v1/auth/me', (ruta) => ruta.fulfill({ json: ADMIN }))
  await page.route('**/api/v1/planes?**', (ruta) => ruta.fulfill({ json: [PLAN] }))
  await page.goto('/panel/admin?pestana=planes&plan=p1')
  const tabla = page.locator('.scroll-x', { has: page.getByRole('table') })
  await expect(tabla.getByText('40 % · hasta $ 800.000 por episodio · desde los 90 días')).toBeVisible()
  expect(await tabla.evaluate((e) => e.scrollWidth - e.clientWidth)).toBe(0)
  const borde = await tabla.evaluate((e) => e.getBoundingClientRect().right)
  for (const celda of await tabla.getByRole('cell').all()) {
    expect(await celda.evaluate((e) => e.getBoundingClientRect().right)).toBeLessThanOrEqual(borde)
  }
})
