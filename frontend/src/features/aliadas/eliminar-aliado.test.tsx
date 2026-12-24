import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it } from 'vitest'

import { AliadasPage } from './AliadasPage'
import { ALIADO, sesionDe } from '@/test/handlers'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { AntesDeEliminar, ClinicaRead } from '@/types'

const API = '*/api/v1'
const NADA: AntesDeEliminar = { por_usar: 0, por_reportar: 0, usuarios: 0, dias_para_reportar: 7 }

/** Eliminar un aliado (docs/portada-publica.md, parte 4 del editor): la ventana dice antes qué va a pasar. */
describe('eliminar un aliado', () => {
  let red: ClinicaRead[]
  let antes: AntesDeEliminar

  beforeEach(() => {
    red = [{ ...ALIADO, en_portada: true }, { ...ALIADO, id: 'cl2', nombre: 'Berny' }]
    antes = NADA
    server.use(
      sesionDe('administracion'),
      http.get(`${API}/aliadas`, () => HttpResponse.json(red)),
      http.get(`${API}/aliadas/:id/convenios`, () => HttpResponse.json([])),
      http.get(`${API}/aliadas/cl1/eliminacion`, () => HttpResponse.json(antes)),
    )
  })

  async function abrir() {
    const user = userEvent.setup()
    renderizar(<AliadasPage />, { ruta: '/panel/aliadas?pestana=clinicas&clinica=cl1' })
    await user.click(await screen.findByRole('button', { name: 'Más acciones con Clínica Norte' }))
    const opcion = await screen.findByRole('menuitem', { name: 'Eliminar' })
    expect(opcion).toHaveClass('menu-item-peligro')
    await user.click(opcion)
    return { user, modal: await screen.findByRole('dialog', { name: 'Eliminar Clínica Norte' }) }
  }

  it('dice lo que va a pasar, lo elimina y vuelve a la lista', async () => {
    let eliminado = false
    antes = { ...NADA, usuarios: 1 }
    server.use(
      http.post(`${API}/aliadas/cl1/eliminacion`, () => {
        eliminado = true
        red = red.slice(1)
        return HttpResponse.json({ usuarios_cerrados: 1 })
      }),
    )
    const { user, modal } = await abrir()
    expect(await within(modal).findByText(/Sale de todas las listas y de la portada\./)).toHaveTextContent(
      'Sale de todas las listas y de la portada. Sus remisiones y su liquidación se conservan. No se puede deshacer.',
    )
    expect(modal).toHaveTextContent('1 persona deja de poder entrar.')
    expect(modal).toHaveTextContent('Si es por un tiempo, desactívalo, y lo puedes volver a activar.')
    const confirmar = within(modal).getByRole('button', { name: 'Eliminar aliado' })
    expect(confirmar).toHaveClass('btn-peligro')
    await user.click(confirmar)
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(eliminado).toBe(true)
    // La ficha se cierra, el foco no se pierde y la lista ya no lo tiene.
    const aviso = await screen.findByRole('status')
    expect(aviso).toHaveTextContent('Se eliminó Clínica Norte.')
    expect(aviso).toHaveFocus()
    expect(screen.getByText(/Abre un aliado para ver sus datos/)).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('link', { name: 'Clínica Norte' })).not.toBeInTheDocument())
    // Al abrir otro, el aviso ya pasó.
    await user.click(screen.getByRole('link', { name: 'Berny' }))
    expect(screen.queryByText('Se eliminó Clínica Norte.')).not.toBeInTheDocument()
  })

  it('no habla de la portada, ni de nadie que entre, ni de desactivar si no viene al caso', async () => {
    red = [{ ...ALIADO, activa: false, en_portada: true }]
    const { user, modal } = await abrir()
    await within(modal).findByText(/Sale de todas las listas\./)
    expect(modal).not.toHaveTextContent(/portada|poder entrar|desactívalo/)
    await user.click(within(modal).getByRole('button', { name: 'Conservarlo' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByRole('heading', { name: 'Clínica Norte' })).toBeInTheDocument()
  })

  it('con remisiones abiertas no deja, dice cuántas y quién las anula, y ofrece desactivarlo', async () => {
    antes = { por_usar: 2, por_reportar: 1, usuarios: 1, dias_para_reportar: 7 }
    let cambio: unknown = null
    server.use(
      http.patch(`${API}/aliadas/cl1`, async ({ request }) => {
        cambio = await request.json()
        red = [{ ...red[0]!, activa: false }, red[1]!]
        return HttpResponse.json(red[0])
      }),
    )
    const { user, modal } = await abrir()
    await within(modal).findByText('No se puede eliminar todavía.')
    expect(modal).toHaveTextContent('Tiene 2 remisiones por usar y 1 por reportar.')
    expect(modal).toHaveTextContent(
      'Atención al Afiliado puede anularlas. Si no, se cierran cuando la clínica reporta la atención, o solas 7 días después de vencer.',
    )
    expect(within(modal).queryByRole('button', { name: 'Eliminar aliado' })).not.toBeInTheDocument()
    // Lo que desactiva no se confirma en verde (DESIGN.md).
    expect(within(modal).getByRole('button', { name: 'Desactivar' })).toHaveClass('btn-secundario')
    await user.click(within(modal).getByRole('button', { name: 'Desactivar' }))
    await waitFor(() => expect(cambio).toEqual({ activa: false }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(await screen.findByText('Inactivo, no recibe remisiones nuevas ni sale en la portada.')).toBeInTheDocument()
  })

  it('con una sola lo dice en singular, y a uno inactivo no le ofrece desactivarse', async () => {
    red = [{ ...ALIADO, activa: false }]
    antes = { ...NADA, por_reportar: 1 }
    const { modal } = await abrir()
    await within(modal).findByText('No se puede eliminar todavía.')
    expect(modal).toHaveTextContent('Tiene 1 remisión por reportar.')
    expect(modal).toHaveTextContent('Atención al Afiliado puede anularla. Si no, se cierra cuando la clínica reporta la atención, o sola 7 días después de vencer.')
    expect(within(modal).queryByRole('button', { name: 'Desactivar' })).not.toBeInTheDocument()
  })

  it('si alguien le remite mientras tanto, deja de ofrecerlo y dice cuántas', async () => {
    server.use(
      http.post(`${API}/aliadas/cl1/eliminacion`, () => {
        antes = { ...NADA, por_usar: 1 }
        return HttpResponse.json({ detail: 'Clínica Norte tiene 1 remisión por usar.' }, { status: 409 })
      }),
    )
    const { user, modal } = await abrir()
    await user.click(await within(modal).findByRole('button', { name: 'Eliminar aliado' }))
    expect(await within(modal).findByText('No se puede eliminar todavía.')).toBeInTheDocument()
    expect(modal).toHaveTextContent('Tiene 1 remisión por usar.')
    expect(within(modal).queryByRole('button', { name: 'Eliminar aliado' })).not.toBeInTheDocument()
  })

  it('un fallo al eliminar se dice y deja repetirlo, y sin saber qué lo impide no se ofrece', async () => {
    server.use(http.post(`${API}/aliadas/cl1/eliminacion`, () => new HttpResponse(null, { status: 503 })))
    const { user, modal } = await abrir()
    await user.click(await within(modal).findByRole('button', { name: 'Eliminar aliado' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('No fue posible eliminarlo. Intenta de nuevo.')
    // El foco sigue en el botón: con el teclado se repite sin buscarlo.
    expect(within(modal).getByRole('button', { name: 'Eliminar aliado' })).toHaveFocus()
    await user.click(within(modal).getByRole('button', { name: 'Conservarlo' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())

    server.use(http.get(`${API}/aliadas/cl1/eliminacion`, () => HttpResponse.json({ detail: 'x' }, { status: 403 })))
    await user.click(screen.getByRole('button', { name: 'Más acciones con Clínica Norte' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Eliminar' }))
    const otra = await screen.findByRole('dialog')
    expect(await within(otra).findByRole('alert')).toHaveTextContent('No fue posible saber si se puede eliminar.')
    expect(within(otra).queryByRole('button', { name: 'Eliminar aliado' })).not.toBeInTheDocument()
  })

  it('si tampoco responde si se puede, deja de ofrecerlo', async () => {
    server.use(
      http.post(`${API}/aliadas/cl1/eliminacion`, () => {
        server.use(http.get(`${API}/aliadas/cl1/eliminacion`, () => HttpResponse.json({ detail: 'x' }, { status: 403 })))
        return HttpResponse.json({ detail: 'x' }, { status: 503 })
      }),
    )
    const { user, modal } = await abrir()
    await user.click(await within(modal).findByRole('button', { name: 'Eliminar aliado' }))
    expect(await within(modal).findByText(/No fue posible saber si se puede eliminar\./)).toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: 'Eliminar aliado' })).not.toBeInTheDocument()
  })

  it('mientras elimina no se cierra: parecería que se conservó', async () => {
    let responder = () => {}
    server.use(
      http.post(`${API}/aliadas/cl1/eliminacion`, async () => {
        await new Promise<void>((listo) => (responder = listo))
        return HttpResponse.json({ detail: 'x' }, { status: 503 })
      }),
    )
    const { user, modal } = await abrir()
    await user.click(await within(modal).findByRole('button', { name: 'Eliminar aliado' }))
    expect(await within(modal).findByRole('button', { name: 'Eliminando…' })).toHaveAttribute('aria-disabled', 'true')
    await user.click(within(modal).getByRole('button', { name: 'Conservarlo' }))
    await user.keyboard('{Escape}')
    expect(modal).toBeInTheDocument()
    responder()
    expect(await within(modal).findByRole('alert')).toBeInTheDocument()
  })

  it('un lector de pantalla oye lo que va a pasar, también desde el botón rojo', async () => {
    const { modal } = await abrir()
    const confirmar = await within(modal).findByRole('button', { name: 'Eliminar aliado' })
    expect(confirmar).toHaveAccessibleDescription(/^Sale de todas las listas y de la portada\..*No se puede deshacer\./)
    expect(within(modal).getByText('No se puede deshacer.').closest('[aria-live="polite"]')).toBeInTheDocument()
  })
})

it('a quien no se le remite nunca, la ficha no le pide un convenio', async () => {
  server.use(
    sesionDe('administracion'),
    http.get(`${API}/aliadas`, () => HttpResponse.json([{ ...ALIADO, tipos: ['peluqueria'], tipo_nombre: 'Peluquería y spa', recibe_remisiones: false }])),
    http.get(`${API}/aliadas/:id/convenios`, () => HttpResponse.json([])),
  )
  renderizar(<AliadasPage />, { ruta: '/panel/aliadas?pestana=clinicas&clinica=cl1' })
  expect(await screen.findByText('Sin convenios. Solo se le remite a una clínica o a un especialista.')).toBeInTheDocument()
})
