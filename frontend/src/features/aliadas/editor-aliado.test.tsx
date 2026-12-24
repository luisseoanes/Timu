import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { AliadasPage } from './AliadasPage'
import { ALIADO, sesionDe } from '@/test/handlers'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { ClinicaRead } from '@/types'

const API = '*/api/v1'

const LIVET: ClinicaRead = {
  ...ALIADO,
  nit: '900123456',
  telefonos: [{ numero: '+576044949277', whatsapp: false, nota: null }, { numero: '+573004074393', whatsapp: true, nota: null }],
  horario_semanal: { siempre: false, dias: { lunes: { como: 'franjas', franjas: [{ desde: '09:00', hasta: '18:00' }] } }, nota: null },
  horario: 'Lunes de 9:00 a. m. a 6:00 p. m.',
  presentacion: 'Medicina general.',
}

let guardados: { metodo: string; cuerpo: unknown }[]
let descritos: unknown[]
let logos: string[]

beforeEach(() => {
  guardados = []
  descritos = []
  logos = []
  let lista: ClinicaRead[] = [LIVET]
  const responder = (metodo: string, estado: number) => async ({ request }: { request: Request }) => {
    guardados.push({ metodo, cuerpo: await request.json() })
    if (metodo === 'POST') lista = [...lista, { ...ALIADO, id: 'nuevo', nombre: 'Berny' }]
    return HttpResponse.json(metodo === 'POST' ? { ...ALIADO, id: 'nuevo', nombre: 'Berny' } : LIVET, { status: estado })
  }
  server.use(
    sesionDe('administracion'),
    http.get(`${API}/aliadas`, () => HttpResponse.json(lista)),
    http.get(`${API}/aliadas/:id/convenios`, () => HttpResponse.json([])),
    http.post(`${API}/aliadas`, responder('POST', 201)),
    http.patch(`${API}/aliadas/:id`, responder('PATCH', 200)),
    http.post(`${API}/aliadas/horario/describir`, async ({ request }) => {
      descritos.push(await request.json())
      return HttpResponse.json({ texto: 'Lunes a sábado de 8:00 a. m. a 5:00 p. m.' })
    }),
    http.put(`${API}/aliadas/:id/logo`, async ({ request, params }) => {
      // jsdom no deja leer el multipart con formData(): se mira que va el campo.
      logos.push(`${String(params.id)} ${(await request.text()).includes('name="logo"')}`)
      return HttpResponse.json(LIVET)
    }),
    http.delete(`${API}/aliadas/:id/logo`, ({ params }) => {
      logos.push(`quitar ${String(params.id)}`)
      return HttpResponse.json(LIVET)
    }),
  )
  URL.createObjectURL = vi.fn(() => 'blob:logo')
  URL.revokeObjectURL = vi.fn()
})
afterEach(() => vi.restoreAllMocks())

async function editar(aliado?: ClinicaRead) {
  if (aliado) server.use(http.get(`${API}/aliadas`, () => HttpResponse.json([aliado])))
  const user = userEvent.setup()
  renderizar(<AliadasPage />, { ruta: '/panel/aliadas?clinica=cl1' })
  await user.click(await screen.findByRole('button', { name: 'Editar' }))
  return { user, ventana: await screen.findByRole('dialog', { name: 'Editar Clínica Norte' }) }
}

async function nuevo() {
  const user = userEvent.setup()
  renderizar(<AliadasPage />)
  await user.click(await screen.findByRole('button', { name: 'Nuevo aliado' }))
  const ventana = await screen.findByRole('dialog', { name: 'Nuevo aliado' })
  await user.type(within(ventana).getByLabelText('Nombre'), ' Berny ')
  await user.selectOptions(await within(ventana).findByLabelText('Ciudad'), 'Bogotá')
  return { user, ventana }
}

const guardar = (ventana: HTMLElement) => within(ventana).getByRole('button', { name: 'Guardar' })
const elegirLogo = (ventana: HTMLElement) => within(ventana).getByLabelText('Logo (JPG, PNG o WEBP de hasta 2 MB)')
const PNG = new File(['png'], 'logo.png', { type: 'image/png' })

