import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'

import { ServicioDetallePage } from './ServicioDetallePage'
import { ServiciosPage } from './ServiciosPage'
import { CUBIERTO, FAMILIA, sesionDe, TIPOS_SERVICIO, USUARIO_ADMIN } from '@/test/handlers'
import { obligacion } from '@/test/obligacion'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { ElegibilidadRead, ServicioListado, ServicioRead } from '@/types'

// Sección 12: esta pantalla se prueba con el perfil que la usa (docs/perfiles-y-permisos.md).
beforeEach(() => server.use(sesionDe('atencion_cliente')))

const API = '*/api/v1'

const SERVICIO: ServicioRead = {
  id: 's1',
  familia_id: FAMILIA.id,
  mascota_id: FAMILIA.mascotas?.[0]?.id ?? null,
  tipo_codigo: 'consulta_domiciliaria',
  tipo: 'domiciliario',
  estado: 'agendado',
  ciudad: 'Bogotá',
  programado_para: '2026-10-26T14:30:00Z',
  termina_en: '2026-10-26T15:15:00Z',
  requiere_autorizacion: false,
  autorizado: false,
  autorizado_en: null,
  pide_autorizacion_familia: false,
  familia_autorizo_en: null,
  familia_autorizo_medio: null,
  profesional_id: null,
  pendiente_origen_id: null,
  observaciones: 'Revisar oído',
  motivo_estado: null,
  created_at: '2026-10-20T15:00:00Z',
}

/** La fila del listado: el servicio con a quién se atiende. */
const FILA: ServicioListado = {
  ...SERVICIO,
  familia: { id: FAMILIA.id, titular_nombre: 'Ana Ruiz' },
  mascota: { id: SERVICIO.mascota_id!, nombre: 'Luna', especie: 'Canino' },
}

const pagina = (items: unknown[]) => ({ items, total: items.length, limit: 25, offset: 0 })

