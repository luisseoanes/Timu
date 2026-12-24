import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it } from 'vitest'

import { AliadasPage } from './AliadasPage'
import { ALIADO, CONVENIO, sesionDe } from '@/test/handlers'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { ClinicaRead, ConvenioRead } from '@/types'

const API = '*/api/v1'

/** Corregir y terminar un convenio (docs/portada-publica.md, parte 5 del editor de aliados). */
describe('los convenios de un aliado', () => {
  let aliado: ClinicaRead
  let convenios: ConvenioRead[]

  beforeEach(() => {
    aliado = ALIADO
    convenios = [CONVENIO]
    server.use(
      sesionDe('administracion'),
      http.get(`${API}/planes`, () => HttpResponse.json([{ id: 'p1', nombre: 'Colita Feliz' }])),
      http.get(`${API}/aliadas`, () => HttpResponse.json([aliado])),
      http.get(`${API}/aliadas/:id/convenios`, () => HttpResponse.json(convenios)),
    )
  })

  async function abrir() {
    const user = userEvent.setup()
    renderizar(<AliadasPage />, { ruta: '/panel/aliadas?pestana=clinicas&clinica=cl1' })
    const seccion = (await screen.findByRole('heading', { name: 'Convenios' })).closest('section')!
    return { user, seccion }
  }

  async function elegir(user: ReturnType<typeof userEvent.setup>, beneficio: string, accion: string) {
    await user.click(await screen.findByRole('button', { name: `Más acciones con el convenio de ${beneficio}` }))
    await user.click(await screen.findByRole('menuitem', { name: accion }))
    return screen.findByRole('dialog')
  }

  it('dice cuáles sirven, desde cuándo, y pliega los que ya no valen', async () => {
    convenios = [
      { ...CONVENIO, id: 'a', beneficio: 'Vencido', vigente_hasta: '2026-01-31', estado: 'vencido' },
      { ...CONVENIO, id: 'b', beneficio: 'Futuro', vigente_desde: '2099-02-01', estado: 'futuro' },
      { ...CONVENIO, id: 'c', beneficio: 'Terminado', vigente_hasta: '2026-02-28', estado: 'terminado' },
      { ...CONVENIO, id: 'd', beneficio: 'Con fin', vigente_hasta: '2099-12-31', plan_id: 'p1', tarifa: null },
      { ...CONVENIO, id: 'e', beneficio: 'Nunca empezó', vigente_desde: '2026-02-01', vigente_hasta: null, estado: 'terminado' },
    ]
    const { user, seccion } = await abrir()
    const fila = async (nombre: string) => (await within(seccion).findByText(nombre)).closest('tr')!
    // Primero los que sirven hoy.
    expect((await within(seccion).findAllByRole('table'))[0]).toHaveTextContent(/Con fin.*Futuro/)
    expect(await fila('Con fin')).toHaveTextContent('Colita Feliz')
    expect(await fila('Con fin')).toHaveTextContent(/1 ene( 2026)? a 31 dic 2099/)
    expect(await fila('Futuro')).toHaveTextContent('Empieza el 1 feb 2099')
    await user.click(within(seccion).getByText('Ya no valen (3)'))
    expect(await fila('Vencido')).toHaveTextContent(/Venció el 31 ene/)
    expect(await fila('Terminado')).toHaveTextContent(/Terminó el 28 feb/)
    expect(await fila('Nunca empezó')).toHaveTextContent('Terminado antes de empezar')
    // Uno vencido se puede corregir (la fecha estaba mal), y uno terminado no se toca.
    expect(within(seccion).queryByRole('button', { name: /con el convenio de Terminado/ })).not.toBeInTheDocument()
    await user.click(within(seccion).getByRole('button', { name: /con el convenio de Vencido/ }))
    expect((await screen.findAllByRole('menuitem')).map((m) => m.textContent)).toEqual(['Corregir'])
  })

  it('si ninguno sirve, lo dice, aunque tenga de los que ya no valen', async () => {
    convenios = [{ ...CONVENIO, vigente_hasta: '2026-01-31', estado: 'vencido' }]
    const { seccion } = await abrir()
    expect(await within(seccion).findByText('Ningún convenio vigente: no se le puede remitir hasta registrar uno.')).toBeInTheDocument()
    expect(within(seccion).getByText('Ya no valen (1)')).toBeInTheDocument()
  })

  it('si el siguiente ya está registrado, no pide registrar otro, y a uno inactivo tampoco', async () => {
    convenios = [{ ...CONVENIO, vigente_desde: '2099-02-01', estado: 'futuro' }]
    const vista = renderizar(<AliadasPage />, { ruta: '/panel/aliadas?pestana=clinicas&clinica=cl1' })
    expect(await screen.findByText('Ningún convenio vigente: no se le puede remitir hasta que empiece el siguiente.')).toBeInTheDocument()
    vista.unmount()
    aliado = { ...ALIADO, activa: false }
    await abrir()
    expect(await screen.findByText('Ningún convenio vigente.')).toBeInTheDocument()
  })

  it('con dos del mismo beneficio, dice de cuál habla', async () => {
    convenios = [CONVENIO, { ...CONVENIO, id: 'cv2', plan_id: 'p1', vigente_desde: '2099-02-01', estado: 'futuro' }]
    const { user } = await abrir()
    const modal = await elegir(user, 'Radiografía (Colita Feliz, empieza el 1 feb 2099)', 'Terminar')
    expect(modal).toHaveAccessibleName('Terminar el convenio de Radiografía (Colita Feliz, empieza el 1 feb 2099)')
    expect(modal).toHaveAccessibleDescription('No llegará a servir para remitir. No se puede deshacer.')
  })

  it('si otra persona lo terminó antes, la ventana sigue hablando del mismo y no dice que es el único', async () => {
    const DEL_PLAN: ConvenioRead = { ...CONVENIO, id: 'cv2', plan_id: 'p1' }
    convenios = [CONVENIO, DEL_PLAN]
    server.use(
      http.post(`${API}/aliadas/cl1/convenios/cv1/terminacion`, () => {
        convenios = [{ ...CONVENIO, vigente_hasta: '2026-12-24', estado: 'terminado' }, DEL_PLAN]
        return HttpResponse.json({ detail: 'Ese convenio ya terminó' }, { status: 422 })
      }),
    )
    const { user, seccion } = await abrir()
    await user.click(await screen.findByRole('button', { name: /convenio de Radiografía \(Todos los planes/ }))
    await user.click(await screen.findByRole('menuitem', { name: 'Terminar' }))
    const modal = await screen.findByRole('dialog', { name: /^Terminar el convenio de Radiografía \(Todos los planes, desde el/ })
    await user.click(within(modal).getByRole('button', { name: 'Terminar convenio' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Ese convenio ya terminó')
    // La lista de detrás ya lo enseña terminado.
    await waitFor(() => expect(seccion).toHaveTextContent('Ya no valen (1)'))
    expect(modal).toHaveAccessibleName(/^Terminar el convenio de Radiografía \(Todos los planes, desde el/)
    expect(modal).not.toHaveTextContent('Es el único vigente')
  })

  it('en la tabla, un plan que ya no se vende no se queda cargando', async () => {
    convenios = [{ ...CONVENIO, plan_id: 'viejo' }]
    await abrir()
    expect(await screen.findByText('Un plan que ya no se vende')).toBeInTheDocument()
  })

  it('corrige solo lo que cambia, y dice que lo ya remitido no cambia', async () => {
    convenios = [{ ...CONVENIO, con_remisiones: true }]
    let enviado: unknown = null
    server.use(
      http.patch(`${API}/aliadas/cl1/convenios/cv1`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json(convenios[0])
      }),
    )
    const { user } = await abrir()
    const modal = await elegir(user, 'Radiografía', 'Corregir')
    expect(modal).toHaveAccessibleName('Corregir el convenio de Radiografía')
    expect(modal).toHaveAccessibleDescription('Las remisiones ya emitidas conservan la cobertura con que salieron.')
    expect(within(modal).getByLabelText('Tarifa acordada (COP, opcional)')).toHaveValue(120000)
    expect(within(modal).getByLabelText('Tarifa acordada (COP, opcional)')).toHaveAccessibleDescription('Solo informativa. No limita lo que cobra la clínica.')
    expect(within(modal).getByLabelText('Cobertura (%)')).toHaveAccessibleDescription('En una consulta no se usa, manda el plan de la familia.')
    await user.clear(within(modal).getByLabelText('Tarifa acordada (COP, opcional)'))
    await user.selectOptions(within(modal).getByLabelText('Plan'), 'Colita Feliz')
    await user.type(within(modal).getByLabelText('Vigente hasta (opcional)'), '2099-12-31')
    await user.click(within(modal).getByRole('button', { name: 'Guardar convenio' }))
    await waitFor(() => expect(enviado).toEqual({ tarifa: null, plan_id: 'p1', vigente_hasta: '2099-12-31' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('sin cambios no guarda nada, y un plan que ya no está en la lista se conserva', async () => {
    convenios = [{ ...CONVENIO, plan_id: 'viejo' }]
    const { user } = await abrir()
    const modal = await elegir(user, 'Radiografía', 'Corregir')
    // Sin remisiones no habla de ellas.
    expect(modal).not.toHaveTextContent('ya emitidas')
    expect(within(modal).getByLabelText('Plan')).toHaveDisplayValue('Un plan que ya no se vende')
    // Cualquier petición sin simular haría fallar la prueba.
    await user.click(within(modal).getByRole('button', { name: 'Guardar convenio' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('si se repite, lo dice y no cierra', async () => {
    server.use(
      http.patch(`${API}/aliadas/cl1/convenios/cv1`, () =>
        HttpResponse.json({ detail: 'Ya hay un convenio de Ecografía para todos los planes en esas fechas' }, { status: 409 }),
      ),
    )
    const { user } = await abrir()
    const modal = await elegir(user, 'Radiografía', 'Corregir')
    await user.clear(within(modal).getByLabelText('Beneficio'))
    await user.type(within(modal).getByLabelText('Beneficio'), 'Ecografía')
    await user.click(within(modal).getByRole('button', { name: 'Guardar convenio' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Ya hay un convenio de Ecografía para todos los planes en esas fechas')
  })

  it('termina en rojo, y avisa si era el único que servía', async () => {
    let terminado = false
    server.use(
      http.post(`${API}/aliadas/cl1/convenios/cv1/terminacion`, () => {
        if (!terminado) {
          terminado = true
          return new HttpResponse(null, { status: 503 })
        }
        convenios = [{ ...CONVENIO, vigente_hasta: '2026-12-24', estado: 'terminado' }]
        return HttpResponse.json(convenios[0])
      }),
    )
    const { user, seccion } = await abrir()
    const modal = await elegir(user, 'Radiografía', 'Terminar')
    expect(modal).toHaveAccessibleName('Terminar el convenio de Radiografía')
    expect(modal).toHaveAccessibleDescription(
      'Deja de servir desde ahora para remitir. Las remisiones ya emitidas siguen valiendo. No se puede deshacer. Es el único vigente, así que no se le podrá remitir hasta registrar otro.',
    )
    const confirmar = within(modal).getByRole('button', { name: 'Terminar convenio' })
    expect(confirmar).toHaveClass('btn-peligro')
    await user.click(confirmar)
    expect(await within(modal).findByRole('alert')).toHaveTextContent('No fue posible terminarlo. Intenta de nuevo.')
    expect(confirmar).toHaveFocus()
    await user.click(confirmar)
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(await within(seccion).findByText('Ya no valen (1)')).toBeInTheDocument()
  })

  it.each([
    ['hay otro vigente', { id: 'cv2', beneficio: 'Ecografía' }, {}, null],
    ['el aliado está inactivo', null, { activa: false }, null],
    ['no recibe remisiones', null, { recibe_remisiones: false }, null],
    ['el siguiente ya está registrado', { id: 'cv2', beneficio: 'Ecografía', vigente_desde: '2099-01-01', estado: 'futuro' as const }, {}, 'hasta que empiece el siguiente.'],
  ])('al terminar, no pide registrar otro si %s', async (_, otro, suyo, dice) => {
    aliado = { ...ALIADO, ...suyo }
    convenios = [CONVENIO, ...(otro ? [{ ...CONVENIO, ...otro }] : [])]
    const { user } = await abrir()
    const modal = await elegir(user, 'Radiografía', 'Terminar')
    expect(modal).not.toHaveTextContent('hasta registrar otro')
    if (dice) expect(modal).toHaveTextContent(`Es el único vigente, así que no se le podrá remitir ${dice}`)
    else expect(modal).not.toHaveTextContent('Es el único vigente')
    await user.click(within(modal).getByRole('button', { name: 'Mantenerlo' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('crea uno sin tarifa y con fin', async () => {
    let enviado: unknown = null
    server.use(
      http.post(`${API}/aliadas/cl1/convenios`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json(CONVENIO, { status: 201 })
      }),
    )
    const { user } = await abrir()
    await user.click(screen.getByRole('button', { name: /nuevo convenio/i }))
    const modal = await screen.findByRole('dialog', { name: 'Convenio con Clínica Norte' })
    await user.type(within(modal).getByLabelText('Beneficio'), 'Ecografía')
    const desde = within(modal).getByLabelText('Vigente desde')
    await user.clear(desde)
    await user.type(desde, '2026-12-01')
    await user.type(within(modal).getByLabelText('Vigente hasta (opcional)'), '2027-12-01')
    await user.click(within(modal).getByRole('button', { name: 'Guardar convenio' }))
    await waitFor(() => expect(enviado).toEqual({ beneficio: 'Ecografía', cobertura_pct: 100, vigente_desde: '2026-12-01', vigente_hasta: '2027-12-01' }))
  })

  it('a quien no recibe remisiones no se le ofrece un convenio, y de uno inactivo se corrigen los suyos', async () => {
    aliado = { ...ALIADO, recibe_remisiones: false }
    const { unmount } = renderizar(<AliadasPage />, { ruta: '/panel/aliadas?pestana=clinicas&clinica=cl1' })
    await screen.findByRole('button', { name: 'Editar' })
    expect(screen.queryByRole('button', { name: /nuevo convenio/i })).not.toBeInTheDocument()
    unmount()
    aliado = { ...ALIADO, activa: false }
    await abrir()
    expect(screen.getByRole('button', { name: /nuevo convenio/i })).toBeDisabled()
    expect(await screen.findByRole('button', { name: 'Más acciones con el convenio de Radiografía' })).toBeEnabled()
  })
})
