import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ServicioDetallePage } from './ServicioDetallePage'
import { CUBIERTO, FAMILIA, sesionDe, TIPOS_SERVICIO, USUARIO_ADMIN } from '@/test/handlers'
import { obligacion } from '@/test/obligacion'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { ServicioRead } from '@/types'

// Sección 12: esta pantalla se prueba con el perfil que la usa (docs/perfiles-y-permisos.md).
beforeEach(() => server.use(sesionDe('administracion')))

const API = '*/api/v1'

const SERVICIO: ServicioRead = {
  id: 's1',
  familia_id: FAMILIA.id,
  mascota_id: FAMILIA.mascotas![0]!.id,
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
  observaciones: null,
  motivo_estado: null,
  created_at: '2026-10-20T15:00:00Z',
}

function abrir(cambios: Partial<ServicioRead> = {}, ruta = '/panel/servicios/s1', conMemoria = false) {
  server.use(http.get(`${API}/servicios/s1`, () => HttpResponse.json({ ...SERVICIO, ...cambios })))
  renderizar(
    <Routes>
      <Route path="/panel/servicios/:id" element={<ServicioDetallePage />} />
    </Routes>,
    { ruta, conMemoria },
  )
  return userEvent.setup()
}

/** A las 9, todos los días. */
const franjasDeCadaDia = http.get(`${API}/agenda/disponibilidad`, ({ request }) => {
  const fecha = new URL(request.url).searchParams.get('fecha')
  return HttpResponse.json([{ inicio: `${fecha}T14:00:00Z`, fin: `${fecha}T14:45:00Z`, disponibles: 1 }])
})

const verdes = () => document.querySelectorAll('.ficha-abierta .btn-primario')

const tarjetaPasos = async () => (await screen.findByRole('heading', { name: 'Pasos de la atención' })).closest('section')!

describe('ficha del servicio', () => {
  it('muestra familia, mascota, observaciones y el motivo del último cambio', async () => {
    abrir({ observaciones: 'Perro nervioso', motivo_estado: 'Reprogramado por lluvia' })
    expect(await screen.findByRole('link', { name: 'Ana Ruiz' })).toHaveAttribute('href', `/panel/familias/${FAMILIA.id}`)
    expect(await screen.findByText(/^Luna \(/)).toBeInTheDocument()
    expect(screen.getByText('Perro nervioso')).toBeInTheDocument()
    expect(screen.getByText('Motivo del último cambio: Reprogramado por lluvia')).toBeInTheDocument()
    // Sin autorización que pedir, la ficha no habla de ella.
    expect(within(screen.getByRole('region', { name: 'Servicio abierto' })).queryByText(/autoriza/i)).not.toBeInTheDocument()
  })

  it('con un servicio abierto, las pestañas de Servicios siguen a la vista', async () => {
    abrir()
    expect(await screen.findByRole('tab', { name: 'Servicios' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Pendientes' })).toBeInTheDocument()
  })

  it('un servicio para toda la familia lo dice', async () => {
    abrir({ mascota_id: null })
    expect(await screen.findByText(/^Toda la familia/)).toBeInTheDocument()
  })

  it('un servicio cerrado no ofrece acciones', async () => {
    abrir({ estado: 'completado' })
    expect(await screen.findByText('El servicio ya está cerrado.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cancelar servicio' })).not.toBeInTheDocument()
  })

  it('avisa si el servicio no existe', async () => {
    server.use(http.get(`${API}/servicios/s1`, () => HttpResponse.json({ detail: 'Servicio no encontrado' }, { status: 404 })))
    renderizar(
      <Routes>
        <Route path="/panel/servicios/:id" element={<ServicioDetallePage />} />
      </Routes>,
      { ruta: '/panel/servicios/s1' },
    )
    expect(await screen.findByRole('alert')).toHaveTextContent('No fue posible cargar el servicio. Servicio no encontrado')
  })
})

describe('autorización', () => {
  it('quien es clínico autoriza un servicio pendiente', async () => {
    let autorizado = false
    server.use(
      sesionDe('medico'),
      http.post(`${API}/servicios/s1/autorizar`, () => {
        autorizado = true
        return HttpResponse.json({ ...SERVICIO, autorizado: true })
      }),
    )
    const user = abrir({ estado: 'pendiente_autorizacion', requiere_autorizacion: true })
    const autorizaciones = await screen.findByRole('region', { name: 'Autorizaciones' })
    expect(within(autorizaciones).getByText('Falta')).toBeInTheDocument()
    await user.click(within(autorizaciones).getByRole('button', { name: 'Autorizar como profesional' }))
    await waitFor(() => expect(autorizado).toBe(true))
  })

  it(
    'lo que espera autorización no se programa sin ella: sin «Confirmar agenda», solo autorizar o cancelar',
    obligacion('6.6-09', 'el grafo no deja programar sin autorizar'),
    async () => {
      server.use(sesionDe('medico'))
      abrir({ estado: 'pendiente_autorizacion', requiere_autorizacion: true })
      expect(await screen.findByRole('button', { name: 'Autorizar como profesional' })).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Confirmar agenda' })).not.toBeInTheDocument()
      expect(screen.getByRole('button', { name: 'Cancelar servicio' })).toBeInTheDocument()
    },
  )

  it('explica por qué no se pudo autorizar', async () => {
    server.use(
      sesionDe('medico'),
      http.post(`${API}/servicios/s1/autorizar`, () => HttpResponse.json({ detail: 'Solo el médico autoriza' }, { status: 403 })),
    )
    const user = abrir({ estado: 'pendiente_autorizacion', requiere_autorizacion: true })
    await user.click(await screen.findByRole('button', { name: 'Autorizar como profesional' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Solo el médico autoriza')
  })

  it('ya autorizado muestra cuándo, y quien no es clínico no autoriza', async () => {
    server.use(http.get(`${API}/auth/me`, () => HttpResponse.json({ ...USUARIO_ADMIN, rol: 'comercial', perfiles: ['comercial'] })))
    abrir({ requiere_autorizacion: true, autorizado: true, autorizado_en: '2026-10-25T10:00:00Z' })
    expect(await screen.findByText('Autorizó el 25 oct')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Autorizar como profesional' })).not.toBeInTheDocument()
  })

  // Unidad 7 (problema de diseño 9): la de la familia la registra quien agenda, con su medio.
  it(
    'registra la autorización de la familia con su medio',
    obligacion('6.5-11'),
    async () => {
      let enviado: unknown = null
      server.use(
        sesionDe('atencion_cliente'),
        http.post(`${API}/servicios/s1/autorizacion-familia`, async ({ request }) => {
          enviado = await request.json()
          return HttpResponse.json({ ...SERVICIO, estado: 'agendado' })
        }),
      )
      const user = abrir({ estado: 'pendiente_autorizacion', pide_autorizacion_familia: true })
      const autorizaciones = await screen.findByRole('region', { name: 'Autorizaciones' })
      // El tipo no pide la del profesional: lo dice, sin botones.
      expect(within(autorizaciones).getByText('No la pide este tipo')).toBeInTheDocument()
      await user.click(within(autorizaciones).getByRole('button', { name: 'Registrar la autorización de la familia' }))
      const modal = await screen.findByRole('dialog', { name: 'La familia lo autorizó' })
      await user.selectOptions(within(modal).getByLabelText('Por dónde respondió'), 'llamada')
      await user.click(within(modal).getByRole('button', { name: 'Registrar autorización' }))
      await waitFor(() => expect(enviado).toEqual({ aprobado: true, medio: 'llamada' }))
    },
  )

  it('registra que la familia no lo autorizó, con su motivo', obligacion('6.10-09', 'la familia no autoriza el servicio'), async () => {
    let enviado: unknown = null
    server.use(
      sesionDe('atencion_cliente'),
      http.post(`${API}/servicios/s1/autorizacion-familia`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'no_autorizado', motivo_estado: 'Ya la vacunaron' })
      }),
    )
    const user = abrir({ estado: 'pendiente_autorizacion', pide_autorizacion_familia: true })
    await user.click(await screen.findByRole('button', { name: 'La familia no lo autorizó' }))
    const modal = await screen.findByRole('dialog', { name: 'La familia no lo autorizó' })
    await user.type(within(modal).getByLabelText('Por qué no lo autorizó'), 'Ya la vacunaron')
    await user.click(within(modal).getByRole('button', { name: 'Registrar que no lo autorizó' }))
    await waitFor(() => expect(enviado).toEqual({ aprobado: false, medio: 'whatsapp', motivo: 'Ya la vacunaron' }))
  })

  it('el profesional no lo autoriza, con su motivo', async () => {
    let enviado: unknown = null
    server.use(
      sesionDe('medico'),
      http.post(`${API}/servicios/s1/no-autorizar`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'no_autorizado' })
      }),
    )
    const user = abrir({ estado: 'pendiente_autorizacion', requiere_autorizacion: true })
    await user.click(await screen.findByRole('button', { name: 'No autorizar como profesional' }))
    const modal = await screen.findByRole('dialog', { name: 'No autorizar el servicio' })
    await user.type(within(modal).getByLabelText('Motivo'), 'No es seguro con su tratamiento')
    await user.click(within(modal).getByRole('button', { name: 'No autorizar' }))
    await waitFor(() => expect(enviado).toEqual({ motivo: 'No es seguro con su tratamiento' }))
  })

  it('mientras espera, la fecha es una propuesta sin cupo tomado', obligacion('6.5-02', 'la fecha propuesta no ocupa cupo'), async () => {
    abrir({ estado: 'pendiente_autorizacion', pide_autorizacion_familia: true })
    expect(await screen.findByText(/^Propuesta: .*\(sin cupo tomado\)$/)).toBeInTheDocument()
  })

  it('lo autorizado sin cupo en su fecha se programa en otra franja con cupo, sin motivo', async () => {
    let enviado: unknown = null
    server.use(
      sesionDe('atencion_cliente'),
      http.get(`${API}/agenda/disponibilidad`, () =>
        HttpResponse.json([{ inicio: '2026-10-28T15:00:00Z', fin: '2026-10-28T15:45:00Z', disponibles: 1 }]),
      ),
      http.post(`${API}/servicios/s1/programar`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'agendado' })
      }),
    )
    const user = abrir({ estado: 'autorizado', pide_autorizacion_familia: true, familia_autorizo_en: '2026-10-25T10:00:00Z', familia_autorizo_medio: 'whatsapp' })
    expect(await screen.findByText('Autorizó el 25 oct, por WhatsApp')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Programar' }))
    const modal = await screen.findByRole('dialog', { name: 'Programar servicio' })
    // Ya tiene sus autorizaciones: no vuelve a preguntar por la de la familia.
    expect(within(modal).queryByLabelText('Autorización de la familia')).not.toBeInTheDocument()
    await user.click(await within(modal).findByRole('button', { name: /10:00/ }))
    await user.click(within(modal).getByRole('button', { name: 'Programar' }))
    await waitFor(() => expect(enviado).toEqual({ inicio: '2026-10-28T15:00:00Z' }))
  })
})

