import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it } from 'vitest'

import { ServiciosPage } from './ServiciosPage'
import { sesionDe } from '@/test/handlers'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { FranjaRead, PendienteRead, ServicioListado } from '@/types'

// Sección 12: esta pantalla se prueba con el perfil que la usa (docs/perfiles-y-permisos.md).
beforeEach(() => server.use(sesionDe('administracion')))

const API = '*/api/v1'

const pagina = (items: unknown[]) => ({ items, total: items.length, limit: 25, offset: 0 })

/** La agenda: esos servicios, ninguno atrasado (la consulta con `abiertos=true`) y ninguna
 * solicitud sin fecha (la de `estado=solicitado`, unidad 8b). */
const agenda = (items: unknown[]) =>
  http.get(`${API}/servicios`, ({ request }) => {
    const p = new URL(request.url).searchParams
    return HttpResponse.json(pagina(p.has('abiertos') || p.get('estado') === 'solicitado' ? [] : items))
  })

const servicio = (cambios: Partial<ServicioListado>): ServicioListado => ({
  id: 's1',
  familia_id: 'f1',
  mascota_id: null,
  tipo_codigo: 'consulta_domiciliaria',
  tipo: 'domiciliario',
  estado: 'agendado',
  ciudad: 'Bogotá',
  programado_para: '2026-10-26T14:30:00Z',
  termina_en: null,
  requiere_autorizacion: false,
  autorizado: false,
  autorizado_en: null,
  pide_autorizacion_familia: false,
  familia_autorizo_en: null,
  familia_autorizo_medio: null,
  profesional_id: null,
  pendiente_origen_id: null,
  observaciones: null,
  motivo_estado: null,
  created_at: '2026-10-20T15:00:00Z',
  familia: { id: 'f1', titular_nombre: 'Jorge Ramírez' },
  mascota: null,
  ...cambios,
})

const pendiente = (cambios: Partial<PendienteRead>): PendienteRead => ({
  id: 'p1',
  servicio_origen_id: 's1',
  descripcion: 'Ecografía abdominal',
  requiere_autorizacion: true,
  estado: 'pendiente_autorizacion',
  autorizado_por_id: null,
  autorizado_en: null,
  medio_autorizacion: null,
  resolucion: null,
  ...cambios,
})

const FRANJA: FranjaRead = {
  id: 'fr1',
  ciudad: 'Bogotá',
  modalidad: 'domiciliario',
  dia_semana: 2,
  hora_inicio: '08:00:00',
  hora_fin: '12:00:00',
  capacidad: 2,
  activa: true,
}

