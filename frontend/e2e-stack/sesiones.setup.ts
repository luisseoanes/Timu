import { expect, test as preparar, type Page } from '@playwright/test'

import { ingresar, sesion, USUARIOS, type Perfil } from './sesiones'

// Guarda la sesión (cookies httpOnly) de cada perfil para que los recorridos empiecen ya
// autenticados. Atención ingresa por el formulario real; los demás, directamente por la API.
// Ingreso y renovación comparten un límite de 10 por minuto y por IP, y el formulario gasta dos (al
// abrir /login sin sesión, el cliente intenta renovar antes de ingresar): con los nueve perfiles son
// 2 + 8 = 10. Un ingreso que choca con el límite (otro perfil más, o una ejecución anterior en el
// mismo minuto) espera lo que diga `Retry-After` y reintenta, en vez de fallar (unidad 59).
const INTENTOS = 3

async function porLaApi(page: Page, perfil: Perfil) {
  const { email, clave } = USUARIOS[perfil]
  for (let intento = 1; ; intento++) {
    const respuesta = await page.request.post('/api/v1/auth/login', { form: { username: email, password: clave } })
    if (respuesta.status() !== 429 || intento === INTENTOS) {
      expect(respuesta.ok(), `ingreso de ${perfil}: ${respuesta.status()}`).toBeTruthy()
      return
    }
    const espera = Number(respuesta.headers()['retry-after'] ?? '60')
    await page.waitForTimeout((espera + 1) * 1000)
  }
}

for (const perfil of Object.keys(USUARIOS) as Perfil[]) {
  preparar(`ingresa como ${perfil}`, async ({ page }) => {
    // Hasta dos esperas de un minuto por el límite de ingresos.
    preparar.setTimeout(150_000)
    if (perfil === 'atencion') {
      await ingresar(page, perfil)
    } else {
      await porLaApi(page, perfil)
    }
    await page.context().storageState({ path: sesion(perfil) })
  })
}
