import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AliadasPage } from './AliadasPage'
import { ALIADO, sesionDe } from '@/test/handlers'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { ClinicaRead } from '@/types'

const API = '*/api/v1'

const COMPLETO: ClinicaRead = {
  ...ALIADO,
  ciudad: 'Sabaneta',
  tipos: ['peluqueria', 'tienda'],
  tipo_nombre: 'Peluquería y spa, tienda veterinaria',
  a_domicilio: true,
  direccion: 'Calle 75 sur # 38a-17',
  barrio: 'Restrepo Naranjo',
  como_llegar: 'Primer piso',
  telefonos: [{ numero: '+576044949277', nota: 'Citas' }, { numero: '+573004074393', whatsapp: true }],
  horario: 'Lunes a sábado de 9:00 a. m. a 6:00 p. m.',
  en_portada: true,
  orden_portada: 3,
  logo_url: 'https://almacen.local/logo.png',
}

// Sección 12: esta pantalla se prueba con el perfil que la usa (docs/perfiles-y-permisos.md).
beforeEach(() =>
  server.use(
    sesionDe('administracion'),
    http.get(`${API}/aliadas/:id/convenios`, () => HttpResponse.json([])),
  ),
)

async function abrir(aliado: ClinicaRead) {
  server.use(http.get(`${API}/aliadas`, () => HttpResponse.json([aliado])))
  renderizar(<AliadasPage />, { ruta: '/panel/aliadas?clinica=cl1' })
  const ficha = await screen.findByRole('region', { name: 'Aliado abierto' })
  await within(ficha).findByRole('heading', { level: 2, name: 'Clínica Norte' })
  return ficha
}

describe('Aliados: la ficha', () => {
  it('dice todo lo que es: sus tipos, dónde atiende, cada teléfono y cómo sale en la portada', async () => {
    const ficha = await abrir(COMPLETO)
    expect(within(ficha).getByText('Peluquería y spa, tienda veterinaria')).toBeInTheDocument()
    expect(within(ficha).getByText('En su sede y a domicilio')).toBeInTheDocument()
    expect(within(ficha).getByText('Calle 75 sur # 38a-17, Restrepo Naranjo, Primer piso')).toBeInTheDocument()
    expect(within(ficha).getByText('604 494 9277').closest('dd')).toHaveTextContent('Citas')
    expect(within(ficha).getByText('300 407 4393').closest('dd')).toHaveTextContent('WhatsApp')
    expect(within(ficha).getByText('Lunes a sábado de 9:00 a. m. a 6:00 p. m.')).toBeInTheDocument()
    const bloque = within(ficha).getByRole('region', { name: 'En la portada' })
    expect(within(bloque).getByRole('img', { name: 'Logo de Clínica Norte' })).toBeInTheDocument()
    expect(within(bloque).getByText('3')).toBeInTheDocument()
  })

  it.each([
    [true, false, 'En su sede'],
    [false, true, 'A domicilio, sin sede'],
    [false, false, 'Sin sede abierta'],
  ])('con sede %s y a domicilio %s dice «%s»', async (tiene_sede, a_domicilio, dice) => {
    expect(within(await abrir({ ...ALIADO, tiene_sede, a_domicilio })).getByText(dice)).toBeInTheDocument()
  })

  it('un inactivo elegido para la portada dice que no sale mientras tanto', async () => {
    const ficha = await abrir({ ...COMPLETO, activa: false })
    expect(within(ficha).getByText('Está inactivo. Vuelve a salir en la portada cuando se active.')).toBeInTheDocument()
  })

  it('dice que no sale cuando no está en la portada', async () => {
    expect(within(await abrir(ALIADO)).getByText(/No sale en la portada/)).toBeInTheDocument()
  })

  it('quien no lleva la red no ve a los aliados: Atención solo emite remisiones', async () => {
    server.use(
      sesionDe('atencion_cliente'),
      http.get(`${API}/aliadas/remisiones/recuentos`, () => HttpResponse.json({ emitida: 0, utilizada: 0, anulada: 0, vencida: 0, todas: 0 })),
      http.get(`${API}/aliadas/remisiones`, () => HttpResponse.json([])),
    )
    renderizar(<AliadasPage />, { ruta: '/panel/aliadas?clinica=cl1' })
    await screen.findByRole('tab', { name: 'Remisiones' })
    expect(screen.queryByRole('tab', { name: 'Aliados y convenios' })).not.toBeInTheDocument()
  })

  it('al abrir uno del final de la lista, su ficha se trae a la vista', async () => {
    const traer = vi.fn()
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue({ top: -400 } as DOMRect)
    Element.prototype.scrollIntoView = traer
    await abrir(COMPLETO)
    expect(traer).toHaveBeenCalledWith({ block: 'start' })
    vi.restoreAllMocks()
  })

  it('la lista dice la ciudad y qué es cada uno', async () => {
    const user = userEvent.setup()
    await abrir(COMPLETO)
    const fila = within(screen.getByRole('list', { name: 'Aliados' })).getByRole('listitem')
    expect(fila).toHaveTextContent('Sabaneta')
    expect(fila).toHaveTextContent('Peluquería y spa, tienda veterinaria')
    await user.click(within(fila).getByRole('link', { name: 'Clínica Norte' }))
  })
})