describe('listado de servicios', () => {
  it('distingue los que no requieren autorización, los autorizados y los que esperan', async () => {
    server.use(
      agenda([
            servicio({ id: 'a' }),
            servicio({ id: 'b', requiere_autorizacion: true, autorizado: true }),
            servicio({ id: 'c', requiere_autorizacion: true, autorizado: false }),
          ]),
    )
    renderizar(<ServiciosPage />)
    // Solo el que espera la autorización lo dice: los demás no tienen nada que avisar.
    const filas = within(await screen.findByRole('list', { name: 'Servicios' })).getAllByRole('link')
    expect(filas).toHaveLength(3)
    const avisos = filas.map((f) => within(f.closest('li')!).queryByText('Por autorizar'))
    expect(avisos.map(Boolean)).toEqual([false, false, true])
    expect(screen.getByRole('heading', { name: /^Servicios/ })).toHaveTextContent('3')
  })

  it('a la solicitud de una aliada no le falta autorización: emitir su remisión es la autorización', async () => {
    const pedida = servicio({ tipo: 'aliada', estado: 'solicitado', programado_para: null, requiere_autorizacion: true })
    server.use(http.get(`${API}/servicios`, () => HttpResponse.json(pagina([pedida]))))
    renderizar(<ServiciosPage />)
    // En las filas: el filtro de estados sí tiene esa opción.
    const filas = await screen.findByRole('list', { name: 'Servicios' })
    expect(within(filas).getAllByText('Pendiente').length).toBeGreaterThan(0)
    expect(within(filas).queryByText('Por autorizar')).not.toBeInTheDocument()
  })

  it('la fila de lo remitido dice cuándo se remitió, no una hora de cita que nadie dio', async () => {
    server.use(agenda([servicio({ tipo: 'aliada', programado_para: '2026-10-26T14:30:00Z' })]))
    renderizar(<ServiciosPage />)
    expect(await screen.findByText('Remitida el 26 oct')).toBeInTheDocument()
    expect(screen.queryByText(/9:30/)).not.toBeInTheDocument()
  })

  it('no repite «Por autorizar» cuando el estado ya lo dice', async () => {
    server.use(
      agenda([servicio({ id: 'd', estado: 'pendiente_autorizacion', requiere_autorizacion: true })]),
    )
    renderizar(<ServiciosPage />)
    const fila = (await within(await screen.findByRole('list', { name: 'Servicios' })).findByRole('link')).closest('li')!
    expect(within(fila).getAllByText('Por autorizar')).toHaveLength(1)
  })

  it('combina ciudad y rango de fechas en la consulta', async () => {
    const consultas: URLSearchParams[] = []
    server.use(
      http.get(`${API}/servicios`, ({ request }) => {
        consultas.push(new URL(request.url).searchParams)
        return HttpResponse.json(pagina([]))
      }),
    )
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    await screen.findByText(/No hay servicios programados desde hoy/)
    await user.selectOptions(screen.getByLabelText('Ciudad'), 'Bogotá')
    const hasta = screen.getByLabelText('Hasta')
    await user.clear(hasta)
    await user.type(hasta, '2026-12-31')
    await waitFor(() => {
      const ultima = consultas.at(-1)!
      expect(ultima.get('ciudad')).toBe('Bogotá')
      expect(ultima.get('hasta')).toBe('2026-12-31')
      expect(ultima.get('orden')).toBe('programado_para')
    })
  })

  it('agrupa por día y al abrir un servicio conserva los filtros', async () => {
    const hoy = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota' }).format(new Date())
    server.use(
      agenda([
            servicio({ id: 'a', programado_para: `${hoy}T15:00:00Z`, mascota: { id: 'm1', nombre: 'Luna', especie: 'Canino' } }),
            servicio({ id: 'b', programado_para: '2099-03-02T15:00:00Z' }),
          ]),
    )
    renderizar(<ServiciosPage />, { ruta: '/panel/servicios?estado=agendado' })
    expect(await screen.findByText(/^Hoy · /)).toBeInTheDocument()
    // Cada día dice cuántos servicios tiene.
    expect(screen.getByText(/^lun 2 mar ·/).closest('.servicios-dia-rotulo')).toHaveTextContent('lun 2 mar · 1')
    expect(await screen.findByRole('link', { name: 'Luna · Consulta domiciliaria' })).toHaveAttribute('href', '/panel/servicios/a?estado=agendado')
    expect(screen.getByLabelText('Estado')).toHaveValue('agendado')
  })

  it('encima de hoy pone lo atrasado que sigue abierto, con su fecha', async () => {
    const pedidas: URLSearchParams[] = []
    server.use(
      http.get(`${API}/servicios`, ({ request }) => {
        const p = new URL(request.url).searchParams
        pedidas.push(p)
        return HttpResponse.json(
          pagina(
            p.has('abiertos')
              ? [servicio({ id: 'v', estado: 'en_atencion', programado_para: '2026-11-04T15:00:00Z' })]
              : [],
          ),
        )
      }),
    )
    renderizar(<ServiciosPage />)
    const atrasados = (await screen.findByText(/^Atrasados/)).closest('li')!
    expect(within(atrasados).getByText(/^mié 4 nov · /)).toBeInTheDocument()
    // El recuento de la cabecera cuenta los atrasados: son filas del listado.
    expect(screen.getByRole('heading', { name: /^Servicios/ })).toHaveTextContent('Servicios 1')
    const consulta = pedidas.find((p) => p.has('abiertos'))!
    expect(consulta.get('abiertos')).toBe('true')
    expect(consulta.get('hasta')).not.toBeNull()
    expect(consulta.has('desde')).toBe(false)
  })

  it('con un filtro de estado ya no busca atrasados', async () => {
    const pedidas: URLSearchParams[] = []
    server.use(
      http.get(`${API}/servicios`, ({ request }) => {
        pedidas.push(new URL(request.url).searchParams)
        return HttpResponse.json(pagina([]))
      }),
    )
    renderizar(<ServiciosPage />, { ruta: '/panel/servicios?estado=agendado' })
    await screen.findByText(/Ningún servicio coincide/)
    expect(pedidas.some((p) => p.has('abiertos'))).toBe(false)
  })

  it('avisa si no puede cargar los servicios', async () => {
    server.use(http.get(`${API}/servicios`, () => HttpResponse.json({ detail: 'Base caída' }, { status: 500 })))
    renderizar(<ServiciosPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent('No fue posible cargar los servicios. Base caída')
  })

  it('abre el formulario de agendar si la ruta lo pide', async () => {
    renderizar(<ServiciosPage />, { ruta: '/panel/servicios?nuevo=1' })
    expect(await screen.findByRole('dialog')).toBeInTheDocument()
  })
})

describe('pendientes', () => {
  async function abrirPendientes(pendientes: PendienteRead[]) {
    server.use(http.get(`${API}/pendientes`, () => HttpResponse.json(pendientes)))
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    await user.click(await screen.findByRole('tab', { name: 'Pendientes' }))
    return user
  }

  it('solo se gestionan los que siguen abiertos', async () => {
    await abrirPendientes([
      pendiente({ id: 'p1', descripcion: 'Ecografía' }),
      pendiente({ id: 'p2', descripcion: 'Radiografía', estado: 'resuelto' }),
      pendiente({ id: 'p3', descripcion: 'Cirugía', estado: 'no_autorizado' }),
    ])
    const filas = await screen.findAllByRole('row')
    const fila = (texto: string) => filas.find((f) => within(f).queryByText(texto))!
    expect(within(fila('Ecografía')).getByRole('button', { name: 'Gestionar' })).toBeInTheDocument()
    expect(within(fila('Radiografía')).queryByRole('button', { name: 'Gestionar' })).not.toBeInTheDocument()
    expect(within(fila('Cirugía')).queryByRole('button', { name: 'Gestionar' })).not.toBeInTheDocument()
    expect(within(fila('Ecografía')).getByRole('link', { name: 'Ver el servicio' })).toHaveAttribute('href', '/panel/servicios/s1')
  })

  it('filtra por estado y muestra el vacío', async () => {
    const estados: (string | null)[] = []
    server.use(
      http.get(`${API}/pendientes`, ({ request }) => {
        estados.push(new URL(request.url).searchParams.get('estado'))
        return HttpResponse.json([])
      }),
    )
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    await user.click(await screen.findByRole('tab', { name: 'Pendientes' }))
    expect(await screen.findByText('No hay pendientes en este estado.')).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('Estado del pendiente'), '')
    await waitFor(() => expect(estados).toEqual(['pendiente_autorizacion', null]))
  })

  it('registra la autorización de la familia con el medio elegido', async () => {
    let enviado: unknown = null
    server.use(
      http.post(`${API}/pendientes/p1/autorizacion`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json(pendiente({ estado: 'autorizado' }))
      }),
    )
    const user = await abrirPendientes([pendiente({})])
    await user.click(await screen.findByRole('button', { name: 'Gestionar' }))
    const modal = await screen.findByRole('dialog')
    await user.selectOptions(within(modal).getByLabelText('Medio por el que la familia autorizó'), 'llamada')
    await user.click(within(modal).getByRole('button', { name: 'Autorizado por la familia' }))
    await waitFor(() => expect(enviado).toEqual({ aprobado: true, medio: 'llamada' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('registra que la familia no autorizó', async () => {
    let enviado: unknown = null
    server.use(
      http.post(`${API}/pendientes/p1/autorizacion`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json(pendiente({ estado: 'no_autorizado' }))
      }),
    )
    const user = await abrirPendientes([pendiente({})])
    await user.click(await screen.findByRole('button', { name: 'Gestionar' }))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'La familia no lo autorizó' }))
    await waitFor(() => expect(enviado).toEqual({ aprobado: false, medio: 'whatsapp' }))
  })

  it('un autorizado pasa a gestión y luego se resuelve con su resolución', async () => {
    const avances: unknown[] = []
    server.use(
      http.post(`${API}/pendientes/p1/avance`, async ({ request }) => {
        avances.push(await request.json())
        return HttpResponse.json(pendiente({ estado: 'en_gestion' }))
      }),
    )
    const user = await abrirPendientes([pendiente({ estado: 'autorizado' })])
    await user.click(await screen.findByRole('button', { name: 'Gestionar' }))
    let modal = await screen.findByRole('dialog')
    await user.click(within(modal).getByRole('button', { name: 'Pasar a gestión' }))
    await waitFor(() => expect(avances).toEqual([{ estado: 'en_gestion' }]))

    await user.click(await screen.findByRole('button', { name: 'Gestionar' }))
    modal = await screen.findByRole('dialog')
    const resolver = within(modal).getByRole('button', { name: 'Marcar resuelto' })
    expect(resolver).toBeDisabled()
    await user.type(within(modal).getByLabelText('Resolución'), '  Se agendó la ecografía  ')
    await user.click(resolver)
    await waitFor(() =>
      expect(avances.at(-1)).toEqual({ estado: 'resuelto', resolucion: 'Se agendó la ecografía' }),
    )
  })

  it('en gestión ya no ofrece pasar a gestión', async () => {
    const user = await abrirPendientes([pendiente({ estado: 'en_gestion' })])
    await user.click(await screen.findByRole('button', { name: 'Gestionar' }))
    const modal = await screen.findByRole('dialog')
    expect(within(modal).queryByRole('button', { name: 'Pasar a gestión' })).not.toBeInTheDocument()
    expect(within(modal).getByRole('button', { name: 'Marcar resuelto' })).toBeInTheDocument()
  })

  it('muestra el motivo si el backend rechaza la gestión', async () => {
    server.use(
      http.post(`${API}/pendientes/p1/autorizacion`, () =>
        HttpResponse.json({ detail: 'El pendiente ya fue gestionado' }, { status: 409 }),
      ),
    )
    const user = await abrirPendientes([pendiente({})])
    await user.click(await screen.findByRole('button', { name: 'Gestionar' }))
    const modal = await screen.findByRole('dialog')
    await user.click(within(modal).getByRole('button', { name: 'Autorizado por la familia' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('El pendiente ya fue gestionado')
  })
})

describe('franjas de agenda', () => {
  async function abrirFranjas(franjas: FranjaRead[] = [FRANJA]) {
    server.use(http.get(`${API}/agenda/franjas`, () => HttpResponse.json(franjas)))
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    await user.click(await screen.findByRole('tab', { name: 'Franjas de agenda' }))
    return user
  }

  it('activa y desactiva una franja', async () => {
    const cambios: (string | null)[] = []
    server.use(
      http.patch(`${API}/agenda/franjas/fr1`, ({ request }) => {
        cambios.push(new URL(request.url).searchParams.get('activa'))
        return HttpResponse.json({ ...FRANJA, activa: false })
      }),
    )
    const user = await abrirFranjas([FRANJA, { ...FRANJA, id: 'fr2', dia_semana: 3, activa: false }])
    // El botón dice la acción; el estado lo dice su distintivo, en la misma fila.
    const activar = await screen.findByRole('button', { name: 'Activar franja Jueves 08:00' })
    expect(activar).toHaveTextContent('Activar')
    expect(within(activar.closest('tr')!).getByText('Inactiva')).toBeInTheDocument()
    expect(within(activar.closest('tr')!).getByText('A domicilio')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Desactivar franja Miércoles 08:00' }))
    await waitFor(() => expect(cambios).toEqual(['false']))
  })

  it('sin franjas avisa de que no se puede agendar', async () => {
    await abrirFranjas([])
    expect(await screen.findByText('No hay franjas configuradas. Sin franjas no se puede agendar.')).toBeInTheDocument()
  })

  it('filtra las franjas por ciudad', async () => {
    const ciudades: (string | null)[] = []
    server.use(
      http.get(`${API}/agenda/franjas`, ({ request }) => {
        ciudades.push(new URL(request.url).searchParams.get('ciudad'))
        return HttpResponse.json([FRANJA])
      }),
    )
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    await user.click(await screen.findByRole('tab', { name: 'Franjas de agenda' }))
    await user.selectOptions(await screen.findByLabelText('Ciudad de las franjas'), 'Bogotá')
    await waitFor(() => expect(ciudades).toContain('Bogotá'))
  })

  it('crea una franja nueva con todos sus datos', async () => {
    let enviado: unknown = null
    server.use(
      http.post(`${API}/agenda/franjas`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json(FRANJA, { status: 201 })
      }),
    )
    const user = await abrirFranjas()
    await user.click(screen.getByRole('button', { name: /nueva franja/i }))
    const modal = await screen.findByRole('dialog')
    await user.selectOptions(within(modal).getByLabelText('Ciudad'), 'Bogotá')
    await user.selectOptions(within(modal).getByLabelText('Modalidad'), 'preventivo')
    await user.selectOptions(within(modal).getByLabelText('Día'), 'Viernes')
    const capacidad = within(modal).getByLabelText('Capacidad (servicios simultáneos)')
    await user.clear(capacidad)
    await user.type(capacidad, '3')
    await user.click(within(modal).getByRole('button', { name: 'Guardar franja' }))
    await waitFor(() =>
      expect(enviado).toEqual({
        ciudad: 'Bogotá',
        modalidad: 'preventivo',
        dia_semana: 4,
        hora_inicio: '08:00',
        hora_fin: '12:00',
        capacidad: 3,
      }),
    )
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('explica por qué no se pudo crear la franja', async () => {
    server.use(
      http.post(`${API}/agenda/franjas`, () =>
        HttpResponse.json({ detail: 'La franja se cruza con otra existente' }, { status: 409 }),
      ),
    )
    const user = await abrirFranjas()
    await user.click(screen.getByRole('button', { name: /nueva franja/i }))
    const modal = await screen.findByRole('dialog')
    await user.selectOptions(within(modal).getByLabelText('Ciudad'), 'Bogotá')
    await user.click(within(modal).getByRole('button', { name: 'Guardar franja' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('La franja se cruza con otra existente')
  })

  it('bloquea un día para todas las ciudades y modalidades', async () => {
    let enviado: unknown = null
    server.use(
      http.post(`${API}/agenda/bloqueos`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({}, { status: 201 })
      }),
    )
    const user = await abrirFranjas()
    await user.click(screen.getByRole('button', { name: 'Bloquear un día' }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByLabelText('Fecha'), '2099-12-25')
    await user.type(within(modal).getByLabelText('Motivo'), '  Navidad ')
    await user.click(within(modal).getByRole('button', { name: 'Bloquear' }))
    await waitFor(() => expect(enviado).toEqual({ fecha: '2099-12-25', motivo: 'Navidad' }))
  })

  it('explica por qué no se pudo bloquear el día', async () => {
    server.use(
      http.post(`${API}/agenda/bloqueos`, () => HttpResponse.json({ detail: 'Ya hay servicios agendados' }, { status: 409 })),
    )
    const user = await abrirFranjas()
    await user.click(screen.getByRole('button', { name: 'Bloquear un día' }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByLabelText('Fecha'), '2099-12-25')
    await user.selectOptions(within(modal).getByLabelText('Ciudad'), 'Bogotá')
    await user.selectOptions(within(modal).getByLabelText('Modalidad'), 'virtual')
    await user.type(within(modal).getByLabelText('Motivo'), 'Capacitación')
    await user.click(within(modal).getByRole('button', { name: 'Bloquear' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Ya hay servicios agendados')
  })
})
