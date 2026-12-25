import { expect, type APIRequestContext, type Page } from '@playwright/test'

/**
 * Usuarios de `scripts.datos_demo` y dónde queda guardada la sesión de cada uno.
 *
 * Se ingresa una sola vez por perfil (sesiones.setup.ts) y los recorridos reutilizan la
 * sesión: el backend limita los ingresos por minuto (RATE_LIMIT_LOGIN_POR_MINUTO) y una
 * suite que ingresa en cada prueba acaba rechazada por su propio límite.
 */
export const USUARIOS = {
  // Un usuario por perfil del equipo (Sección 12, docs/perfiles-y-permisos.md): cada pantalla se
  // recorre con el perfil que la usa. Atención al Afiliado ingresa por el formulario real.
  atencion: { email: 'atencion@timu.co', clave: 'demo12345' },
  admin: { email: 'admin@timu.co', clave: 'cambiar123' },
  gerencia: { email: 'gerencia@timu.co', clave: 'demo12345' },
  comercial: { email: 'comercial@timu.co', clave: 'demo12345' },
  administracion: { email: 'administracion@timu.co', clave: 'demo12345' },
  medico: { email: 'medico@timu.co', clave: 'demo12345' },
  auxiliar: { email: 'auxiliar@timu.co', clave: 'demo12345' },
  familia: { email: 'ana@example.com', clave: 'demo12345' },
  aliada: { email: 'aliada@timu.co', clave: 'demo12345' },
} as const

export type Perfil = keyof typeof USUARIOS

export const sesion = (perfil: Perfil) => `playwright/.auth/${perfil}.json`

export async function ingresar(page: Page, perfil: Perfil) {
  const { email, clave } = USUARIOS[perfil]
  await page.goto('/login')
  await page.getByLabel('Correo').fill(email)
  await page.getByLabel('Contraseña', { exact: true }).fill(clave)
  await page.getByRole('button', { name: 'Ingresar' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}

/**
 * Un recorrido que solo lee, repetido una vez si la API le respondió 429. El cupo es de 120 peticiones
 * por minuto de reloj y por usuario, y en el CI todos los recorridos de un perfil caben en el mismo minuto.
 * Cualquier otro fallo falla a la primera.
 */
export async function conCupo(page: Page, recorrido: () => Promise<void>) {
  let espera = 0
  page.on('response', (r) => {
    if (r.status() === 429) espera = Number(r.headers()['retry-after'] ?? 60)
  })
  // Sin un tope propio, el paso que espera lo que no llegó agota el tiempo de la prueba entera.
  page.setDefaultTimeout(8_000)
  try {
    await recorrido()
  } catch (error) {
    if (!espera) throw error
    await new Promise((listo) => setTimeout(listo, (espera + 1) * 1000))
    await recorrido()
  }
}

/** Lee de la API con una sesión, sin navegador. Con el cupo gastado (429) espera a que se renueve, como `conCupo`. */
export async function leer<T>(pide: APIRequestContext, ruta: string, params: Record<string, string>): Promise<T> {
  let respuesta = await pide.get(`/api/v1${ruta}`, { params })
  if (respuesta.status() === 429) {
    const espera = Number(respuesta.headers()['retry-after'] ?? 60)
    await new Promise((listo) => setTimeout(listo, (espera + 1) * 1000))
    respuesta = await pide.get(`/api/v1${ruta}`, { params })
  }
  expect(respuesta.ok(), `GET ${ruta} respondió ${respuesta.status()}`).toBeTruthy()
  return (await respuesta.json()) as T
}