describe('reprogramar', () => {
  // Con la cita del 26 de octubre por delante, la ventana se abre en su día.
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-10-20T15:00:00Z'))
    server.use(franjasDeCadaDia)
  })
  afterEach(() => vi.useRealTimers())

  // Unidad 13 (composición y textos decididos con el usuario el 2026-12-25): el equipo sabe qué cupo gasta
  // antes de moverla, y a un mes gastado puede seguir, sabiéndolo.
  async function moverA(dia: string, aviso: { puede: boolean; sin_cupo: boolean; aviso: string | null; desde: string | null }, conMemoria = false) {
    const enviados: unknown[] = []
    server.use(
      http.get(`${API}/servicios/s1/aviso-al-reprogramar`, ({ request }) =>
        HttpResponse.json(
          new URL(request.url).searchParams.get('para')?.startsWith(dia) ? aviso : { puede: true, sin_cupo: false, aviso: null, desde: null },
        ),
      ),
      http.post(`${API}/servicios/s1/reprogramar`, async ({ request }) => {
        enviados.push(await request.json())
        return HttpResponse.json(SERVICIO)
      }),
    )
    const user = abrir({}, undefined, conMemoria)
    await user.click(await screen.findByRole('button', { name: 'Reprogramar' }))
    const modal = await screen.findByRole('dialog', { name: 'Reprogramar servicio' })
    // En su propio mes no gasta otro cupo: no dice nada.
    expect(within(modal).getByLabelText('Día')).toHaveValue('2026-10-26')
    expect(within(modal).queryByRole('status')).not.toBeInTheDocument()
    fireEvent.change(within(modal).getByLabelText('Día'), { target: { value: dia } })
    return { user, modal, enviados }
  }

  it('a otro mes con cupo dice cuál gasta y cuál libera', obligacion('6.5-06', 'lo que pasa con el cupo al mover una cita'), async () => {
    const { user, modal, enviados } = await moverA('2026-11-03', { puede: true, sin_cupo: false, aviso: 'Gasta un cupo de noviembre y libera uno de octubre.', desde: null })
    expect(await within(modal).findByRole('status')).toHaveTextContent('Gasta un cupo de noviembre y libera uno de octubre.')
    await user.click(await within(modal).findByRole('button', { name: /9:00/ }))
    await user.type(within(modal).getByLabelText('Motivo'), 'Lluvia')
    await user.click(within(modal).getByRole('button', { name: 'Reprogramar' }))
    await waitFor(() => expect(enviados).toEqual([{ inicio: '2026-11-03T14:00:00Z', motivo: 'Lluvia' }]))
  })

  it('a un mes gastado lo dice, y el botón también: se mueve sabiéndolo', obligacion('6.5-06', 'lo que pasa con el cupo al mover una cita'), async () => {
    const aviso = 'Luna ya gastó el cupo de Consulta médica de noviembre (1 por mes). Si la mueves aquí, tendrá 2 ese mes.'
    const { user, modal, enviados } = await moverA('2026-11-03', { puede: false, sin_cupo: true, aviso, desde: '2026-12-01' })
    expect(await within(modal).findByText(aviso)).toBeInTheDocument()
    expect(within(modal).getByRole('status')).toHaveClass('aviso-alerta')
    await user.click(await within(modal).findByRole('button', { name: /9:00/ }))
    await user.type(within(modal).getByLabelText('Motivo'), 'Lluvia')
    await user.click(await within(modal).findByRole('button', { name: 'Reprogramar sin cupo' }))
    await waitFor(() => expect(enviados).toEqual([{ inicio: '2026-11-03T14:00:00Z', motivo: 'Lluvia', aunque_sin_cupo: true }]))
  })

  it('movida, la ventana se abre otra vez en su día nuevo y no en el viejo', async () => {
    const { user, modal } = await moverA('2026-11-03', { puede: true, sin_cupo: false, aviso: 'Gasta un cupo de noviembre y libera uno de octubre.', desde: null }, true)
    await user.click(await within(modal).findByRole('button', { name: /9:00/ }))
    await user.type(within(modal).getByLabelText('Motivo'), 'Lluvia')
    server.use(
      http.get(`${API}/servicios/s1`, () => HttpResponse.json({ ...SERVICIO, programado_para: '2026-11-03T14:00:00Z' })),
      // Sin respuesta todavía: se ve lo que la ventana enseña mientras pregunta.
      http.get(`${API}/servicios/s1/aviso-al-reprogramar`, () => new Promise<never>(() => {})),
    )
    await user.click(within(modal).getByRole('button', { name: 'Reprogramar' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(await screen.findByText(/3 nov/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Reprogramar' }))
    const otra = await screen.findByRole('dialog')
    expect(within(otra).getByLabelText('Día')).toHaveValue('2026-11-03')
    // Ni un instante lo que se dijo de ese día antes de moverla.
    expect(within(otra).queryByRole('status')).not.toBeInTheDocument()
  })

  it('si el cupo se gasta con la ventana abierta, el rechazo lo dice y deja seguir', obligacion('6.5-06', 'lo que pasa con el cupo al mover una cita'), async () => {
    const { user, modal } = await moverA('2026-11-03', { puede: true, sin_cupo: false, aviso: 'Gasta un cupo de noviembre y libera uno de octubre.', desde: null })
    await user.click(await within(modal).findByRole('button', { name: /9:00/ }))
    await user.type(within(modal).getByLabelText('Motivo'), 'Lluvia')
    await waitFor(() => expect(within(modal).getByRole('button', { name: 'Reprogramar' })).toBeEnabled())
    server.use(
      http.post(`${API}/servicios/s1/reprogramar`, () => HttpResponse.json({ detail: 'No se puede reprogramar' }, { status: 422 })),
      http.get(`${API}/servicios/s1/aviso-al-reprogramar`, () => HttpResponse.json({ puede: false, sin_cupo: true, aviso: 'Luna ya gastó el cupo.', desde: null })),
    )
    await user.click(within(modal).getByRole('button', { name: 'Reprogramar' }))
    expect(await within(modal).findByRole('button', { name: 'Reprogramar sin cupo' })).toBeEnabled()
    expect(within(modal).getByText('Luna ya gastó el cupo.')).toBeInTheDocument()
  })

  it('si no se puede consultar el plan lo dice, y no la mueve a ciegas', obligacion('6.5-06', 'lo que pasa con el cupo al mover una cita'), async () => {
    server.use(http.get(`${API}/servicios/s1/aviso-al-reprogramar`, () => new HttpResponse(null, { status: 503 })))
    const user = abrir()
    await user.click(await screen.findByRole('button', { name: 'Reprogramar' }))
    const modal = await screen.findByRole('dialog', { name: 'Reprogramar servicio' })
    expect(await within(modal).findByRole('alert')).toHaveTextContent('No fue posible consultar el plan.')
    expect(within(modal).getByRole('button', { name: 'Reintentar' })).toBeInTheDocument()
    await user.click(await within(modal).findByRole('button', { name: /9:00/ }))
    await user.type(within(modal).getByLabelText('Motivo'), 'Lluvia')
    expect(within(modal).getByRole('button', { name: 'Reprogramar' })).toBeDisabled()
  })

  it('congelada, ninguna fecha lo arregla: es un error y no lleva a otro día', obligacion('6.5-06', 'lo que pasa con el cupo al mover una cita'), async () => {
    const aviso = 'La afiliación está congelada por mora, y la cobertura vuelve 24 horas hábiles después de ponerse al día.'
    const { modal } = await moverA('2026-11-03', { puede: false, sin_cupo: false, aviso, desde: null })
    expect((await within(modal).findByText(aviso)).closest('[role="status"]')).toHaveClass('aviso-error')
    expect(within(modal).queryByRole('button', { name: /^Ir al/ })).not.toBeInTheDocument()
  })

  it('sin cobertura ese día no se mueve, y lleva al día en que vuelve', obligacion('6.5-06', 'lo que pasa con el cupo al mover una cita'), async () => {
    const aviso = 'La cobertura vuelve el miércoles 4 de noviembre a las 3:00 p. m.: se puede agendar desde entonces.'
    const { user, modal } = await moverA('2026-11-03', { puede: false, sin_cupo: false, aviso, desde: '2026-11-04' })
    expect(await within(modal).findByText(aviso)).toBeInTheDocument()
    expect(within(modal).queryByRole('group', { name: 'Franja' })).not.toBeInTheDocument()
    await user.type(within(modal).getByLabelText('Motivo'), 'Lluvia')
    expect(within(modal).getByRole('button', { name: 'Reprogramar' })).toBeDisabled()
    await user.click(within(modal).getByRole('button', { name: 'Ir al 4 de noviembre' }))
    expect(within(modal).getByLabelText('Día')).toHaveValue('2026-11-04')
    expect(await within(modal).findByRole('group', { name: 'Franja' })).toBeInTheDocument()
  })

  it('envía la nueva fecha en hora de Colombia con su motivo, sin prometer que la familia la recibe', obligacion('6.5-13', 'no promete un aviso que nada manda'), async () => {
    let enviado: unknown = null
    server.use(
      http.post(`${API}/servicios/s1/reprogramar`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'reprogramado' })
      }),
    )
    const user = abrir()
    await user.click(await screen.findByRole('button', { name: 'Reprogramar' }))
    const modal = await screen.findByRole('dialog')
    expect(modal).toHaveTextContent('Acuerda la nueva fecha con la familia antes de guardarla.')
    expect(modal).not.toHaveTextContent(/whatsapp/i)
    await user.click(await within(modal).findByRole('button', { name: /9:00/ }))
    await user.type(within(modal).getByLabelText('Motivo'), ' Lluvia ')
    await user.click(within(modal).getByRole('button', { name: 'Reprogramar' }))
    await waitFor(() => expect(enviado).toEqual({ inicio: '2026-10-26T14:00:00Z', motivo: 'Lluvia' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('explica por qué no se pudo reprogramar o cancelar', async () => {
    server.use(
      http.post(`${API}/servicios/s1/reprogramar`, () => HttpResponse.json({ detail: 'No hay cupo ese día' }, { status: 409 })),
      http.post(`${API}/servicios/s1/estado`, () => HttpResponse.json({ detail: 'Ya salió en ruta' }, { status: 409 })),
    )
    const user = abrir()
    await user.click(await screen.findByRole('button', { name: 'Reprogramar' }))
    let modal = await screen.findByRole('dialog')
    await user.click(await within(modal).findByRole('button', { name: /9:00/ }))
    await user.type(within(modal).getByLabelText('Motivo'), 'Lluvia')
    await user.click(within(modal).getByRole('button', { name: 'Reprogramar' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('No hay cupo ese día')
    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())

    await user.click(screen.getByRole('button', { name: 'Cancelar servicio' }))
    modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByLabelText('Motivo de la cancelación'), 'Viaje')
    await user.click(within(modal).getByRole('button', { name: 'Confirmar cancelación' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Ya salió en ruta')
  })
})

describe('pasos de la atención', () => {
  it('fuera de la atención solo se leen', async () => {
    abrir()
    const tarjeta = await tarjetaPasos()
    expect(within(tarjeta).getByText(/^Se registran durante la atención/)).toBeInTheDocument()
    expect(within(tarjeta).queryByRole('button', { name: /^Registrar/ })).not.toBeInTheDocument()
  })

  it('un paso registrado muestra sus datos y se edita con ellos prellenados', async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/servicios/:id/pasos`, () =>
        HttpResponse.json([{ paso_codigo: 'valoracion', datos: { hallazgos: 'Otitis leve' }, completado_por_id: null, created_at: '' }]),
      ),
      http.put(`${API}/servicios/s1/pasos/valoracion`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ paso_codigo: 'valoracion', datos: {}, completado_por_id: null, created_at: '' })
      }),
    )
    const user = abrir({ estado: 'en_atencion' })
    const tarjeta = await tarjetaPasos()
    expect(await within(tarjeta).findByText('Registrado')).toBeInTheDocument()
    expect(within(tarjeta).getByText('Otitis leve')).toBeInTheDocument()
    // El que falta (el plan) se abre solo; editar el registrado lo cambia por este.
    expect(within(tarjeta).getByLabelText('Recomendaciones')).toBeInTheDocument()
    await user.click(within(tarjeta).getByRole('button', { name: 'Editar Valoracion clinica' }))
    expect(within(tarjeta).queryByLabelText('Recomendaciones')).not.toBeInTheDocument()
    const campo = within(tarjeta).getByLabelText('Hallazgos')
    expect(campo).toHaveValue('Otitis leve')
    await user.type(campo, ' bilateral')
    await user.click(within(tarjeta).getByRole('button', { name: 'Guardar paso' }))
    await waitFor(() => expect(enviado).toEqual({ datos: { hallazgos: 'Otitis leve bilateral' } }))
  })

  it('un campo opcional lleva el nombre que da la API y no se exige', async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/catalogos/tipos-servicio`, () =>
        HttpResponse.json([
          {
            ...TIPOS_SERVICIO[0]!,
            pasos: [
              {
                codigo: 'aplicacion',
                nombre: 'Aplicación',
                obligatorio: true,
                campos: ['producto'],
                opcionales: [{ campo: 'peso_kg', nombre: 'Peso de la mascota (kg)', numerico: true }],
                lo_registra_la_consulta: false,
              },
            ],
          },
        ]),
      ),
      http.put(`${API}/servicios/s1/pasos/aplicacion`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ paso_codigo: 'aplicacion', datos: {}, completado_por_id: null, created_at: '' })
      }),
    )
    const user = abrir({ estado: 'en_atencion' })
    const tarjeta = await tarjetaPasos()
    const peso = await within(tarjeta).findByLabelText(/Peso de la mascota \(kg\)/)
    expect(peso).not.toBeRequired()
    expect(peso).toHaveAttribute('inputmode', 'decimal')
    await user.type(within(tarjeta).getByLabelText('Producto'), 'Drontal')
    await user.type(peso, '12,5')
    await user.click(within(tarjeta).getByRole('button', { name: 'Guardar paso' }))
    await waitFor(() => expect(enviado).toEqual({ datos: { producto: 'Drontal', peso_kg: '12,5' } }))
  })

  it('un paso opcional sin campos se marca hecho, y se puede cancelar la edición', async () => {
    server.use(
      http.get(`${API}/catalogos/tipos-servicio`, () =>
        HttpResponse.json([
          { ...TIPOS_SERVICIO[0]!, pasos: [{ codigo: 'foto', nombre: 'Foto de la mascota', obligatorio: false, campos: [], lo_registra_la_consulta: false }] },
        ]),
      ),
      http.put(`${API}/servicios/s1/pasos/foto`, () => HttpResponse.json({ detail: 'El servicio ya cerró' }, { status: 409 })),
    )
    const user = abrir({ estado: 'en_atencion' })
    const tarjeta = await tarjetaPasos()
    expect(await within(tarjeta).findByText('Opcional')).toBeInTheDocument()
    // Un opcional no se abre solo: se registra a petición.
    await user.click(within(tarjeta).getByRole('button', { name: 'Registrar Foto de la mascota' }))
    expect(within(tarjeta).getByText(/Este paso no pide datos/)).toBeInTheDocument()
    await user.click(within(tarjeta).getByRole('button', { name: 'Guardar paso' }))
    expect(await within(tarjeta).findByRole('alert')).toHaveTextContent('El servicio ya cerró')
    await user.click(within(tarjeta).getByRole('button', { name: 'Cancelar' }))
    expect(within(tarjeta).getByRole('button', { name: 'Registrar Foto de la mascota' })).toBeInTheDocument()
  })

  it('un tipo sin pasos definidos no muestra la sección', async () => {
    abrir({ tipo_codigo: 'vacunacion' })
    expect(await screen.findByRole('heading', { name: 'Vacunación' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Pasos de la atención' })).not.toBeInTheDocument()
  })
})

describe('pendientes derivados', () => {
  it('lista los pendientes y crea uno que no requiere autorización', async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/pendientes`, () =>
        HttpResponse.json([
          { id: 'p1', servicio_origen_id: 's1', descripcion: 'Control en 15 días', requiere_autorizacion: false, estado: 'autorizado', autorizado_por_id: null, autorizado_en: null, medio_autorizacion: null, resolucion: null },
        ]),
      ),
      http.post(`${API}/servicios/s1/pendientes`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({}, { status: 201 })
      }),
    )
    const user = abrir()
    expect(await screen.findByText('Control en 15 días')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Agregar pendiente' }))
    await user.type(screen.getByLabelText('Qué queda pendiente'), ' Examen de sangre ')
    await user.click(screen.getByLabelText('Requiere autorización de la familia'))
    await user.click(screen.getByRole('button', { name: 'Guardar pendiente' }))
    await waitFor(() => expect(enviado).toEqual({ descripcion: 'Examen de sangre', requiere_autorizacion: false }))
    // Guardado, el formulario se pliega y vuelve el botón.
    await waitFor(() => expect(screen.queryByRole('form', { name: 'Nuevo pendiente' })).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: 'Agregar pendiente' })).toBeInTheDocument()
  })

  it('sin pendientes lo dice y explica un rechazo al crear', async () => {
    server.use(
      http.post(`${API}/servicios/s1/pendientes`, () => HttpResponse.json({ detail: 'El servicio está cancelado' }, { status: 422 })),
    )
    const user = abrir()
    expect(await screen.findByText(/^Esta atención no dejó pendientes/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Agregar pendiente' }))
    await user.type(screen.getByLabelText('Qué queda pendiente'), 'Examen de sangre')
    await user.click(screen.getByRole('button', { name: 'Guardar pendiente' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('El servicio está cancelado')
  })
})

describe('la acción que toca', () => {
  it('a domicilio, salir en ruta es la verde; iniciar la atención va como secundaria', async () => {
    abrir()
    expect(await screen.findByRole('button', { name: 'Salir en ruta' })).toHaveClass('btn-primario')
    expect(screen.getByRole('button', { name: 'Iniciar atención' })).toHaveClass('btn-secundario')
    expect(screen.getByRole('button', { name: 'Cancelar servicio' })).toHaveClass('btn-plano-peligro')
    expect(verdes()).toHaveLength(1)
  })

  it('en la clínica se empieza directamente, sin salir en ruta', async () => {
    abrir({ tipo: 'clinico' })
    expect(await screen.findByRole('button', { name: 'Iniciar atención' })).toHaveClass('btn-primario')
    expect(screen.queryByRole('button', { name: 'Salir en ruta' })).not.toBeInTheDocument()
  })

  it('lo confirmado sigue con la misma acción que lo programado, en casa y en la clínica', obligacion('6.10-05', 'lo confirmado cuenta como lo programado'), async () => {
    abrir({ estado: 'confirmado', tipo: 'clinico' })
    expect(await screen.findByRole('button', { name: 'Iniciar atención' })).toHaveClass('btn-primario')
    expect(screen.queryByRole('button', { name: 'Salir en ruta' })).not.toBeInTheDocument()
  })

  it('no deja completar mientras falten pasos obligatorios, y dice cuáles', async () => {
    abrir({ estado: 'en_atencion' })
    // Bloqueado desde el principio: también mientras aún no se sabe qué pasos hay hechos.
    const completar = await screen.findByRole('button', { name: 'Completar servicio' })
    expect(completar).toBeDisabled()
    await screen.findByText(/^Para completar falta registrar/)
    expect(completar).not.toHaveClass('btn-primario')
    expect(screen.getByText('Para completar falta registrar: Valoracion clinica, Plan y recomendaciones.')).toBeInTheDocument()
    // El único verde es el de guardar el paso que se abrió solo.
    expect(await screen.findByRole('button', { name: 'Guardar paso' })).toHaveClass('btn-primario')
    expect(verdes()).toHaveLength(1)
  })

  it('con los pasos obligatorios registrados, completar es la verde', async () => {
    server.use(
      http.get(`${API}/servicios/:id/pasos`, () =>
        HttpResponse.json([
          { paso_codigo: 'valoracion', datos: { hallazgos: 'Sano' }, completado_por_id: null, created_at: '' },
          { paso_codigo: 'plan', datos: { recomendaciones: 'Control anual' }, completado_por_id: null, created_at: '' },
        ]),
      ),
    )
    abrir({ estado: 'en_atencion' })
    await waitFor(() => expect(screen.getByRole('button', { name: 'Completar servicio' })).toBeEnabled())
    expect(screen.getByRole('button', { name: 'Completar servicio' })).toHaveClass('btn-primario')
    expect(screen.queryByText(/Para completar falta registrar/)).not.toBeInTheDocument()
  })

  it('al guardar un paso se abre el siguiente que falta', async () => {
    server.use(
      http.put(`${API}/servicios/s1/pasos/valoracion`, () =>
        HttpResponse.json({ paso_codigo: 'valoracion', datos: {}, completado_por_id: null, created_at: '' }),
      ),
    )
    const user = abrir({ estado: 'en_atencion' })
    const tarjeta = await tarjetaPasos()
    await user.type(await within(tarjeta).findByLabelText('Hallazgos'), 'Sano')
    await user.click(within(tarjeta).getByRole('button', { name: 'Guardar paso' }))
    expect(await within(tarjeta).findByLabelText('Recomendaciones')).toBeInTheDocument()
  })

  it('llegando desde la ruta, ofrece volver a ella', async () => {
    abrir({}, '/panel/servicios/s1?origen=ruta')
    // La acción y el botón de volver de la cabecera (el del celular) llevan los dos a la ruta.
    const volver = await screen.findAllByRole('link', { name: 'Volver a mi ruta' })
    expect(volver).toHaveLength(2)
    for (const v of volver) expect(v).toHaveAttribute('href', '/panel/rutas')
  })

  it('cerrado, volver a la ruta pasa a ser la verde', async () => {
    abrir({ estado: 'completado' }, '/panel/servicios/s1?origen=ruta')
    await screen.findByText('El servicio ya está cerrado.')
    const volver = screen.getAllByRole('link', { name: 'Volver a mi ruta' }).find((l) => l.textContent?.trim())
    expect(volver).toHaveClass('btn-primario')
  })

  it('la cancelación se confirma en rojo', async () => {
    const user = abrir()
    await user.click(await screen.findByRole('button', { name: 'Cancelar servicio' }))
    const modal = await screen.findByRole('dialog')
    expect(within(modal).getByRole('button', { name: 'Confirmar cancelación' })).toHaveClass('btn-peligro')
  })
})

describe('la solicitud de una clínica aliada (unidad 72b, parte 4)', () => {
  const CONSULTA_ALIADA = {
    codigo: 'consulta_aliada', nombre: 'Consulta en clínica aliada', modalidad: 'aliada', duracion_min: 60,
    beneficio_codigo: 'consulta_medica', requiere_autorizacion: true, autorizacion_familia: false, activo: true, pasos: [],
  }
  const DE_ALIADA: Partial<ServicioRead> = {
    tipo: 'aliada', tipo_codigo: 'consulta_aliada', estado: 'solicitado', programado_para: null, termina_en: null,
    requiere_autorizacion: true, canal: 'portal', motivos_solicitud: [], observaciones: 'Tose por las noches',
  }
  beforeEach(() =>
    server.use(
      sesionDe('atencion_cliente'),
      http.get(`${API}/catalogos/tipos-servicio`, () => HttpResponse.json([...TIPOS_SERVICIO, CONSULTA_ALIADA])),
      http.get(`${API}/catalogos/beneficios`, () => HttpResponse.json([{ codigo: 'consulta_medica', nombre: 'Consulta médica' }])),
      http.get(`${API}/aliadas/para-remitir`, () =>
        HttpResponse.json([{ id: 'cl1', nombre: 'Clínica Norte', tipo_nombre: 'Clínica veterinaria', ciudad: 'Bogotá', convenios: [] }]),
      ),
      http.get(`${API}/aliadas/remisiones`, () => HttpResponse.json([])),
    ),
  )

  it('se remite desde su ficha, con el peludo, el servicio y lo que escribió la familia ya puestos', obligacion('6.5-03', 'la consulta en una aliada'), async () => {
    let enviado: unknown = null
    let emitida = false
    server.use(
      http.post(`${API}/aliadas/remisiones`, async ({ request }) => {
        enviado = await request.json()
        emitida = true
        return HttpResponse.json({ id: 'r1', codigo: 'REM9X', servicio_id: 's1', estado: 'emitida' }, { status: 201 })
      }),
    )
    const user = abrir(DE_ALIADA)
    server.use(
      http.get(`${API}/servicios/s1`, () =>
        HttpResponse.json({ ...SERVICIO, ...DE_ALIADA, ...(emitida && { estado: 'agendado', autorizado: true, programado_para: '2026-10-26T14:30:00Z' }) }),
      ),
    )
    // Una franja de TIMU no le sirve: la cita la da la aliada.
    const emitir = await screen.findByRole('button', { name: 'Emitir remisión' })
    expect(emitir).toHaveClass('btn-primario')
    expect(screen.queryByRole('button', { name: 'Programar' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Rechazar' })).toBeInTheDocument()
    // Emitirla es la autorización: ni antes ni después hay una del profesional.
    expect(screen.queryByRole('heading', { name: 'Autorizaciones' })).not.toBeInTheDocument()
    await user.click(emitir)
    const modal = await screen.findByRole('dialog', { name: 'Emitir remisión' })
    expect(within(modal).getByText(/^Para Luna, de Ana Ruiz\./)).toBeInTheDocument()
    expect(within(modal).queryByRole('searchbox')).not.toBeInTheDocument()
    expect(within(modal).queryByLabelText('Mascota')).not.toBeInTheDocument()
    expect(within(modal).getByText('Consulta en clínica aliada')).toBeInTheDocument()
    expect(await within(modal).findByText('Gasta «Consulta médica» del plan y se cubre con el porcentaje y el tope del plan.')).toBeInTheDocument()
    expect(within(modal).getByLabelText('Motivo de la remisión')).toHaveValue('Tose por las noches')
    await within(modal).findByRole('option', { name: 'Elige a quién' })
    await user.selectOptions(within(modal).getByLabelText('A quién se remite'), 'cl1')
    await user.type(within(modal).getByLabelText('Indicaciones para la familia (opcional)'), ' El jueves a las 3 ')
    await user.click(within(modal).getByRole('button', { name: 'Emitir' }))
    await waitFor(() =>
      expect(enviado).toEqual({
        clinica_id: 'cl1', mascota_id: SERVICIO.mascota_id, tipo_codigo: 'consulta_aliada', motivo: 'Tose por las noches', servicio_id: 's1', indicaciones: 'El jueves a las 3',
      }),
    )
    // El código sigue a la vista aunque la ficha ya cambió por detrás.
    expect(await within(modal).findByRole('status')).toHaveTextContent('Remisión emitida con código REM9X.')
    await user.keyboard('{Escape}')
    expect(await screen.findByText('Remitida el 26 oct')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Emitir remisión' })).not.toBeInTheDocument()
  })

  it('si otra persona ya la resolvió, lo dice y la ficha enseña cómo quedó', async () => {
    let cancelada = false
    server.use(
      http.post(`${API}/aliadas/remisiones`, () => {
        cancelada = true
        return HttpResponse.json({ detail: 'La solicitud cambió mientras la mirabas. Revisa cómo quedó.', codigo: 'conflicto' }, { status: 409 })
      }),
    )
    const user = abrir(DE_ALIADA)
    server.use(http.get(`${API}/servicios/s1`, () => HttpResponse.json({ ...SERVICIO, ...DE_ALIADA, ...(cancelada && { estado: 'cancelado' }) })))
    await user.click(await screen.findByRole('button', { name: 'Emitir remisión' }))
    const modal = await screen.findByRole('dialog', { name: 'Emitir remisión' })
    await within(modal).findByRole('option', { name: 'Elige a quién' })
    await user.selectOptions(within(modal).getByLabelText('A quién se remite'), 'cl1')
    await user.click(within(modal).getByRole('button', { name: 'Emitir' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('La solicitud cambió mientras la mirabas. Revisa cómo quedó.')
    await user.keyboard('{Escape}')
    expect(await screen.findByText('El servicio ya está cerrado.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Emitir remisión' })).not.toBeInTheDocument()
  })

  it('ya remitida, la sigue su remisión: ni se cancela, ni se reprograma, ni se inicia aquí', async () => {
    abrir({ ...DE_ALIADA, estado: 'agendado', autorizado: true, programado_para: '2026-10-26T14:30:00Z' })
    expect(await screen.findByText(/La atiende la clínica aliada con su remisión\. Para cancelarla, la anula Atención al Afiliado\./)).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Autorizaciones' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver las remisiones' })).toHaveAttribute('href', '/panel/aliadas')
    for (const nombre of ['Cancelar servicio', 'Reprogramar', 'Iniciar atención', 'Programar', 'Salir en ruta'])
      expect(screen.queryByRole('button', { name: nombre })).not.toBeInTheDocument()
  })

  it('dice a qué clínica va, con qué código y hasta cuándo, también cerrada', async () => {
    let servicioId: string | null = null
    server.use(
      http.get(`${API}/aliadas/remisiones`, ({ request }) => {
        servicioId = new URL(request.url).searchParams.get('servicio_id')
        return HttpResponse.json([{ id: 'r1', codigo: 'BD6S8KKS', clinica: 'Clínica Norte', vence_en: '2026-11-25', estado: 'emitida' }])
      }),
    )
    const remitida = { ...DE_ALIADA, autorizado: true, programado_para: '2026-10-26T14:30:00Z' }
    abrir({ ...remitida, estado: 'agendado' })
    const ficha = await screen.findByRole('region', { name: 'Servicio abierto' })
    await waitFor(() => expect(ficha).toHaveTextContent('La atiende Clínica Norte con el código BD6S8KKS, hasta el 25 nov. Para cancelarla, la anula Atención al Afiliado.'))
    expect(servicioId).toBe('s1')
    cleanup()
    abrir({ ...remitida, estado: 'completado' })
    const cerrada = await screen.findByRole('region', { name: 'Servicio abierto' })
    await waitFor(() => expect(cerrada).toHaveTextContent('Se remitió a Clínica Norte con el código BD6S8KKS.'))
  })

  it('quien no emite remisiones sabe a quién le toca', async () => {
    server.use(sesionDe('administracion'))
    abrir(DE_ALIADA)
    expect(await screen.findByText('La remisión la emite Atención al Afiliado.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Emitir remisión' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Programar' })).not.toBeInTheDocument()
  })
})

describe('la solicitud (unidad 8b)', () => {
  const SOLICITUD: Partial<ServicioRead> = {
    estado: 'solicitado',
    programado_para: null,
    termina_en: null,
    canal: 'whatsapp',
    motivos_solicitud: [],
    created_at: '2026-10-20T15:00:00Z',
  }

  it('dice cómo y cuándo se pidió, y por qué no estaba cubierta', obligacion('6.5-03'), async () => {
    server.use(sesionDe('atencion_cliente'))
    abrir({ ...SOLICITUD, motivos_solicitud: ['Se agotó el cupo de Consulta domiciliaria (1 por mes)'] })
    expect(await screen.findByText('Pedida por WhatsApp el 20 oct')).toBeInTheDocument()
    expect(screen.getByText('Cuando se pidió no estaba cubierta: Se agotó el cupo de Consulta domiciliaria (1 por mes)')).toBeInTheDocument()
    // Se programa o se rechaza con su acción; el cambio de estado suelto no la agenda.
    expect(screen.getByRole('button', { name: 'Programar' })).toHaveClass('btn-primario')
    expect(screen.getByRole('button', { name: 'Rechazar' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cancelar solicitud' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Programado' })).not.toBeInTheDocument()
  })

  it('se programa en una franja con cupo, con la autorización de la familia si su tipo la pide', obligacion('6.5-03'), async () => {
    let enviado: unknown = null
    server.use(
      sesionDe('atencion_cliente'),
      http.get(`${API}/agenda/disponibilidad`, () =>
        HttpResponse.json([{ inicio: '2026-10-28T15:00:00Z', fin: '2026-10-28T15:45:00Z', disponibles: 1 }]),
      ),
      http.post(`${API}/servicios/s1/programar`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'agendado' })
      }),
    )
    const user = abrir({ ...SOLICITUD, pide_autorizacion_familia: true })
    await user.click(await screen.findByRole('button', { name: 'Programar' }))
    const modal = await screen.findByRole('dialog', { name: 'Programar servicio' })
    await user.click(await within(modal).findByRole('button', { name: /10:00/ }))
    await user.selectOptions(within(modal).getByLabelText('Autorización de la familia'), 'whatsapp')
    await user.click(within(modal).getByRole('button', { name: 'Programar' }))
    await waitFor(() => expect(enviado).toEqual({ inicio: '2026-10-28T15:00:00Z', autorizacion_familia: { medio: 'whatsapp' } }))
  })

  it('en un mes gastado no la programa y lleva al día en que sí', obligacion('6.5-06', 'el panel pregunta por la fecha de la cita'), async () => {
    const aviso = 'Luna ya gastó el cupo de Consulta médica de enero de 2099 (1 por mes). Vuelve a tener cupo el 1 de febrero de 2099.'
    let preguntado: (string | null)[] = []
    server.use(
      sesionDe('atencion_cliente'),
      franjasDeCadaDia,
      http.get(`${API}/servicios/elegibilidad`, ({ request }) => {
        const params = new URL(request.url).searchParams
        preguntado = [params.get('familia_id'), params.get('mascota_id'), params.get('tipo_codigo')]
        const puede = (params.get('para') ?? '') >= '2099-02'
        return HttpResponse.json({ elegible: puede, motivos: [], desde: puede ? null : '2099-02-01', aviso: puede ? CUBIERTO : aviso, avisos: [], en_su_lugar: null })
      }),
    )
    const user = abrir(SOLICITUD)
    await user.click(await screen.findByRole('button', { name: 'Programar' }))
    const modal = await screen.findByRole('dialog', { name: 'Programar servicio' })
    expect(await within(modal).findByText(aviso)).toBeInTheDocument()
    expect(preguntado).toEqual([SERVICIO.familia_id, SERVICIO.mascota_id, SERVICIO.tipo_codigo])
    expect(within(modal).queryByRole('group', { name: 'Franja' })).not.toBeInTheDocument()
    await user.click(within(modal).getByRole('button', { name: 'Ir al 1 de febrero de 2099' }))
    await user.click(await within(modal).findByRole('button', { name: /9:00/ }))
    await waitFor(() => expect(within(modal).getByRole('button', { name: 'Programar' })).toBeEnabled())
  })

  it('se rechaza con su motivo y queda No autorizado', obligacion('6.5-03'), async () => {
    let enviado: unknown = null
    server.use(
      sesionDe('atencion_cliente'),
      http.post(`${API}/servicios/s1/rechazar`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'no_autorizado', motivo_estado: 'No lo cubre su plan' })
      }),
    )
    const user = abrir(SOLICITUD)
    await user.click(await screen.findByRole('button', { name: 'Rechazar' }))
    const modal = await screen.findByRole('dialog', { name: 'Rechazar la solicitud' })
    expect(within(modal).getByText('Queda como No autorizado y se cierra su tarea. Di por qué.')).toBeInTheDocument()
    // Sin motivo, el botón está apagado (no el globo del navegador), y el campo se anuncia obligatorio.
    expect(within(modal).getByRole('button', { name: 'Rechazar' })).toBeDisabled()
    expect(within(modal).getByLabelText('Motivo')).toBeRequired()
    await user.type(within(modal).getByLabelText('Motivo'), 'No lo cubre su plan')
    await user.click(within(modal).getByRole('button', { name: 'Rechazar' }))
    await waitFor(() => expect(enviado).toEqual({ motivo: 'No lo cubre su plan' }))
  })

  it('cancelarla no promete un aviso que la plataforma no manda', obligacion('6.5-03'), async () => {
    server.use(sesionDe('atencion_cliente'))
    const user = abrir(SOLICITUD)
    await user.click(await screen.findByRole('button', { name: 'Cancelar solicitud' }))
    const modal = await screen.findByRole('dialog', { name: 'Cancelar la solicitud' })
    expect(await within(modal).findByText('La solicitud queda cancelada y se cierra su tarea. La plataforma no le avisa a la familia, avísale tú si hace falta.')).toBeInTheDocument()
    // Sin motivo, el botón está apagado, y el campo se anuncia obligatorio.
    expect(within(modal).getByRole('button', { name: 'Confirmar cancelación' })).toBeDisabled()
    expect(within(modal).getByLabelText('Motivo de la cancelación')).toBeRequired()
  })
})

// Unidad 8b-2 (decidido con el usuario el 2026-12-15): al cancelar, la casilla «Avisar a la familia
// por WhatsApp» sale marcada si el aviso puede salir, gris con el porqué si aplica y hoy no puede, y
// no sale si no aplica (sin fecha o con la atención empezada). La API dice cuál (problema 16).
describe('cancelar un servicio', () => {
  const AVISO = `${API}/servicios/s1/aviso-al-cancelar`

  async function abrirCancelar(aviso: { aplica: boolean; puede: boolean; por_que: 'sin_numero' | 'sin_plantilla' | null; reglas?: string[] }) {
    let enviado: unknown = null
    server.use(
      http.get(AVISO, () => HttpResponse.json(aviso)),
      http.post(`${API}/servicios/s1/estado`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'cancelado' })
      }),
    )
    const user = abrir()
    await user.click(await screen.findByRole('button', { name: 'Cancelar servicio' }))
    const modal = await screen.findByRole('dialog', { name: 'Cancelar servicio' })
    return { user, modal, enviado: () => enviado }
  }

  it('si el aviso no aplica, no promete nada: no hay casilla', obligacion('6.10-08'), async () => {
    const { modal } = await abrirCancelar({ aplica: false, puede: false, por_que: null })
    expect(await within(modal).findByText('El cupo se libera. La plataforma no le avisa a la familia, avísale tú si hace falta.')).toBeInTheDocument()
    expect(within(modal).queryByRole('checkbox')).not.toBeInTheDocument()
  })

  it('si una regla le escribe a la familia, lo dice, también sin marcar la casilla', obligacion('6.10-11', 'cancelar avisa a la familia'), async () => {
    const { user, modal } = await abrirCancelar({ aplica: true, puede: true, por_que: null, reglas: ['Avisar al cancelar'] })
    expect(await within(modal).findByText('El cupo se libera. La regla «Avisar al cancelar» le escribe a la familia.')).toBeInTheDocument()
    const casilla = within(modal).getByRole('checkbox', { name: 'Avisar a la familia por WhatsApp' })
    await user.click(casilla)
    expect(casilla).toHaveAccessibleDescription('Este aviso no sale. El de la regla sale igual.')
    expect(within(modal).queryByText(/no le avisa a la familia/)).not.toBeInTheDocument()
  })

  it('si no pudo preguntar, no afirma ni que avisa ni que no', obligacion('6.10-08'), async () => {
    server.use(http.get(AVISO, () => HttpResponse.json({ detail: 'Caído' }, { status: 503 })))
    const user = abrir()
    await user.click(await screen.findByRole('button', { name: 'Cancelar servicio' }))
    const modal = await screen.findByRole('dialog', { name: 'Cancelar servicio' })
    expect(within(modal).getByText('El cupo se libera.')).toBeInTheDocument()
    expect(within(modal).queryByText(/avisa a la familia/)).not.toBeInTheDocument()
  })

  it('si puede salir, la casilla sale marcada y el aviso se pide', obligacion('6.10-11', 'cancelar avisa a la familia'), async () => {
    const { user, modal, enviado } = await abrirCancelar({ aplica: true, puede: true, por_que: null })
    const casilla = await within(modal).findByRole('checkbox', { name: 'Avisar a la familia por WhatsApp' })
    expect(casilla).toBeChecked()
    expect(casilla).toBeEnabled()
    expect(casilla).toHaveAccessibleDescription('Se le envía el aviso de la cita cancelada, sin el motivo.')
    expect(within(modal).getByText('El cupo se libera.')).toBeInTheDocument()
    await user.type(within(modal).getByLabelText('Motivo de la cancelación'), 'Viaje')
    await user.click(within(modal).getByRole('button', { name: 'Confirmar cancelación' }))
    await waitFor(() => expect(enviado()).toEqual({ estado: 'cancelado', motivo: 'Viaje', avisar_familia: true }))
  })

  it('desmarcada, no se pide el aviso', obligacion('6.10-11', 'cancelar avisa a la familia'), async () => {
    const { user, modal, enviado } = await abrirCancelar({ aplica: true, puede: true, por_que: null })
    const casilla = await within(modal).findByRole('checkbox', { name: 'Avisar a la familia por WhatsApp' })
    await user.click(casilla)
    // Desmarcada, la ayuda ya no dice que se envía (problema 16; decidido con el usuario el 2026-12-15).
    expect(casilla).toHaveAccessibleDescription('No se le avisa. Avísale tú si hace falta.')
    await user.type(within(modal).getByLabelText('Motivo de la cancelación'), 'Duplicado')
    await user.click(within(modal).getByRole('button', { name: 'Confirmar cancelación' }))
    await waitFor(() => expect(enviado()).toEqual({ estado: 'cancelado', motivo: 'Duplicado', avisar_familia: false }))
  })

  it('mientras pregunta si puede avisar, no se confirma: el aviso marcado no se pierde', obligacion('6.10-08'), async () => {
    let responder: () => void = () => {}
    const respondida = new Promise<void>((r) => (responder = r))
    server.use(
      http.get(AVISO, async () => {
        await respondida
        return HttpResponse.json({ aplica: true, puede: true, por_que: null })
      }),
    )
    const user = abrir()
    await user.click(await screen.findByRole('button', { name: 'Cancelar servicio' }))
    const modal = await screen.findByRole('dialog', { name: 'Cancelar servicio' })
    await user.type(within(modal).getByLabelText('Motivo de la cancelación'), 'Viaje')
    expect(within(modal).getByRole('button', { name: 'Confirmar cancelación' })).toBeDisabled()
    responder()
    expect(await within(modal).findByRole('checkbox', { name: 'Avisar a la familia por WhatsApp' })).toBeChecked()
    expect(within(modal).getByRole('button', { name: 'Confirmar cancelación' })).toBeEnabled()
  })

  async function grisConSuPorque(porQue: 'sin_numero' | 'sin_plantilla', texto: string) {
    const { user, modal, enviado } = await abrirCancelar({ aplica: true, puede: false, por_que: porQue })
    const casilla = await within(modal).findByRole('checkbox', { name: 'Avisar a la familia por WhatsApp' })
    expect(casilla).not.toBeChecked()
    expect(casilla).toBeDisabled()
    expect(casilla).toHaveAccessibleDescription(texto)
    await user.type(within(modal).getByLabelText('Motivo de la cancelación'), 'Viaje')
    await user.click(within(modal).getByRole('button', { name: 'Confirmar cancelación' }))
    await waitFor(() => expect(enviado()).toEqual({ estado: 'cancelado', motivo: 'Viaje', avisar_familia: false }))
  }

  it('sin número conectado, la casilla sale gris y dice por qué', obligacion('6.10-08'), () =>
    grisConSuPorque('sin_numero', 'No sale porque no hay un número de WhatsApp conectado. Avísale tú si hace falta.'))

  it('con la plantilla sin aprobar, la casilla sale gris y dice por qué', obligacion('6.10-08'), () =>
    grisConSuPorque('sin_plantilla', 'No sale porque su plantilla aún no está aprobada. Avísale tú si hace falta.'))
})


// Los cinco motivos de la ficha piden lo mismo y lo dicen igual (pedido del revisor de diseño de la
// 8b, decidido con el usuario el 2026-12-15): la pista bajo el campo y el botón apagado hasta
// cumplirla, nunca el globo del navegador.
describe('los motivos de la ficha', () => {
  async function comprobarMotivo(user: ReturnType<typeof userEvent.setup>, dialogo: string, campo: string, boton: string) {
    const modal = await screen.findByRole('dialog', { name: dialogo })
    const motivo = within(modal).getByLabelText(campo)
    expect(motivo).toHaveAccessibleDescription('Al menos 3 caracteres.')
    expect(motivo).toBeRequired()
    expect(motivo).not.toHaveAttribute('minlength')
    await user.type(motivo, ' ab ')
    expect(within(modal).getByRole('button', { name: boton })).toBeDisabled()
    await user.type(motivo, 'c')
    return modal
  }

  it('cancelar un servicio', obligacion('6.10-08'), async () => {
    const user = abrir()
    await user.click(await screen.findByRole('button', { name: 'Cancelar servicio' }))
    const modal = await comprobarMotivo(user, 'Cancelar servicio', 'Motivo de la cancelación', 'Confirmar cancelación')
    expect(within(modal).getByRole('button', { name: 'Confirmar cancelación' })).toBeEnabled()
  })

  it('rechazar la solicitud', obligacion('6.5-03'), async () => {
    server.use(sesionDe('atencion_cliente'))
    const user = abrir({ estado: 'solicitado', programado_para: null, termina_en: null, canal: 'whatsapp', motivos_solicitud: [] })
    await user.click(await screen.findByRole('button', { name: 'Rechazar' }))
    const modal = await comprobarMotivo(user, 'Rechazar la solicitud', 'Motivo', 'Rechazar')
    expect(within(modal).getByRole('button', { name: 'Rechazar' })).toBeEnabled()
  })

  it('reprogramar, con la franja además del motivo', obligacion('6.10-07'), async () => {
    server.use(franjasDeCadaDia)
    const user = abrir()
    await user.click(await screen.findByRole('button', { name: 'Reprogramar' }))
    const modal = await comprobarMotivo(user, 'Reprogramar servicio', 'Motivo', 'Reprogramar')
    // Con el motivo y sin la franja, sigue apagado.
    expect(within(modal).getByRole('button', { name: 'Reprogramar' })).toBeDisabled()
    await user.click(await within(modal).findByRole('button', { name: /9:00/ }))
    expect(within(modal).getByRole('button', { name: 'Reprogramar' })).toBeEnabled()
  })

  it('al guardar se vacía: la siguiente vez el modal abre en blanco', obligacion('6.10-07'), async () => {
    server.use(franjasDeCadaDia, http.post(`${API}/servicios/s1/reprogramar`, () => HttpResponse.json({ ...SERVICIO, estado: 'agendado' })))
    const user = abrir()
    await user.click(await screen.findByRole('button', { name: 'Reprogramar' }))
    let modal = await screen.findByRole('dialog', { name: 'Reprogramar servicio' })
    await user.click(await within(modal).findByRole('button', { name: /9:00/ }))
    await user.type(within(modal).getByLabelText('Motivo'), 'Lluvia')
    await user.click(within(modal).getByRole('button', { name: 'Reprogramar' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await user.click(screen.getByRole('button', { name: 'Reprogramar' }))
    modal = await screen.findByRole('dialog', { name: 'Reprogramar servicio' })
    expect(within(modal).getByLabelText('Motivo')).toHaveValue('')
    expect(await within(modal).findByRole('button', { name: /9:00/ })).toHaveAttribute('aria-pressed', 'false')
    expect(within(modal).getByRole('button', { name: 'Reprogramar' })).toBeDisabled()
  })

  it('el profesional no lo autoriza', obligacion('6.10-09', 'el motivo del no lleva su pista'), async () => {
    server.use(sesionDe('medico'))
    const user = abrir({ estado: 'pendiente_autorizacion', requiere_autorizacion: true })
    await user.click(await screen.findByRole('button', { name: 'No autorizar como profesional' }))
    const modal = await comprobarMotivo(user, 'No autorizar el servicio', 'Motivo', 'No autorizar')
    expect(within(modal).getByRole('button', { name: 'No autorizar' })).toBeEnabled()
  })

  it('la familia no lo autorizó', obligacion('6.10-09', 'el motivo del no lleva su pista'), async () => {
    server.use(sesionDe('atencion_cliente'))
    const user = abrir({ estado: 'pendiente_autorizacion', pide_autorizacion_familia: true })
    await user.click(await screen.findByRole('button', { name: 'La familia no lo autorizó' }))
    const modal = await comprobarMotivo(user, 'La familia no lo autorizó', 'Por qué no lo autorizó', 'Registrar que no lo autorizó')
    expect(within(modal).getByRole('button', { name: 'Registrar que no lo autorizó' })).toBeEnabled()
  })
})

describe('la cita con la familia', () => {
  // El servicio de las pruebas es del 26 de octubre: se mira el día antes, con la cita por delante.
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-10-25T15:00:00Z'))
  })
  afterEach(() => void vi.useRealTimers())

  it('registra que la familia confirmó, con su medio', obligacion('6.10-05', 'el equipo registra la confirmación'), async () => {
    let enviado: unknown
    const user = abrir()
    server.use(
      http.post(`${API}/servicios/s1/confirmar`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...SERVICIO, estado: 'confirmado', confirmado_en: '2026-10-25T15:00:00Z', confirmado_medio: 'llamada' })
      }),
    )
    await user.click(await screen.findByRole('button', { name: 'Registrar que la familia confirmó' }))
    const modal = await screen.findByRole('dialog', { name: 'La familia confirmó la cita' })
    expect(modal).toHaveTextContent('La cita del lun 26 oct a las 9:30 a. m. queda Confirmada.')
    await user.selectOptions(within(modal).getByLabelText('Por dónde respondió'), 'llamada')
    await user.click(within(modal).getByRole('button', { name: 'Registrar confirmación' }))
    await waitFor(() => expect(enviado).toEqual({ medio: 'llamada', programado_para: SERVICIO.programado_para }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('ya confirmada dice cuándo y por dónde, y no se registra otra vez', obligacion('6.5-13', 'la respuesta de la familia queda registrada'), async () => {
    abrir({ estado: 'confirmado', confirmado_en: '2026-10-25T15:00:00Z', confirmado_medio: 'portal' })
    const bloque = (await screen.findByRole('heading', { name: 'La cita con la familia' })).closest('section')!
    expect(within(bloque).getByText(/^Confirmó el 25 oct.*, en el portal$/)).toBeInTheDocument()
    expect(within(bloque).queryByRole('button', { name: /confirmó/ })).not.toBeInTheDocument()
  })

  it('las indicaciones se escriben aparte de las observaciones, y vacías se quitan', obligacion('6.5-13', 'la cita lleva sus indicaciones para la familia'), async () => {
    const enviados: unknown[] = []
    const user = abrir({ observaciones: 'Perro nervioso', indicaciones: 'Traer el carnet' })
    server.use(
      http.put(`${API}/servicios/s1/indicaciones`, async ({ request }) => {
        enviados.push(await request.json())
        return HttpResponse.json(SERVICIO)
      }),
    )
    const bloque = (await screen.findByRole('heading', { name: 'La cita con la familia' })).closest('section')!
    expect(within(bloque).getByText('Traer el carnet')).toBeInTheDocument()
    expect(within(bloque).queryByText('Perro nervioso')).not.toBeInTheDocument()
    await user.click(within(bloque).getByRole('button', { name: 'Cambiar las indicaciones para la familia' }))
    const campo = await screen.findByLabelText('Indicaciones')
    expect(campo).toHaveValue('Traer el carnet')
    await user.clear(campo)
    await user.click(screen.getByRole('button', { name: 'Guardar indicaciones' }))
    await waitFor(() => expect(enviados).toEqual([{ indicaciones: null }]))
  })

  it('una remisión lleva las indicaciones y no la confirmación, y lo cerrado solo lo enseña', async () => {
    abrir({ tipo: 'aliada', tipo_codigo: 'consulta_aliada', indicaciones: 'Traer el carnet' })
    const remision = (await screen.findByRole('heading', { name: 'La cita con la familia' })).closest('section')!
    expect(within(remision).getByText('Traer el carnet')).toBeInTheDocument()
    expect(within(remision).queryByText('Confirmación')).not.toBeInTheDocument()
    cleanup()
    abrir({ estado: 'completado', indicaciones: 'Traer el carnet' })
    const bloque = (await screen.findByRole('heading', { name: 'La cita con la familia' })).closest('section')!
    expect(within(bloque).queryByRole('button')).not.toBeInTheDocument()
  })

  it('con la hora ya pasada no ofrece registrarla: la API la rechazaría', obligacion('6.10-05', 'el equipo registra la confirmación'), async () => {
    vi.setSystemTime(new Date('2026-10-27T15:00:00Z'))
    abrir()
    const bloque = (await screen.findByRole('heading', { name: 'La cita con la familia' })).closest('section')!
    expect(within(bloque).getByText('Sin confirmar')).toBeInTheDocument()
    expect(within(bloque).queryByRole('button', { name: 'Registrar que la familia confirmó' })).not.toBeInTheDocument()
  })

  it('si no se pudo registrar, dice por qué', async () => {
    const user = abrir()
    server.use(http.post(`${API}/servicios/s1/confirmar`, () => HttpResponse.json({ detail: 'La hora de la cita ya paso' }, { status: 422 })))
    await user.click(await screen.findByRole('button', { name: 'Registrar que la familia confirmó' }))
    await user.click(await screen.findByRole('button', { name: 'Registrar confirmación' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('La hora de la cita ya paso')
  })
})