describe('ServiciosPage', () => {
  it('lista los servicios con el nombre del tipo y su estado', async () => {
    server.use(
      http.get(`${API}/servicios`, ({ request }) => {
        // Ni atrasados ni solicitudes sin fecha: solo la agenda de hoy.
        const p = new URL(request.url).searchParams
        return HttpResponse.json(pagina(p.has('abiertos') || p.get('estado') === 'solicitado' ? [] : [FILA]))
      }),
    )
    renderizar(<ServiciosPage />)
    // La fila dice a quién se atiende: la mascota en el título y la familia debajo.
    const enlace = await screen.findByRole('link', { name: 'Luna · Consulta domiciliaria' })
    expect(enlace).toHaveAttribute('href', '/panel/servicios/s1')
    const fila = enlace.closest('li')!
    expect(within(fila).getByText('Programado')).toBeInTheDocument()
    expect(within(fila).getByText('Ana Ruiz')).toBeInTheDocument()
  })

  it('filtra por estado', async () => {
    const estados: (string | null)[] = []
    server.use(
      http.get(`${API}/servicios`, ({ request }) => {
        estados.push(new URL(request.url).searchParams.get('estado'))
        return HttpResponse.json(pagina([]))
      }),
    )
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    expect(await screen.findByText(/No hay servicios programados desde hoy/)).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('Estado'), 'completado')
    await waitFor(() => expect(estados).toContain('completado'))
    expect(await screen.findByText(/Ningún servicio coincide con estos filtros/)).toBeInTheDocument()
  })

  it('agenda un servicio eligiendo familia, tipo y una franja con cupo', async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/agenda/disponibilidad`, () =>
        HttpResponse.json([
          { inicio: '2026-10-26T13:00:00Z', fin: '2026-10-26T13:45:00Z', disponibles: 0 },
          { inicio: '2026-10-26T14:00:00Z', fin: '2026-10-26T14:45:00Z', disponibles: 2 },
        ]),
      ),
      http.post(`${API}/servicios`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json(SERVICIO, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    await user.click(await screen.findByRole('button', { name: /agendar servicio/i }))
    const modal = await screen.findByRole('dialog')
    // Lo primero que se llena es la familia: el foco ya está en su búsqueda (techo 46).
    expect(within(modal).getByRole('searchbox')).toHaveFocus()
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    // Con un solo peludo ya sale elegido: cada uno tiene su plan y su cupo (unidad 13).
    expect(within(modal).getByLabelText('Mascota')).toHaveValue(FAMILIA.mascotas![0]!.id)
    await waitFor(() => expect(within(modal).getByRole('option', { name: /consulta domiciliaria/i })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByLabelText('Tipo de servicio'), 'consulta_domiciliaria')
    expect(await within(modal).findByText(CUBIERTO)).toBeInTheDocument()
    const franjas = await within(within(modal).getByRole('group', { name: 'Franja' })).findAllByRole('button', { pressed: false })
    expect(franjas[0]).toBeDisabled()
    await user.click(franjas[1]!)
    await user.click(within(modal).getByRole('button', { name: 'Agendar' }))
    await waitFor(() =>
      expect(enviado).toEqual({
        familia_id: FAMILIA.id,
        mascota_id: FAMILIA.mascotas?.[0]?.id,
        tipo_codigo: 'consulta_domiciliaria',
        inicio: '2026-10-26T14:00:00Z',
      }),
    )
  })

  it(
    'con un tipo que pide la autorización de la familia, pregunta si ya la dio y por dónde',
    obligacion('6.5-11', 'la autorizacion de la familia, con quien, cuando y medio'),
    async () => {
      let enviado: unknown = null
      server.use(
        http.get(`${API}/agenda/disponibilidad`, () =>
          HttpResponse.json([{ inicio: '2026-10-26T14:00:00Z', fin: '2026-10-26T14:30:00Z', disponibles: 2 }]),
        ),
        http.post(`${API}/servicios`, async ({ request }) => {
          enviado = await request.json()
          return HttpResponse.json(SERVICIO, { status: 201 })
        }),
      )
      const user = userEvent.setup()
      renderizar(<ServiciosPage />)
      await user.click(await screen.findByRole('button', { name: /agendar servicio/i }))
      const modal = await screen.findByRole('dialog')
      await user.type(within(modal).getByRole('searchbox'), 'Ana')
      await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
      await waitFor(() => expect(within(modal).getByRole('option', { name: /vacunación/i })).toBeInTheDocument())
      // La consulta no la pide: no se pregunta.
      await user.selectOptions(within(modal).getByLabelText('Tipo de servicio'), 'consulta_domiciliaria')
      expect(within(modal).queryByLabelText('Autorización de la familia')).not.toBeInTheDocument()
      await user.selectOptions(within(modal).getByLabelText('Tipo de servicio'), 'vacunacion')
      // Sin respuesta todavía, queda esperando: el botón lo dice.
      expect(within(modal).getByLabelText('Autorización de la familia')).toHaveValue('')
      const [franja] = await within(within(modal).getByRole('group', { name: 'Franja' })).findAllByRole('button', { pressed: false })
      await user.click(franja!)
      expect(within(modal).getByRole('button', { name: 'Dejar esperando autorización' })).toBeInTheDocument()
      await user.selectOptions(within(modal).getByLabelText('Autorización de la familia'), 'whatsapp')
      await user.click(within(modal).getByRole('button', { name: 'Agendar' }))
      await waitFor(() =>
        expect(enviado).toEqual({
          familia_id: FAMILIA.id,
          mascota_id: FAMILIA.mascotas![0]!.id,
          tipo_codigo: 'vacunacion',
          inicio: '2026-10-26T14:00:00Z',
          autorizacion_familia: { medio: 'whatsapp' },
        }),
      )
    },
  )

  it('en la zona céntrica avisa a quien agenda sin impedirlo', obligacion('6.5-06', 'la atención según el municipio'), async () => {
    const aviso = 'En Copacabana se va a domicilio solo en la zona céntrica y con cita programada: confirma que la dirección está allí.'
    server.use(
      http.get(`${API}/servicios/elegibilidad`, () => HttpResponse.json({ elegible: true, motivos: [], desde: null, aviso: CUBIERTO, avisos: [aviso], en_su_lugar: null })),
      http.get(`${API}/agenda/disponibilidad`, () => HttpResponse.json([])),
    )
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    await user.click(await screen.findByRole('button', { name: /agendar servicio/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    await waitFor(() => expect(within(modal).getByRole('option', { name: /consulta domiciliaria/i })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByLabelText('Tipo de servicio'), 'consulta_domiciliaria')
    expect(await within(modal).findByText(CUBIERTO)).toBeInTheDocument()
    expect(within(modal).getByText(aviso)).toBeInTheDocument()
  })

  it('los de administración administran las franjas de agenda', async () => {
    server.use(
      sesionDe('administracion'),
      http.get(`${API}/agenda/franjas`, () =>
        HttpResponse.json([
          { id: 'f1', ciudad: 'Bogotá', modalidad: 'domiciliario', dia_semana: 0, hora_inicio: '08:00:00', hora_fin: '12:00:00', capacidad: 2, activa: true },
        ]),
      ),
    )
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    await user.click(await screen.findByRole('tab', { name: 'Franjas de agenda' }))
    expect(await screen.findByText('Lunes')).toBeInTheDocument()
    expect(screen.getByText('08:00 – 12:00')).toBeInTheDocument()
  })

  it('un médico no ve la pestaña de franjas', async () => {
    server.use(http.get(`${API}/auth/me`, () => HttpResponse.json({ ...USUARIO_ADMIN, rol: 'medico', perfiles: ['medico'] })))
    renderizar(<ServiciosPage />)
    await screen.findByRole('tab', { name: 'Pendientes' })
    await waitFor(() => expect(screen.queryByRole('tab', { name: 'Franjas de agenda' })).not.toBeInTheDocument())
  })
})

describe('ServicioDetallePage', () => {
  function abrir() {
    return renderizar(
      <Routes>
        <Route path="/panel/servicios/:id" element={<ServicioDetallePage />} />
      </Routes>,
      { ruta: '/panel/servicios/s1' },
    )
  }

  it('ofrece sólo las transiciones permitidas desde el estado actual', async () => {
    server.use(http.get(`${API}/servicios/s1`, () => HttpResponse.json(SERVICIO)))
    abrir()
    expect(await screen.findByRole('heading', { name: 'Consulta domiciliaria' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Salir en ruta' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Iniciar atención' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Completar servicio' })).not.toBeInTheDocument()
  })

  it('inicia la atención', async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/servicios/s1`, () => HttpResponse.json(SERVICIO)),
      http.post(`${API}/servicios/s1/estado`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'en_atencion' })
      }),
    )
    const user = userEvent.setup()
    abrir()
    await user.click(await screen.findByRole('button', { name: 'Iniciar atención' }))
    await waitFor(() => expect(enviado).toEqual({ estado: 'en_atencion' }))
  })

  it('durante la atención registra los pasos con sus campos', async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/servicios/s1`, () => HttpResponse.json({ ...SERVICIO, estado: 'en_atencion' })),
      http.put(`${API}/servicios/s1/pasos/valoracion`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ paso_codigo: 'valoracion', datos: {}, completado_por_id: null, created_at: '' })
      }),
    )
    const user = userEvent.setup()
    abrir()
    const pasos = await screen.findByRole('heading', { name: 'Pasos de la atención' })
    const tarjeta = pasos.closest('section')!
    // En atención, la ficha abre en el primer paso que falta: no hay que buscarlo.
    await user.type(await within(tarjeta).findByLabelText('Hallazgos'), 'Otitis leve')
    await user.click(within(tarjeta).getByRole('button', { name: 'Guardar paso' }))
    await waitFor(() => expect(enviado).toEqual({ datos: { hallazgos: 'Otitis leve' } }))
  })

  it('cancela con motivo', async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/servicios/s1`, () => HttpResponse.json(SERVICIO)),
      http.post(`${API}/servicios/s1/estado`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'cancelado' })
      }),
    )
    const user = userEvent.setup()
    abrir()
    await user.click(await screen.findByRole('button', { name: 'Cancelar servicio' }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByLabelText('Motivo de la cancelación'), 'La familia viaja')
    await user.click(within(modal).getByRole('button', { name: 'Confirmar cancelación' }))
    // Sin aviso que aplique (el handler por defecto), no lo pide.
    await waitFor(() => expect(enviado).toEqual({ estado: 'cancelado', motivo: 'La familia viaja', avisar_familia: false }))
  })

  it('muestra el error del servidor al cambiar de estado', async () => {
    server.use(
      http.get(`${API}/servicios/s1`, () => HttpResponse.json(SERVICIO)),
      http.post(`${API}/servicios/s1/estado`, () =>
        HttpResponse.json({ detail: 'Faltan pasos obligatorios' }, { status: 422 }),
      ),
    )
    const user = userEvent.setup()
    abrir()
    await user.click(await screen.findByRole('button', { name: 'Salir en ruta' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Faltan pasos obligatorios')
  })

  it('agrega un pendiente que requiere autorización', async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/servicios/s1`, () => HttpResponse.json(SERVICIO)),
      http.post(`${API}/servicios/s1/pendientes`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({}, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    abrir()
    await user.click(await screen.findByRole('button', { name: 'Agregar pendiente' }))
    await user.type(screen.getByLabelText('Qué queda pendiente'), 'Examen de sangre')
    await user.click(screen.getByRole('button', { name: 'Guardar pendiente' }))
    await waitFor(() => expect(enviado).toEqual({ descripcion: 'Examen de sangre', requiere_autorizacion: true }))
  })
})

// Unidad 13 (composición y textos decididos con el usuario el 2026-12-25): el aviso del plan va bajo el día y
// cambia con él. Antes se preguntaba sin la fecha, y con diciembre gastado decía que no a una cita de febrero.
describe('lo que cubre el plan, el día de la cita', () => {
  const [GASTADO, CON_CUPO] = ['2099-01-15', '2099-02-01']
  const SIN_CUPO = 'Luna ya gastó el cupo de Consulta médica de enero de 2099 (1 por mes). Vuelve a tener cupo el 1 de febrero de 2099.'
  const EN_FEBRERO = 'El plan de Luna lo cubre. Le queda 1 de 1 en febrero de 2099.'

  async function elegirDia(dia: string) {
    const preguntas: URLSearchParams[] = []
    const solicitudes: unknown[] = []
    server.use(
      http.get(`${API}/servicios/elegibilidad`, ({ request }) => {
        const params = new URL(request.url).searchParams
        preguntas.push(params)
        const gastado = (params.get('para') ?? '').startsWith('2099-01')
        return HttpResponse.json({
          elegible: !gastado,
          motivos: gastado ? ['Luna ya gastó el cupo de Consulta médica de enero de 2099 (1 por mes)'] : [],
          desde: gastado ? CON_CUPO : null,
          aviso: gastado ? SIN_CUPO : EN_FEBRERO,
          avisos: [],
          en_su_lugar: null,
        })
      }),
      http.get(`${API}/agenda/disponibilidad`, ({ request }) => {
        const fecha = new URL(request.url).searchParams.get('fecha')
        return HttpResponse.json([{ inicio: `${fecha}T14:00:00Z`, fin: `${fecha}T14:45:00Z`, disponibles: 2 }])
      }),
      http.post(`${API}/servicios/solicitudes`, async ({ request }) => {
        solicitudes.push(await request.json())
        return HttpResponse.json(SERVICIO, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    await user.click(await screen.findByRole('button', { name: /agendar servicio/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    await waitFor(() => expect(within(modal).getByRole('option', { name: /consulta domiciliaria/i })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByLabelText('Tipo de servicio'), 'consulta_domiciliaria')
    fireEvent.change(within(modal).getByLabelText('Día'), { target: { value: dia } })
    return { user, modal, preguntas, solicitudes }
  }

  it('pregunta por el día elegido y por la hora de la franja', obligacion('6.5-06', 'el panel pregunta por la fecha de la cita'), async () => {
    const { user, modal, preguntas } = await elegirDia(CON_CUPO)
    expect(await within(modal).findByText(EN_FEBRERO)).toBeInTheDocument()
    expect(preguntas.at(-1)?.get('para')).toBe(`${CON_CUPO}T23:59:00`)
    const [franja] = await within(await within(modal).findByRole('group', { name: 'Franja' })).findAllByRole('button')
    await user.click(franja!)
    // La hora también cuenta: el día en que vuelve la cobertura, solo desde esa hora (respuesta 48 de TIMU).
    await waitFor(() => expect(preguntas.at(-1)?.get('para')).toBe(`${CON_CUPO}T14:00:00Z`))
    await waitFor(() => expect(within(modal).getByRole('button', { name: 'Agendar' })).toBeEnabled())
  })

  it('en un mes gastado no enseña franjas, dice desde cuándo y lleva a ese día', obligacion('6.5-06', 'el panel pregunta por la fecha de la cita'), async () => {
    const { user, modal } = await elegirDia(GASTADO)
    const aviso = (await within(modal).findByText(SIN_CUPO)).closest('[role="status"]')
    // Ese día no se puede, pero no es un error: hay otro (el rojo solo dice error, peligro o destruir).
    expect(aviso).toHaveClass('aviso-alerta')
    expect(within(modal).queryByRole('group', { name: 'Franja' })).not.toBeInTheDocument()
    expect(within(modal).getByRole('button', { name: 'Agendar' })).toBeDisabled()
    await user.click(within(modal).getByRole('button', { name: 'Ir al 1 de febrero de 2099' }))
    const dia = within(modal).getByLabelText('Día')
    expect(dia).toHaveValue(CON_CUPO)
    // El botón que se pulsó desaparece: el foco va al día, que acaba de cambiar (WCAG 2.4.3).
    expect(dia).toHaveFocus()
    expect(await within(modal).findByText(EN_FEBRERO)).toBeInTheDocument()
    expect(await within(modal).findByRole('group', { name: 'Franja' })).toBeInTheDocument()
  })

  it('registrada como solicitud desde ese día, lo lleva y sigue diciendo por qué', obligacion('6.5-03', 'pedir un día sin cupo'), async () => {
    const { user, modal, solicitudes } = await elegirDia(GASTADO)
    await user.click(await within(modal).findByRole('button', { name: 'Registrarla como solicitud' }))
    expect(within(modal).getByText(SIN_CUPO)).toBeInTheDocument()
    await user.selectOptions(within(modal).getByLabelText('¿Por dónde lo pidió?'), 'whatsapp')
    await user.click(within(modal).getByRole('button', { name: 'Registrar solicitud' }))
    await waitFor(() =>
      expect(solicitudes).toEqual([
        { familia_id: FAMILIA.id, mascota_id: FAMILIA.mascotas![0]!.id, tipo_codigo: 'consulta_domiciliaria', canal: 'whatsapp', fecha: GASTADO },
      ]),
    )
  })

  it('si no se puede consultar el plan lo dice, y no deja agendar a ciegas', obligacion('6.5-06', 'el panel pregunta por la fecha de la cita'), async () => {
    const { user, modal } = await elegirDia(CON_CUPO)
    await within(modal).findByText(EN_FEBRERO)
    let caida = true
    server.use(
      http.get(`${API}/servicios/elegibilidad`, () =>
        caida
          ? new HttpResponse(null, { status: 503 })
          : HttpResponse.json({ elegible: true, motivos: [], desde: null, aviso: EN_FEBRERO, avisos: [], en_su_lugar: null }),
      ),
    )
    const [franja] = await within(await within(modal).findByRole('group', { name: 'Franja' })).findAllByRole('button')
    await user.click(franja!)
    expect(await within(modal).findByRole('alert')).toHaveTextContent('No fue posible consultar el plan.')
    expect(within(modal).queryByText(EN_FEBRERO)).not.toBeInTheDocument()
    expect(within(modal).getByRole('button', { name: 'Agendar' })).toBeDisabled()
    caida = false
    await user.click(within(modal).getByRole('button', { name: 'Reintentar' }))
    expect(within(modal).getByLabelText('Día')).toHaveFocus()
    expect(await within(modal).findByText(EN_FEBRERO)).toBeInTheDocument()
    expect(within(modal).getByRole('button', { name: 'Agendar' })).toBeEnabled()
  })

  it('el día en que vuelve la cobertura, una hora anterior no manda al mismo día', obligacion('6.5-06', 'el panel pregunta por la fecha de la cita'), async () => {
    const { user, modal } = await elegirDia(CON_CUPO)
    await within(modal).findByText(EN_FEBRERO)
    const aviso = 'La cobertura vuelve el domingo 1 de febrero a las 3:00 p. m.: se puede agendar desde entonces.'
    server.use(
      http.get(`${API}/servicios/elegibilidad`, () => HttpResponse.json({ elegible: false, motivos: ['x'], desde: CON_CUPO, aviso, avisos: [], en_su_lugar: null })),
    )
    const [franja] = await within(await within(modal).findByRole('group', { name: 'Franja' })).findAllByRole('button')
    await user.click(franja!)
    expect(await within(modal).findByText(aviso)).toBeInTheDocument()
    // Basta otra franja de ese día, que sigue a la vista.
    expect(within(modal).getByRole('group', { name: 'Franja' })).toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: /^Ir al/ })).not.toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: 'Registrarla como solicitud' })).not.toBeInTheDocument()
    expect(within(modal).getByRole('button', { name: 'Agendar' })).toBeDisabled()
  })

  it.each([
    ['vacío', '', 'Elige el día para ver los cupos.'],
    ['pasado', '2020-01-15', null],
  ])('con el día %s no pregunta ni dice nada del plan', async (_, dia, pide) => {
    const { modal, preguntas } = await elegirDia(CON_CUPO)
    await within(modal).findByText(EN_FEBRERO)
    const antes = preguntas.length
    fireEvent.change(within(modal).getByLabelText('Día'), { target: { value: dia } })
    await waitFor(() => expect(within(modal).queryByText(EN_FEBRERO)).not.toBeInTheDocument())
    if (pide) expect(within(modal).getByText(pide)).toBeInTheDocument()
    expect(preguntas).toHaveLength(antes)
    expect(within(modal).getByRole('button', { name: 'Agendar' })).toBeDisabled()
  })

  it('con varios peludos hay que decir cuál: cada uno tiene su plan y su cupo', obligacion('6.5-04'), async () => {
    const dos = { ...FAMILIA, mascotas: [FAMILIA.mascotas![0]!, { ...FAMILIA.mascotas![0]!, id: 'm-max', nombre: 'Max' }] }
    server.use(http.get(`${API}/familias`, () => HttpResponse.json({ items: [dos], total: 1, limit: 10, offset: 0 })))
    const { user, modal, preguntas } = await elegirDia(CON_CUPO)
    const mascota = within(modal).getByLabelText('Mascota')
    expect(mascota).toHaveValue('')
    expect(within(modal).getByRole('option', { name: 'Elige la mascota' })).toBeInTheDocument()
    expect(within(modal).queryByRole('option', { name: 'Toda la familia' })).not.toBeInTheDocument()
    expect(preguntas).toHaveLength(0)
    await user.selectOptions(mascota, 'Max')
    await waitFor(() => expect(preguntas.at(-1)?.get('mascota_id')).toBe('m-max'))
  })
})

describe('la solicitud sin fecha (unidad 8b)', () => {
  /** Familia, mascota y tipo en el modal de agendar, con la elegibilidad que se le pase. */
  async function abrirModal(elegibilidad: ElegibilidadRead = { elegible: true, motivos: [], desde: null, aviso: CUBIERTO, avisos: [], en_su_lugar: null }) {
    server.use(
      http.get(`${API}/servicios/elegibilidad`, () => HttpResponse.json(elegibilidad)),
      http.get(`${API}/agenda/disponibilidad`, () => HttpResponse.json([])),
    )
    const user = userEvent.setup()
    renderizar(<ServiciosPage />)
    await user.click(await screen.findByRole('button', { name: /agendar servicio/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    await user.selectOptions(within(modal).getByLabelText('Mascota'), 'Luna')
    await waitFor(() => expect(within(modal).getByRole('option', { name: /consulta domiciliaria/i })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByLabelText('Tipo de servicio'), 'consulta_domiciliaria')
    return { user, modal }
  }

  it('registra lo que la familia pide sin fecha, con el canal por el que llegó', obligacion('6.5-03'), async () => {
    let enviado: unknown = null
    server.use(
      http.post(`${API}/servicios/solicitudes`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'solicitado', programado_para: null }, { status: 201 })
      }),
    )
    const { user, modal } = await abrirModal()
    await user.click(within(modal).getByRole('button', { name: 'Sin fecha todavía' }))
    expect(within(modal).getByRole('button', { name: 'Sin fecha todavía' })).toHaveAttribute('aria-pressed', 'true')
    // Sin fecha no hay día ni franja, y toda la familia no vale: la solicitud es de un peludo.
    expect(within(modal).queryByLabelText('Día')).not.toBeInTheDocument()
    expect(within(modal).queryByText('Franja')).not.toBeInTheDocument()
    expect(within(modal).queryByRole('option', { name: 'Toda la familia' })).not.toBeInTheDocument()
    await user.selectOptions(within(modal).getByLabelText('¿Por dónde lo pidió?'), 'llamada')
    await user.type(within(modal).getByLabelText('Observaciones (opcional)'), 'Mejor en las mañanas')
    await user.click(within(modal).getByRole('button', { name: 'Registrar solicitud' }))
    await waitFor(() =>
      expect(enviado).toEqual({
        familia_id: FAMILIA.id,
        mascota_id: FAMILIA.mascotas?.[0]?.id,
        tipo_codigo: 'consulta_domiciliaria',
        canal: 'llamada',
        observaciones: 'Mejor en las mañanas',
      }),
    )
  })

  it('la consulta en una aliada se registra sin fecha: la cita la da la clínica', obligacion('6.5-03', 'la consulta en una aliada'), async () => {
    let enviado: unknown = null
    const domiciliaria = TIPOS_SERVICIO[0]!
    server.use(
      http.get(`${API}/catalogos/tipos-servicio`, () =>
        HttpResponse.json([...TIPOS_SERVICIO, { ...domiciliaria, codigo: 'consulta_aliada', nombre: 'Consulta en clínica aliada', modalidad: 'aliada', pasos: [] }]),
      ),
      http.post(`${API}/servicios/solicitudes`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'solicitado', programado_para: null }, { status: 201 })
      }),
    )
    const { user, modal } = await abrirModal()
    await user.selectOptions(within(modal).getByLabelText('Tipo de servicio'), 'consulta_aliada')
    expect(within(modal).getByText('La cita la da la clínica aliada, así que queda como solicitud y se remite desde su ficha.')).toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: 'Con fecha' })).not.toBeInTheDocument()
    expect(within(modal).queryByLabelText('Día')).not.toBeInTheDocument()
    await user.selectOptions(within(modal).getByLabelText('¿Por dónde lo pidió?'), 'whatsapp')
    await user.click(within(modal).getByRole('button', { name: 'Registrar solicitud' }))
    await waitFor(() => expect(enviado).toMatchObject({ tipo_codigo: 'consulta_aliada', canal: 'whatsapp' }))
  })

  it('donde la consulta en la clínica es en una aliada, pasa a ese tipo en vez de registrar la que no se puede', obligacion('6.5-10', 'la consulta en una aliada, en el panel'), async () => {
    const aliada = { ...TIPOS_SERVICIO[0]!, codigo: 'consulta_aliada', nombre: 'Consulta en clínica aliada', modalidad: 'aliada', pasos: [] }
    server.use(http.get(`${API}/catalogos/tipos-servicio`, () => HttpResponse.json([...TIPOS_SERVICIO, aliada])))
    const { user, modal } = await abrirModal({
      elegible: false,
      desde: null,
      aviso: 'En Bogotá, la consulta en clínica es en una clínica aliada. Regístrala como Consulta en clínica aliada.',
      motivos: ['En Bogotá, la consulta en clínica es en una clínica aliada. Regístrala como Consulta en clínica aliada'],
      avisos: [],
      en_su_lugar: { codigo: 'consulta_aliada', nombre: 'Consulta en clínica aliada' },
    })
    const pasar = await within(modal).findByRole('button', { name: 'Pasar a Consulta en clínica aliada' })
    // Su plan sí la da, en la aliada: no se dice que no está cubierta.
    expect(within(modal).queryByText(/No está cubierto/)).not.toBeInTheDocument()
    await user.click(pasar)
    expect(within(modal).queryByRole('button', { name: 'Registrarla como solicitud' })).not.toBeInTheDocument()
    expect(within(modal).getByLabelText('Tipo de servicio')).toHaveValue('consulta_aliada')
    // Una hora de atención es de la agenda de TIMU: de una aliada no se dice.
    expect(within(modal).getByRole('option', { name: 'Consulta en clínica aliada' })).toBeInTheDocument()
    await waitFor(() => expect(within(modal).getByLabelText('¿Por dónde lo pidió?')).toHaveFocus())
  })

  it('si el plan no lo cubre, ofrece registrarla como solicitud', obligacion('6.5-03'), async () => {
    const { user, modal } = await abrirModal({ elegible: false, motivos: ['El plan Mi Amigo Fiel no incluye Consulta domiciliaria'], desde: null, aviso: 'No está cubierto: El plan Mi Amigo Fiel no incluye Consulta domiciliaria.', avisos: [], en_su_lugar: null })
    expect(await within(modal).findByText(/No está cubierto: El plan Mi Amigo Fiel no incluye/)).toBeInTheDocument()
    await user.click(within(modal).getByRole('button', { name: 'Registrarla como solicitud' }))
    expect(within(modal).getByRole('button', { name: 'Sin fecha todavía' })).toHaveAttribute('aria-pressed', 'true')
    // El botón pulsado ya no está: el foco va al siguiente dato que falta, no al principio (WCAG 2.4.3).
    await waitFor(() => expect(within(modal).getByLabelText('¿Por dónde lo pidió?')).toHaveFocus())
    // Ya se puede registrar: el aviso deja de ser un error.
    expect(within(modal).getByText(/No está cubierto/).closest('div')).toHaveClass('aviso-alerta')
    expect(within(modal).getByRole('button', { name: 'Registrar solicitud' })).toBeInTheDocument()
  })

  it('las solicitudes sin fecha van arriba de la agenda, donde no se pierden', obligacion('6.5-03'), async () => {
    const pedida: ServicioListado = { ...FILA, id: 'sol1', estado: 'solicitado', programado_para: null, termina_en: null }
    server.use(
      http.get(`${API}/servicios`, ({ request }) => {
        const params = new URL(request.url).searchParams
        return HttpResponse.json(pagina(params.get('estado') === 'solicitado' ? [pedida] : params.has('abiertos') ? [] : [FILA]))
      }),
    )
    renderizar(<ServiciosPage />)
    const grupo = (await screen.findByText(/Solicitudes sin fecha/)).closest('li')!
    expect(await within(grupo).findByRole('link', { name: 'Luna · Consulta domiciliaria' })).toHaveAttribute('href', '/panel/servicios/sol1')
    // Cuánto lleva esperando: la fecha en que se pidió (lo que ordena una cola).
    expect(within(grupo).getByText('Pedida el 20 oct')).toBeInTheDocument()
    expect(within(grupo).getByText('1')).toBeInTheDocument()
  })
})