describe('Crear un aliado', () => {
  it('guarda todos sus datos y abre su ficha', async () => {
    const { user, ventana } = await nuevo()
    const v = within(ventana)
    await user.click(v.getByLabelText('Peluquería y spa'))
    await user.click(v.getByLabelText('Tienda veterinaria'))
    await user.click(v.getByLabelText('Va a domicilio'))
    await user.type(v.getByLabelText('Barrio'), 'Alcalá')
    await user.type(v.getByLabelText('Cómo llegar'), 'Frente al parque')
    await user.click(v.getByRole('button', { name: 'Agregar teléfono' }))
    await user.type(v.getByLabelText('Teléfono 1'), '604 281 2058')
    await user.click(v.getByRole('button', { name: 'Otro teléfono' }))
    await user.type(v.getByLabelText('Teléfono 2'), '3004074393')
    await user.click(v.getAllByLabelText('Tiene WhatsApp')[1]!)
    await user.type(v.getAllByLabelText('Nota')[1]!, 'Urgencias')
    await user.click(v.getByLabelText('Abre las 24 horas, todos los días'))
    await user.click(v.getByLabelText('Mostrarlo en la portada'))
    await user.click(guardar(ventana))
    await waitFor(() => expect(guardados).toHaveLength(1))
    expect(guardados[0]).toEqual({
      metodo: 'POST',
      cuerpo: {
        nombre: 'Berny',
        nit: null,
        tipos: ['peluqueria', 'tienda'],
        servicios: null,
        tiene_sede: true,
        a_domicilio: true,
        ciudad: 'Bogotá',
        barrio: 'Alcalá',
        direccion: null,
        como_llegar: 'Frente al parque',
        telefonos: [
          { numero: '604 281 2058', whatsapp: false, nota: null },
          { numero: '3004074393', whatsapp: true, nota: 'Urgencias' },
        ],
        email: null,
        horario_semanal: { siempre: true, dias: {}, nota: null },
        en_portada: true,
        orden_portada: 0,
        presentacion: null,
      },
    })
    // Lo siguiente es registrar sus convenios: se abre su ficha.
    expect(await screen.findByRole('heading', { level: 2, name: 'Berny' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('sin tipo no guarda y lo dice, y «Otro» no acompaña a ninguno', async () => {
    const { user, ventana } = await nuevo()
    const v = within(ventana)
    await user.click(guardar(ventana))
    expect(v.getByRole('alert')).toHaveTextContent('Marca al menos un tipo.')
    expect(v.getByLabelText('Clínica veterinaria')).toHaveFocus()
    expect(guardados).toEqual([])
    await user.click(v.getByLabelText('Especialista'))
    await user.click(v.getByLabelText('Otro'))
    expect(v.getByLabelText('Especialista')).not.toBeChecked()
    await user.click(v.getByLabelText('Farmacia veterinaria'))
    expect(v.getByLabelText('Otro')).not.toBeChecked()
    expect(v.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('si el logo no sube al crear, lo dice, y volver a guardar no crea otro', async () => {
    let intentos = 0
    server.use(
      http.put(`${API}/aliadas/nuevo/logo`, () => {
        intentos += 1
        return intentos === 1 ? HttpResponse.json({ detail: 'No se pudo guardar el archivo' }, { status: 503 }) : HttpResponse.json(LIVET)
      }),
    )
    const { user, ventana } = await nuevo()
    await user.click(within(ventana).getByLabelText('Farmacia veterinaria'))
    await user.upload(elegirLogo(ventana), PNG)
    await user.click(guardar(ventana))
    expect(await within(ventana).findByRole('alert')).toHaveTextContent('Los datos se guardaron, pero el logo no cambió. No se pudo guardar el archivo')
    await user.click(guardar(ventana))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(guardados.map((g) => g.metodo)).toEqual(['POST'])
    expect(intentos).toBe(2)
  })

  it('al salir tras fallar el logo no dice que se pierde lo guardado, y abre la ficha del creado', async () => {
    server.use(http.put(`${API}/aliadas/nuevo/logo`, () => HttpResponse.json({ detail: 'No se pudo guardar el archivo' }, { status: 503 })))
    const { user, ventana } = await nuevo()
    await user.click(within(ventana).getByLabelText('Farmacia veterinaria'))
    await user.upload(elegirLogo(ventana), PNG)
    await user.click(guardar(ventana))
    await within(ventana).findByRole('alert')
    await user.click(within(ventana).getByRole('button', { name: 'Cerrar' }))
    const aviso = await screen.findByRole('dialog', { name: 'Salir sin guardar' })
    expect(aviso).toHaveTextContent('Los datos ya están guardados. Solo se pierde el cambio del logo.')
    await user.click(within(aviso).getByRole('button', { name: 'Salir sin guardar' }))
    expect(await screen.findByRole('heading', { level: 2, name: 'Berny' })).toBeInTheDocument()
  })

  it('si después de guardar cambia algo más, al salir dice que solo eso se pierde', async () => {
    server.use(http.put(`${API}/aliadas/nuevo/logo`, () => HttpResponse.json({ detail: 'No se pudo guardar el archivo' }, { status: 503 })))
    const { user, ventana } = await nuevo()
    await user.click(within(ventana).getByLabelText('Farmacia veterinaria'))
    await user.upload(elegirLogo(ventana), PNG)
    await user.click(guardar(ventana))
    await within(ventana).findByRole('alert')
    await user.type(within(ventana).getByLabelText('Barrio'), 'Alcalá')
    await user.click(within(ventana).getByRole('button', { name: 'Cerrar' }))
    expect(await screen.findByRole('dialog', { name: 'Salir sin guardar' })).toHaveTextContent('Lo que cambiaste desde que guardaste se pierde.')
  })

  it('al salir de uno nuevo sin guardar dice que se pierde', async () => {
    const { user, ventana } = await nuevo()
    await user.click(within(ventana).getByRole('button', { name: 'Cerrar' }))
    expect(await screen.findByRole('dialog', { name: 'Salir sin guardar' })).toHaveTextContent('Lo que escribiste del aliado se pierde.')
  })

  it('dice el error de la API sin cerrar la ventana', async () => {
    server.use(http.post(`${API}/aliadas`, () => HttpResponse.json({ detail: 'Ese NIT ya es el de Catper', codigo: 'nit_repetido' }, { status: 409 })))
    const { user, ventana } = await nuevo()
    await user.click(within(ventana).getByLabelText('Farmacia veterinaria'))
    await user.click(guardar(ventana))
    expect(await within(ventana).findByRole('alert')).toHaveTextContent('Ese NIT ya es el de Catper')
    const nit = within(ventana).getByLabelText('NIT')
    expect(nit).toHaveFocus()
    expect(nit).toBeInvalid()
    expect(nit).toHaveAccessibleDescription('Ese NIT ya es el de Catper')
  })
})

describe('Editar un aliado', () => {
  it('manda solo lo que cambió, y un campo borrado va vacío', async () => {
    const { user, ventana } = await editar()
    const v = within(ventana)
    expect(v.getByLabelText('Teléfono 1')).toHaveValue('604 494 9277')
    await user.clear(v.getByLabelText('NIT'))
    await user.click(v.getByRole('button', { name: 'Poner de primero' }))
    await user.click(guardar(ventana))
    await waitFor(() => expect(guardados).toHaveLength(1))
    expect(guardados[0]).toEqual({
      metodo: 'PATCH',
      cuerpo: {
        nit: null,
        telefonos: [
          { numero: '300 407 4393', whatsapp: true, nota: null },
          { numero: '604 494 9277', whatsapp: false, nota: null },
        ],
      },
    })
  })

  it('dice cuál de los teléfonos no vale y lleva a él', async () => {
    server.use(
      http.patch(`${API}/aliadas/:id`, () =>
        HttpResponse.json(
          {
            detail: 'Los datos enviados no son validos',
            errores: [
              { campo: 'body.telefonos.1.numero', mensaje: 'El teléfono debe ser un celular (3XX) o un fijo (60X)' },
              { campo: 'body.email', mensaje: 'El correo no es válido' },
            ],
          },
          { status: 422 },
        ),
      ),
    )
    const { user, ventana } = await editar()
    await user.type(within(ventana).getByLabelText('Teléfono 2'), '9')
    await user.click(guardar(ventana))
    expect(await within(ventana).findByRole('alert')).toHaveTextContent('Teléfono 2. El teléfono debe ser un celular (3XX) o un fijo (60X). El correo no es válido')
    expect(within(ventana).getByLabelText('Teléfono 2')).toHaveFocus()
    expect(within(ventana).getByLabelText('Teléfono 2')).toBeInvalid()
    expect(within(ventana).getByLabelText('Teléfono 1')).toBeValid()
    // Mientras se corrige, sigue marcado. Al cambiar de puesto, el error ya no señala al que no es.
    await user.type(within(ventana).getByLabelText('Teléfono 2'), '9')
    expect(within(ventana).getByLabelText('Teléfono 2')).toBeInvalid()
    await user.click(within(ventana).getByRole('button', { name: 'Poner de primero' }))
    expect(within(ventana).queryByRole('alert')).not.toBeInTheDocument()
    expect(within(ventana).getByLabelText('Teléfono 2')).toBeValid()
  })

  it('al agregar un teléfono se queda en él', async () => {
    const { user, ventana } = await editar()
    await user.click(within(ventana).getByRole('button', { name: 'Otro teléfono' }))
    expect(within(ventana).getByLabelText('Teléfono 3')).toHaveFocus()
    await user.click(within(ventana).getByRole('button', { name: 'Quitar el teléfono 3' }))
    expect(within(ventana).getByRole('button', { name: 'Otro teléfono' })).toHaveFocus()
  })

  it('sin cambios, guardar y cerrar no preguntan ni mandan nada', async () => {
    const { user, ventana } = await editar()
    await user.click(guardar(ventana))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(guardados).toEqual([])
  })

  it('pregunta antes de perder lo escrito', async () => {
    const { user, ventana } = await editar()
    await user.type(within(ventana).getByLabelText('Barrio'), 'Laureles')
    await user.keyboard('{Escape}')
    const aviso = await screen.findByRole('dialog', { name: 'Salir sin guardar' })
    expect(aviso).toHaveTextContent('Lo que cambiaste de Clínica Norte se pierde.')
    await user.click(within(aviso).getByRole('button', { name: 'Seguir editando' }))
    const otraVez = await screen.findByRole('dialog', { name: 'Editar Clínica Norte' })
    expect(within(otraVez).getByLabelText('Barrio')).toHaveValue('Laureles')
    await user.click(within(otraVez).getByRole('button', { name: 'Cerrar' }))
    await user.click(await screen.findByRole('button', { name: 'Salir sin guardar' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(guardados).toEqual([])
  })

  it('el logo se quita al guardar, no al pulsar', async () => {
    const { user, ventana } = await editar({ ...LIVET, logo_url: 'https://almacen.local/logo.png' })
    await user.click(within(ventana).getByRole('button', { name: 'Quitar logo' }))
    expect(within(ventana).getByText('El logo se quita al guardar.')).toBeInTheDocument()
    expect(logos).toEqual([])
    await user.click(guardar(ventana))
    await waitFor(() => expect(logos).toEqual(['quitar cl1']))
    expect(guardados).toEqual([])
  })

  it('avisa si el logo es pequeño y deja guardarlo, y no admite uno de más de 2 MB', async () => {
    const { user, ventana } = await editar()
    const v = within(ventana)
    const pesado = new File([new Uint8Array(2 * 1024 * 1024 + 1)], 'grande.png', { type: 'image/png' })
    await user.upload(elegirLogo(ventana), pesado)
    expect(v.getByRole('alert')).toHaveTextContent('Ese logo pesa más de 2 MB.')
    await user.upload(elegirLogo(ventana), PNG)
    const imagen = v.getByRole('img', { name: 'El logo que se va a mostrar' })
    const medir = (ancho: number, alto: number) => {
      Object.defineProperties(imagen, { naturalWidth: { value: ancho, configurable: true }, naturalHeight: { value: alto, configurable: true } })
      fireEvent.load(imagen)
    }
    medir(524, 200)
    expect(v.queryByText(/Este logo es pequeño/)).not.toBeInTheDocument()
    medir(165, 125)
    expect(v.getByRole('status')).toHaveTextContent('Este logo es pequeño (165 × 125 píxeles)')
    await user.click(guardar(ventana))
    await waitFor(() => expect(logos).toEqual(['cl1 true']))
  })
})

describe('El horario por días', () => {
  it('copia un día a los demás y lo lee como va a salir', async () => {
    const { user, ventana } = await editar({ ...ALIADO })
    const v = within(ventana)
    expect(v.getByText('Sin horario. La portada no dice ninguno.')).toBeInTheDocument()
    await user.selectOptions(v.getByLabelText('Lunes'), 'Abierto')
    expect(v.getByText('Completa las horas para ver cómo se lee.')).toBeInTheDocument()
    fireEvent.change(v.getByLabelText('Lunes, abre'), { target: { value: '08:00' } })
    fireEvent.change(v.getByLabelText('Lunes, cierra'), { target: { value: '17:00' } })
    await user.click(v.getByRole('button', { name: 'Más acciones con el horario de lunes' }))
    await user.click(await screen.findByRole('menuitem', { name: 'De lunes a sábado' }))
    await user.selectOptions(v.getByLabelText('Domingo'), 'Cerrado')
    expect(await v.findByText('Lunes a sábado de 8:00 a. m. a 5:00 p. m.')).toBeInTheDocument()
    const abierto = { como: 'franjas', franjas: [{ desde: '08:00', hasta: '17:00' }] }
    const esperado = {
      siempre: false,
      dias: { lunes: abierto, martes: abierto, miercoles: abierto, jueves: abierto, viernes: abierto, sabado: abierto, domingo: { como: 'cerrado', franjas: [] } },
      nota: null,
    }
    await waitFor(() => expect(descritos.at(-1)).toEqual(esperado))
    await user.click(guardar(ventana))
    await waitFor(() => expect(guardados[0]?.cuerpo).toEqual({ horario_semanal: esperado }))
  })

  it('un día puede tener dos horarios, y uno que cruza la medianoche lo dice', async () => {
    const { user, ventana } = await editar()
    const v = within(ventana)
    await user.click(v.getByRole('button', { name: 'Más acciones con el horario de lunes' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Agregar otro horario ese día' }))
    await waitFor(() => expect(v.getByLabelText('Lunes, horario 2, abre')).toHaveFocus())
    fireEvent.change(v.getByLabelText('Lunes, horario 2, abre'), { target: { value: '20:00' } })
    fireEvent.change(v.getByLabelText('Lunes, horario 2, cierra'), { target: { value: '02:00' } })
    expect(v.getByText('Cierra al día siguiente')).toBeInTheDocument()
    await user.click(v.getByRole('button', { name: 'Quitar Lunes, horario 2' }))
    expect(v.getByLabelText('Lunes, abre')).toHaveValue('09:00')
  })

  it('dice lo que no cuadra mientras se escribe', async () => {
    server.use(
      http.post(`${API}/aliadas/horario/describir`, () =>
        HttpResponse.json({ detail: 'Los datos enviados no son validos', errores: [{ campo: 'body', mensaje: 'Dos horarios se cruzan el lunes' }] }, { status: 422 }),
      ),
    )
    const { ventana } = await editar()
    expect(await within(ventana).findByText('Dos horarios se cruzan el lunes')).toBeInTheDocument()
  })
})
