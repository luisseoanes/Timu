import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { PortalAgregarPeludo } from './AgregarPeludo'
import { PortalInicio } from './InicioPortal'
import { PortalMascota, PortalMascotas } from './PeludosPortal'
import { PortalCitas } from './CitasPortal'
import { PortalDatos } from './DatosPortal'
import { PortalPagos } from './PagosPortal'
import { fechaEnPalabras, hoyISO } from '@/lib/formato'
import { FAMILIA, USUARIO_ADMIN } from '@/test/handlers'
import { obligacion } from '@/test/obligacion'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { FamiliaRead, ServicioPortalRead } from '@/types'

const API = '*/api/v1'
/** `YYYY-MM-DD` a tantos días de hoy, en Colombia. */
const dentroDe = (dias: number) => new Date(Date.parse(hoyISO()) + dias * 86_400_000).toISOString().slice(0, 10)
const LUNA = FAMILIA.mascotas![0]!
const FAMILIA_CON_BAJA: FamiliaRead = {
  ...FAMILIA,
  mascotas: [LUNA, { ...LUNA, id: 'm2', nombre: 'Tom', raza: null, especie: 'gato', activa: false }],
}

// Una cita como la da la API: con lo que se puede hacer con ella según su estado (`que_puede`),
// sin ruta ni poca antelación salvo que la prueba diga otra cosa.
const cita = (cambios: Partial<ServicioPortalRead>): ServicioPortalRead => {
  const estado = cambios.estado ?? 'agendado'
  return {
    id: 's1',
    mascota_id: LUNA.id,
    tipo_codigo: 'consulta_domiciliaria',
    estado,
    programado_para: '2099-01-10T14:00:00Z',
    termina_en: null,
    puede_cambiar: estado === 'agendado',
    puede_cancelar: estado === 'agendado' || estado === 'pendiente_autorizacion',
    sin_cambios: null,
    ...cambios,
  }
}

const PLAN = {
  estado: 'activa',
  motivo_sin_agendar: null as string | null,
  motivo_sin_alta: null as string | null,
  aviso_pausa: null as string | null,
  motivo_sin_orientacion: null as string | null,
  cobertura_vuelve: null as string | null,
  modo_atencion: 'a_domicilio',
  atencion_en_casa: null as string | null,
  tipos_agendables: [
    { codigo: 'consulta_domiciliaria', nombre: 'Consulta domiciliaria', modalidad: 'domiciliario' },
    { codigo: 'vacunacion', nombre: 'Vacunación', modalidad: 'preventivo' },
    { codigo: 'consulta_clinica', nombre: 'Consulta clínica', modalidad: 'clinico' },
  ],
  periodicidad: 'trimestral',
  valor_periodo: '103800.00',
  valor_mensual: '35500.00',
  fecha_inicio: '2026-01-01',
  fecha_renovacion: '2027-01-01',
  contrato_en_pdf: true,
  mascotas: [
    {
      mascota_id: LUNA.id,
      mascota: 'Luna',
      plan: 'Colita Feliz',
      color: 'naranja',
      valor_mensual: '35500.00',
      beneficios: [
        { beneficio_codigo: 'orientacion_virtual', nombre: 'Orientación veterinaria virtual', cupo: null, periodo: 'anual', usados: 3, disponibles: null, cobertura_pct: 100 },
        { beneficio_codigo: 'vacunacion', nombre: 'Vacunación', cupo: 2, periodo: 'mensual', usados: 1, disponibles: 1, cobertura_pct: 100 },
        { beneficio_codigo: 'consulta_medica', nombre: 'Consulta médica', cupo: 6, periodo: 'anual', usados: 0, disponibles: 6, cobertura_pct: 70 },
      ],
    },
  ],
}

const CUENTA = {
  saldo_pendiente: '75000.00',
  saldo_vencido: '0.00',
  proximo_cobro: { valor: '75000.00', fecha: '2026-12-05' },
  cuotas: [
    { id: 'q1', periodo: '2026-11', tipo: 'cuota', meses: 1, fecha_vencimiento: '2026-11-05', valor: '75000.00', valor_pagado: '0.00', estado: 'pendiente', dias_mora: 0, descripcion: null },
    { id: 'q0', periodo: '2026-10', tipo: 'cuota', meses: 1, fecha_vencimiento: '2026-10-05', valor: '75000.00', valor_pagado: '75000.00', estado: 'pagada', dias_mora: 0, descripcion: 'Octubre' },
  ],
  pagos: [],
}

beforeEach(() =>
  server.use(
    http.get(`${API}/auth/me`, () => HttpResponse.json({ ...USUARIO_ADMIN, rol: 'familia', perfiles: ['familia'], nombre: 'Ana Ruiz' })),
    http.get(`${API}/portal/mi-familia`, () => HttpResponse.json(FAMILIA_CON_BAJA)),
    http.get(`${API}/portal/servicios`, () => HttpResponse.json([])),
    http.get(`${API}/portal/plan`, () => HttpResponse.json({ detail: 'Sin plan' }, { status: 404 })),
    http.get(`${API}/portal/estado-cuenta`, () => HttpResponse.json(CUENTA)),
    http.get(`${API}/portal/pagos`, () => HttpResponse.json([])),
    http.get(`${API}/portal/disponibilidad`, () =>
      HttpResponse.json([
        { inicio: '2099-01-10T13:00:00Z', fin: '2099-01-10T13:45:00Z', disponibles: 0 },
        { inicio: '2099-01-10T15:00:00Z', fin: '2099-01-10T15:45:00Z', disponibles: 1 },
      ]),
    ),
  ),
)

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('inicio del portal', () => {
  it('con la afiliación por aprobar dice que está en revisión, sin plan, agenda ni orientación', obligacion('6.12-01', 'la aprobación de Comercial antes de activar'), async () => {
    // Respuesta 52 de TIMU (unidad 66): sin contrato todavía, el plan daba «No pudimos cargar tu plan».
    server.use(
      http.get(`${API}/portal/mi-familia`, () =>
        HttpResponse.json({ ...FAMILIA_CON_BAJA, estado: 'prospecto', por_aprobar_desde: '2026-12-05T14:00:00Z' }),
      ),
      http.get(`${API}/portal/plan`, () => HttpResponse.json({ detail: 'La familia no tiene un plan vigente' }, { status: 404 })),
    )
    renderizar(<PortalInicio />)
    expect(await screen.findByRole('heading', { name: 'Tu afiliación está en revisión' })).toBeInTheDocument()
    // No da por hecha la aprobación: puede rechazarse (revisor, 2026-12-05).
    expect(screen.getByText(/Nuestro equipo revisa tu afiliación y, si la aprueba, queda activa/)).toBeInTheDocument()
    expect(screen.queryByText(/Comercial/)).not.toBeInTheDocument()
    expect(screen.queryByText('No pudimos cargar tu plan.')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /hablar con un veterinario/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /agendar/i })).not.toBeInTheDocument()
    // Sin plan, sus peludos no están «al día» de nada.
    expect(await screen.findByRole('link', { name: /luna/i })).not.toHaveTextContent('Al día')
  })

  it('sin cobertura no ofrece hablar con un veterinario, y en la espera dice desde cuándo vuelve', obligacion('6.2-06'), async () => {
    // Respuesta de TIMU del 2026-12-04: congelado no hay ningún servicio del plan, tampoco la
    // orientación virtual; y pagado, la cobertura vuelve 24 horas hábiles después (48 y 59).
    server.use(
      http.get(`${API}/portal/plan`, () =>
        HttpResponse.json({
          ...PLAN,
          aviso_pausa: 'Recibimos tu pago: la cobertura de tu plan vuelve el lunes 14 de diciembre a las 3:00 p. m. Ya puedes agendar visitas para cuando vuelva, y desde entonces podrás hablar con un veterinario y agregar peludos.',
          motivo_sin_orientacion: 'Podrás hablar con un veterinario cuando vuelva la cobertura, el lunes 14 de diciembre a las 3:00 p. m.',
          cobertura_vuelve: '2026-12-14T20:00:00Z',
        }),
      ),
    )
    renderizar(<PortalInicio />)
    expect(await screen.findByText(/la cobertura de tu plan vuelve el lunes 14 de diciembre a las 3:00 p\. m\./)).toBeInTheDocument()
    expect(screen.getByText('Tu plan salió de la pausa.')).toBeInTheDocument()
    expect(screen.getByText(/^Vuelve el 14 dic/)).toBeInTheDocument()
    expect(screen.queryByText('Activo')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /hablar con un veterinario/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /agendar una cita/i })).toBeInTheDocument()
  })

  it('al día no avisa nada vencido ni pinta acción verde sin nada que pagar', async () => {
    server.use(
      http.get(`${API}/portal/plan`, () => HttpResponse.json(PLAN)),
      http.get(`${API}/portal/estado-cuenta`, () => HttpResponse.json({ ...CUENTA, proximo_cobro: null })),
    )
    renderizar(<PortalInicio />)
    expect(await screen.findByText('Tu plan está al día. Se renueva el 1 de enero de 2027.')).toBeInTheDocument()
    expect(await screen.findByText(/Nada pendiente/)).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(document.querySelectorAll('.btn-primario')).toHaveLength(0)
    // Solo los peludos activos, cada uno al día.
    expect(screen.getByRole('link', { name: /luna/i })).toHaveTextContent('Al día')
    expect(screen.queryByRole('link', { name: /tom/i })).not.toBeInTheDocument()
  })

  it('ante una urgencia da el teléfono de urgencias de TIMU, no el primero de sus teléfonos', async () => {
    // R4-CIE-02: decía «llama a la línea de emergencias» sin número. Respuesta 54 de TIMU (2026-12-04):
    // las urgencias las atiende el número de Comercial, que tiene su propio campo en Datos de TIMU.
    const user = userEvent.setup()
    renderizar(<PortalInicio />)
    await user.click(await screen.findByRole('button', { name: /hablar con un veterinario/i }))
    const modal = await screen.findByRole('dialog')
    expect(await within(modal).findByText(/¿Es una urgencia\?/)).toBeInTheDocument()
    expect(within(modal).getByRole('link', { name: /318/ })).toHaveAttribute('href', 'tel:+573184140551')
    expect(within(modal).queryByRole('link', { name: /604/ })).not.toBeInTheDocument()
  })

  it('sin teléfono de urgencias ofrece el WhatsApp de TIMU, no el primero de sus teléfonos', async () => {
    server.use(
      http.get(`${API}/institucional`, () =>
        HttpResponse.json({ telefonos: ['+576044440000'], whatsapp: '+573001234567', telefono_urgencias: null }),
      ),
    )
    const user = userEvent.setup()
    renderizar(<PortalInicio />)
    await user.click(await screen.findByRole('button', { name: /hablar con un veterinario/i }))
    const modal = await screen.findByRole('dialog')
    const aviso = (await within(modal).findByText(/¿Es una urgencia\?/)).closest('p')!
    expect(within(aviso).getByRole('link', { name: 'Escríbenos por WhatsApp' })).toHaveAttribute('href', expect.stringContaining('573001234567'))
    expect(within(aviso).queryByRole('link', { name: /604/ })).not.toBeInTheDocument()
  })

  it('pide orientación virtual solo sobre las mascotas activas', async () => {
    let enviado: unknown = null
    server.use(
      http.post(`${API}/portal/orientacion-virtual`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ id: 'v1', estado: 'en_espera' }, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalInicio />)
    await user.click(await screen.findByRole('button', { name: /hablar con un veterinario/i }))
    const modal = await screen.findByRole('dialog')
    await waitFor(() => expect(within(modal).getByRole('option', { name: 'Luna' })).toBeInTheDocument())
    expect(within(modal).queryByRole('option', { name: 'Tom' })).not.toBeInTheDocument()
    await user.type(within(modal).getByLabelText('Cuéntanos qué pasa'), ' No quiere comer ')
    await user.click(within(modal).getByRole('button', { name: 'Enviar consulta' }))
    expect(await within(modal).findByRole('status')).toHaveTextContent('Recibimos tu consulta')
    expect(enviado).toEqual({ mascota_id: LUNA.id, motivo: 'No quiere comer' })
    expect(within(modal).queryByRole('button', { name: 'Enviar consulta' })).not.toBeInTheDocument()
  })

  it('explica por qué no se pudo enviar la consulta', async () => {
    server.use(
      http.post(`${API}/portal/orientacion-virtual`, () =>
        HttpResponse.json({ detail: 'Tu plan no incluye orientación virtual' }, { status: 422 }),
      ),
    )
    const user = userEvent.setup()
    renderizar(<PortalInicio />)
    await user.click(await screen.findByRole('button', { name: /hablar con un veterinario/i }))
    const modal = await screen.findByRole('dialog')
    await waitFor(() => expect(within(modal).getByRole('option', { name: 'Luna' })).toBeInTheDocument())
    await user.type(within(modal).getByLabelText('Cuéntanos qué pasa'), 'No quiere comer')
    await user.click(within(modal).getByRole('button', { name: 'Enviar consulta' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('no incluye orientación virtual')
  })

  it('explica por qué no cargó el plan', async () => {
    server.use(http.get(`${API}/portal/plan`, () => HttpResponse.json({ detail: 'Sin conexión' }, { status: 503 })))
    renderizar(<PortalInicio />)
    expect(await screen.findByText(/No pudimos cargar tu plan/)).toBeInTheDocument()
  })
})

describe('mascotas', () => {
  function abrirMascota() {
    renderizar(
      <Routes>
        <Route path="/portal/mascotas/:mascotaId" element={<PortalMascota />} />
      </Routes>,
      { ruta: `/portal/mascotas/${LUNA.id}` },
    )
    return userEvent.setup()
  }

  const carnet = (cambios = {}) =>
    http.get(`${API}/portal/mascotas/:id/carnet`, () =>
      HttpResponse.json({ mascota: { id: LUNA.id, nombre: 'Luna' }, aplicados: [], vencidos: [], proximos: [], ...cambios }),
    )

  it('la familia sube y quita la foto de su mascota', async () => {
    const pedidos: string[] = []
    let conFoto = false
    server.use(
      carnet(),
      http.get(`${API}/portal/mi-familia`, () =>
        HttpResponse.json({ ...FAMILIA_CON_BAJA, mascotas: [{ ...LUNA, foto_url: conFoto ? 'https://s3/luna.png' : null }] }),
      ),
      http.put(`${API}/portal/mascotas/:id/foto`, async ({ request, params }) => {
        pedidos.push(`PUT ${String(params.id)} ${(await request.text()).includes('name="foto"')}`)
        conFoto = true
        return HttpResponse.json({ ...LUNA, foto_url: 'https://s3/luna.png' })
      }),
      http.delete(`${API}/portal/mascotas/:id/foto`, ({ params }) => {
        pedidos.push(`DELETE ${String(params.id)}`)
        conFoto = false
        return HttpResponse.json({ ...LUNA, foto_url: null })
      }),
    )
    const user = abrirMascota()
    await user.upload(await screen.findByLabelText('Subir foto'), new File(['png'], 'luna.png', { type: 'image/png' }))
    expect(await screen.findByRole('img', { name: 'Foto de Luna' })).toHaveAttribute('src', 'https://s3/luna.png')
    await user.click(screen.getByRole('button', { name: 'Quitar foto' }))
    await waitFor(() => expect(screen.queryByRole('img', { name: 'Foto de Luna' })).not.toBeInTheDocument())
    expect(pedidos).toEqual([`PUT ${LUNA.id} true`, `DELETE ${LUNA.id}`])
  })

  it('explica por qué no pudo guardar la foto', async () => {
    server.use(
      carnet(),
      http.put(`${API}/portal/mascotas/:id/foto`, () =>
        HttpResponse.json({ detail: 'Tipo de archivo no permitido' }, { status: 422 }),
      ),
    )
    const user = abrirMascota()
    await user.upload(await screen.findByLabelText('Subir foto'), new File(['x'], 'x.png', { type: 'image/png' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Tipo de archivo no permitido')
  })

  it('solo lista las mascotas activas, con su raza o su especie', async () => {
    renderizar(<PortalMascotas />)
    expect(await screen.findByRole('link', { name: /luna/i })).toHaveTextContent('Criolla')
    expect(screen.queryByRole('link', { name: /tom/i })).not.toBeInTheDocument()
  })

  it('el carnet distingue lo aplicado de lo programado', async () => {
    server.use(
      carnet({
        aplicados: [
          { id: 'a1', nombre: 'Rabia', dosis: 1, fecha_aplicacion: '2026-09-01' },
          { id: 'a2', nombre: 'Desparasitación interna', dosis: 1, fecha_aplicacion: '2026-09-05', peso_kg: 8.4, aplicado_por: 'Dra. Paula Gómez' },
        ],
        proximos: [{ id: 'p1', nombre: 'Polivalente', dosis: 2, fecha_programada: '2026-12-01' }],
      }),
    )
    abrirMascota()
    expect(await screen.findByRole('heading', { name: 'Luna' })).toBeInTheDocument()
    expect((await screen.findAllByText('Aplicada')).length).toBe(2)
    expect(screen.getByText(/por Dra\. Paula Gómez · pesaba 8,4 kg/)).toBeInTheDocument()
    expect(screen.getByText('Polivalente').closest('li')).toHaveTextContent('Dosis 2 · el 1 dic')
    expect(screen.queryByText(/no tiene vacunas/)).not.toBeInTheDocument()
  })

  it('sin preventivos lo dice y explica si el PDF falla', async () => {
    server.use(
      carnet(),
      http.post(`${API}/portal/mascotas/:id/carnet/pdf`, () => HttpResponse.json({ detail: 'Generador caído' }, { status: 503 })),
    )
    const user = abrirMascota()
    expect(await screen.findByText(/^Aún no tiene vacunas ni desparasitaciones en su calendario\. Cuando el equipo/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /descargar pdf/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Generador caído')
  })

  it('la historia muestra diagnóstico y tratamiento, o dice que está vacía', async () => {
    server.use(
      carnet(),
      http.get(`${API}/portal/mascotas/:id/historia`, () =>
        HttpResponse.json([
          { id: 'h1', fecha: '2026-10-04', tipo: 'domiciliaria', motivo: 'Rasca el oído', diagnostico: null, tratamiento: 'Gotas', examen_fisico: null, estado: 'firmada' },
        ]),
      ),
    )
    const user = abrirMascota()
    await user.click(await screen.findByRole('tab', { name: 'Historia clínica' }))
    expect(await screen.findByText('Tratamiento: Gotas')).toBeInTheDocument()
    expect(screen.queryByText(/Diagnóstico:/)).not.toBeInTheDocument()
  })

  it('mientras carga su plan no dice que no está en uno, y después lo muestra', async () => {
    // Se leía «Luna no está en un plan vigente.» un instante en cada carga (visto el 2026-12-30).
    let responder = () => {}
    const espera = new Promise<void>((r) => (responder = r))
    server.use(carnet(), http.get(`${API}/portal/plan`, async () => { await espera; return HttpResponse.json(PLAN) }))
    const user = abrirMascota()
    await user.click(await screen.findByRole('tab', { name: 'Su plan' }))
    const panel = screen.getByRole('tabpanel', { name: 'Su plan' })
    expect(within(panel).getByRole('status')).toHaveTextContent('Cargando su plan…')
    expect(screen.queryByText(/no está en un plan vigente/)).not.toBeInTheDocument()
    responder()
    expect(await within(panel).findByRole('heading', { name: /Colita Feliz/ })).toBeInTheDocument()
  })

  it('si su plan no se pudo cargar lo dice, en vez de negar que lo tenga', async () => {
    server.use(carnet(), http.get(`${API}/portal/plan`, () => HttpResponse.json({ detail: 'Caído' }, { status: 503 })))
    const user = abrirMascota()
    await user.click(await screen.findByRole('tab', { name: 'Su plan' }))
    const panel = screen.getByRole('tabpanel', { name: 'Su plan' })
    expect(await within(panel).findByRole('alert')).toHaveTextContent('No pudimos cargar su plan.')
    expect(screen.queryByText(/no está en un plan vigente/)).not.toBeInTheDocument()
  })

  it('si al abrir la pestaña falla la recarga, sigue enseñando el plan que ya tenía', async () => {
    let cae = false
    let caidas = 0
    server.use(
      carnet(),
      http.get(`${API}/portal/plan`, () => {
        if (!cae) return HttpResponse.json(PLAN)
        caidas += 1
        return HttpResponse.json(null, { status: 503 })
      }),
    )
    const user = abrirMascota()
    await screen.findByText(/Colita Feliz/)
    cae = true
    await user.click(screen.getByRole('tab', { name: 'Su plan' }))
    await waitFor(() => expect(caidas).toBeGreaterThan(0))
    const panel = screen.getByRole('tabpanel', { name: 'Su plan' })
    await expect(within(panel).findByRole('alert', {}, { timeout: 300 })).rejects.toThrow()
    expect(within(panel).getByRole('heading', { name: /Colita Feliz/ })).toBeInTheDocument()
  })

  it('sin un plan vigente sí lo dice', async () => {
    server.use(carnet(), http.get(`${API}/portal/plan`, () => HttpResponse.json({ detail: 'Sin plan' }, { status: 404 })))
    const user = abrirMascota()
    await user.click(await screen.findByRole('tab', { name: 'Su plan' }))
    expect(await screen.findByText('Luna no está en un plan vigente.')).toBeInTheDocument()
  })

  it('su plan dice el cupo de frente, sin «ilimitado», y lo que no cubre entero', async () => {
    server.use(carnet(), http.get(`${API}/portal/plan`, () => HttpResponse.json(PLAN)))
    const user = abrirMascota()
    await user.click(await screen.findByRole('tab', { name: 'Su plan' }))
    expect(await screen.findByText(/sin tope de usos este año/)).toBeInTheDocument()
    expect(screen.getByText(/le queda 1 de 2 este mes/)).toBeInTheDocument()
    expect(screen.getByText(/le quedan 6 de 6 este año · cubre el 70 %/)).toBeInTheDocument()
    expect(screen.queryByText(/ilimitado/)).not.toBeInTheDocument()
  })

  it('en carencia, cada beneficio dice lo que da y desde qué día, sin marcarlo como disponible', obligacion('6.5-06'), async () => {
    // Composición A, decidida con el usuario el 2026-12-25: cada uno sigue en su sitio, aunque las fechas cambien.
    const [luna] = PLAN.mascotas
    const [orientacion, vacunas, consulta] = luna!.beneficios
    const beneficios = [{ ...orientacion, empieza: dentroDe(40) }, { ...vacunas, empieza: null }, { ...consulta, empieza: dentroDe(15) }]
    server.use(carnet(), http.get(`${API}/portal/plan`, () => HttpResponse.json({ ...PLAN, mascotas: [{ ...luna, afiliado_desde: dentroDe(-75), beneficios }] })))
    const user = abrirMascota()
    await user.click(await screen.findByRole('tab', { name: 'Su plan' }))
    expect(await screen.findByText(`Luna entró al plan el ${fechaEnPalabras(dentroDe(-75))}. Lo que lleva fecha empieza ese día.`)).toBeInTheDocument()
    const filas = screen.getByRole('tabpanel', { name: 'Su plan' }).querySelectorAll('.beneficios li')
    expect([...filas].map((f) => f.textContent!.trim())).toEqual([
      `Orientación veterinaria virtual: sin tope de usos desde el ${fechaEnPalabras(dentroDe(40))}`,
      'Vacunación: le queda 1 de 2 este mes',
      `Consulta médica: 6 al año desde el ${fechaEnPalabras(dentroDe(15))} · cubre el 70 %`,
    ])
    expect([...filas].map((f) => f.classList.contains('beneficio-en-espera'))).toEqual([true, false, true])
  })

  it('si el plan aún no empieza, no dice que ya entró', async () => {
    const [luna] = PLAN.mascotas
    const beneficios = [{ ...luna!.beneficios[1], empieza: dentroDe(20) }]
    server.use(carnet(), http.get(`${API}/portal/plan`, () => HttpResponse.json({ ...PLAN, mascotas: [{ ...luna, afiliado_desde: dentroDe(20), beneficios }] })))
    const user = abrirMascota()
    await user.click(await screen.findByRole('tab', { name: 'Su plan' }))
    expect(await screen.findByText(new RegExp(`2 al mes desde el ${fechaEnPalabras(dentroDe(20))}`))).toBeInTheDocument()
    expect(screen.queryByText(/entró al plan/)).not.toBeInTheDocument()
  })

  it('sin nada en carencia no habla de cuándo entró', async () => {
    server.use(carnet(), http.get(`${API}/portal/plan`, () => HttpResponse.json(PLAN)))
    const user = abrirMascota()
    await user.click(await screen.findByRole('tab', { name: 'Su plan' }))
    await screen.findByText(/le queda 1 de 2 este mes/)
    expect(screen.queryByText(/entró al plan/)).not.toBeInTheDocument()
  })

  it('con el plan en pausa, su plan lo dice de frente y no marca los beneficios como disponibles', async () => {
    // R4-CIE-02: el Inicio decía «recuperan sus beneficios» y aquí salían todos con ✓.
    server.use(carnet(), http.get(`${API}/portal/plan`, () => HttpResponse.json({ ...PLAN, estado: 'congelada', aviso_pausa: 'Mientras el plan esté en pausa no tienes ningún servicio del plan: no se agendan visitas, no se agregan peludos y no puedes hablar con un veterinario por el plan. Al pagar lo vencido, la cobertura vuelve 24 horas hábiles después.', motivo_sin_orientacion: 'Con el plan en pausa no puedes hablar con un veterinario por el plan.' })))
    const user = abrirMascota()
    await user.click(await screen.findByRole('tab', { name: 'Su plan' }))
    const aviso = await screen.findByText(/Mientras el plan esté en pausa/)
    const bloque = aviso.closest('section')!
    expect(bloque.querySelectorAll('.beneficios svg')).toHaveLength(0)
    expect(within(bloque).getByText(/sin tope de usos este año/)).toBeInTheDocument()
  })

  it('su línea solo trae lo suyo y deja agendar lo vencido con el plan al día, sin prometer que se confirma por WhatsApp', obligacion('6.5-13', 'no promete una confirmación que nada manda'), async () => {
    server.use(
      carnet(),
      http.get(`${API}/portal/plan`, () => HttpResponse.json(PLAN)),
      http.get(`${API}/portal/linea`, () =>
        HttpResponse.json({
          familia_id: FAMILIA.id,
          planes: [{ plan_id: 'p1', nombre: 'Colita Feliz', color: 'naranja', mascotas: ['Luna'] }],
          estaciones: [
            { tipo: 'cuota', referencia_id: 'q1', fecha: '2026-01-05', estado: 'vencida', titulo: 'Cuota de enero', mascota: null, mascota_id: null },
            { tipo: 'preventivo', referencia_id: 'v1', fecha: '2026-01-04', estado: 'vencida', titulo: 'Vacuna', mascota: 'Luna', mascota_id: LUNA.id },
            { tipo: 'preventivo', referencia_id: 'v2', fecha: '2026-01-04', estado: 'vencida', titulo: 'Vacuna', mascota: 'Tom', mascota_id: 'm2' },
          ],
        }),
      ),
    )
    const user = abrirMascota()
    const lista = await screen.findByRole('list', { name: 'La línea de Luna' })
    expect(lista).toHaveAttribute('data-color', 'naranja')
    expect(within(lista).getByRole('heading', { name: /1 preventivo vencido desde el/ })).toBeInTheDocument()
    expect(within(lista).queryByText(/cuota/i)).not.toBeInTheDocument()
    expect(screen.getByText('Colita Feliz')).toBeInTheDocument()
    await user.click(within(lista).getByRole('button', { name: 'Agendar' }))
    const modal = await screen.findByRole('dialog', { name: 'Agendar una cita' })
    await waitFor(() => expect(within(modal).getByLabelText('Mascota')).toHaveValue(LUNA.id))
    expect(modal).toHaveTextContent('Algunos servicios requieren autorización de TIMU antes de la atención.')
    expect(modal).not.toHaveTextContent(/whatsapp|confirm/i)
  })

  it('una mascota sin consultas lo dice', async () => {
    server.use(carnet(), http.get(`${API}/portal/mascotas/:id/historia`, () => HttpResponse.json([])))
    const user = abrirMascota()
    await user.click(await screen.findByRole('tab', { name: 'Historia clínica' }))
    expect(await screen.findByText(/^Aún no tiene consultas registradas\. Después de cada consulta/)).toBeInTheDocument()
  })
})

describe('citas', () => {
  // Con el plan activo: agendar solo se ofrece si el plan lo permite.
  beforeEach(() => server.use(http.get(`${API}/portal/plan`, () => HttpResponse.json(PLAN))))

  it('una cita que ya no se cambia dice por qué, con las palabras de la API', async () => {
    const motivo = 'Ya está en la ruta del día: para cambiarla, escríbenos por WhatsApp.'
    server.use(
      http.get(`${API}/portal/servicios`, () =>
        HttpResponse.json([cita({ id: 'a', puede_cambiar: false, puede_cancelar: true, sin_cambios: motivo })]),
      ),
    )
    renderizar(<PortalCitas />)
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    await waitFor(() => expect(proximas).toHaveTextContent(motivo))
    // Y lo que manda a escribir lleva su enlace: no es un callejón sin salida (R4-CIE-02).
    expect(await within(proximas).findByRole('link', { name: 'escríbenos por WhatsApp' })).toBeInTheDocument()
    // El título de cada cita cuelga del h1 de la página: es un h2, no un h3 (lo encontró el barrido).
    expect(within(proximas).getByRole('heading', { level: 2 })).toBeInTheDocument()
    expect(within(proximas).queryByRole('button', { name: 'Cambiar la fecha' })).not.toBeInTheDocument()
    expect(within(proximas).getByRole('button', { name: 'Cancelar' })).toBeInTheDocument()
  })

  it('«Confirmar cita» sale cuando el backend lo dice, manda la fecha vista y da la respuesta', obligacion('6.10-05', 'la familia confirma en el portal'), async () => {
    let enviado: unknown
    let estado = 'agendado'
    server.use(
      http.get(`${API}/portal/servicios`, () =>
        HttpResponse.json([
          cita({ id: 'a', estado, puede_confirmar: estado === 'agendado', indicaciones: 'Traer el carnet' }),
          cita({ id: 'b', puede_confirmar: false }),
        ]),
      ),
      http.post(`${API}/portal/servicios/a/confirmacion`, async ({ request }) => {
        enviado = await request.json()
        estado = 'confirmado'
        return HttpResponse.json(cita({ id: 'a', estado }))
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    expect(await within(proximas).findByText('Traer el carnet')).toBeInTheDocument()
    // Solo en la que se puede, y el verde de la vista sigue siendo el de agendar.
    const boton = within(proximas).getByRole('button', { name: 'Confirmar cita' })
    expect(boton).not.toHaveClass('btn-primario')
    await user.click(boton)
    const respuesta = await within(proximas).findByRole('status')
    expect(respuesta).toHaveTextContent('Listo. Tu cita quedó confirmada.')
    expect(respuesta).toHaveFocus()
    expect(enviado).toEqual({ programado_para: '2099-01-10T14:00:00Z' })
    expect(await within(proximas).findByText('Confirmada')).toBeInTheDocument()
    expect(within(proximas).queryByRole('button', { name: 'Confirmar cita' })).not.toBeInTheDocument()
  })

  it('con la ruta planeada dice entre qué horas llegamos y quién va; cerrada, no', obligacion('6.7-07', 'el portal dice la franja de llegada'), async () => {
    const visita = { llegada_desde: '2099-01-10T13:30:00Z', llegada_hasta: '2099-01-10T14:30:00Z', atiende_nombre: 'Sara Díaz' }
    server.use(http.get(`${API}/portal/servicios`, () => HttpResponse.json([cita({ id: 'a', ...visita }), cita({ id: 'b' }), cita({ id: 'c', estado: 'cancelado', ...visita })])))
    renderizar(<PortalCitas />)
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    const dichas = await within(proximas).findAllByText(/^Llegamos entre/)
    expect(dichas).toHaveLength(1)
    expect(dichas[0]).toHaveTextContent(/^Llegamos entre 8:30 a\. m\. y 9:30 a\. m\., con Sara Díaz\.$/)
  })

  it('confirmada y después cambiada de fecha, ya no dice que quedó confirmada', obligacion('6.10-05', 'la familia confirma en el portal'), async () => {
    let estado = 'agendado'
    server.use(
      http.get(`${API}/portal/servicios`, () => HttpResponse.json([cita({ id: 'a', estado, puede_confirmar: estado === 'agendado', puede_cambiar: true })])),
      http.post(`${API}/portal/servicios/a/confirmacion`, () => {
        estado = 'confirmado'
        return HttpResponse.json(cita({ id: 'a', estado }))
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: 'Confirmar cita' }))
    expect(await screen.findByText('Listo. Tu cita quedó confirmada.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Cambiar la fecha' }))
    // Con la ventana abierta el resto queda oculto a los lectores: se mira el texto, no el rol.
    expect(screen.queryByText('Listo. Tu cita quedó confirmada.')).not.toBeInTheDocument()
  })

  // Unidad 13 (decidido con el usuario el 2026-12-25): la familia no la mueve a un mes gastado, y lo sabe al
  // elegir el día, no después de escribir por qué la cambia. Ese cambio lo hace el equipo.
  it('al cambiar la fecha a un mes sin cupo dice por qué y desde cuándo sí', obligacion('6.5-06', 'lo que pasa con el cupo al mover una cita'), async () => {
    const motivo =
      'Luna ya usó lo que su plan incluye de Consulta médica en enero (1 por mes). Elige otra fecha o, si tiene que ser esta, escríbenos por WhatsApp.'
    const [gastado, desde] = [dentroDe(20), dentroDe(40)]
    server.use(
      http.get(`${API}/portal/servicios`, () => HttpResponse.json([cita({ id: 'a', puede_cambiar: true })])),
      http.get(`${API}/portal/disponibilidad`, () => HttpResponse.json([{ inicio: `${desde}T14:00:00Z`, fin: `${desde}T14:45:00Z`, disponibles: 1 }])),
      http.get(`${API}/portal/servicios/a/reprogramacion`, ({ request }) =>
        HttpResponse.json(
          new URL(request.url).searchParams.get('fecha') === gastado ? { puede: false, motivo, desde } : { puede: true, motivo: null, desde: null },
        ),
      ),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: 'Cambiar la fecha' }))
    const modal = await screen.findByRole('dialog', { name: 'Cambiar la fecha' })
    expect(await within(modal).findByRole('group', { name: 'Horarios disponibles' })).toBeInTheDocument()
    const dia = within(modal).getByLabelText('Día')
    // Se abre en el día de la cita: hoy podría ser de un mes gastado, y diría que no antes de elegir nada.
    expect(dia).toHaveValue('2099-01-10')
    // Sin día no hay nada que buscar.
    fireEvent.change(dia, { target: { value: '' } })
    expect(within(modal).getByText('Elige el día para ver los horarios.')).toBeInTheDocument()
    fireEvent.change(dia, { target: { value: gastado } })
    expect(await within(modal).findByRole('status')).toHaveTextContent(motivo)
    expect(await within(modal).findByRole('link', { name: 'escríbenos por WhatsApp' })).toBeInTheDocument()
    expect(within(modal).queryByRole('group', { name: 'Horarios disponibles' })).not.toBeInTheDocument()
    expect(within(modal).getByRole('button', { name: 'Cambiar la fecha' })).toBeDisabled()
    await user.click(within(modal).getByRole('button', { name: `Ver horarios desde el ${fechaEnPalabras(desde)}` }))
    expect(dia).toHaveValue(desde)
    expect(await within(modal).findByRole('group', { name: 'Horarios disponibles' })).toBeInTheDocument()
  })

  it('si TIMU movió la cita mientras la miraba, no la confirma y lo dice', obligacion('6.10-05', 'la familia confirma en el portal'), async () => {
    const detail = 'Esta cita cambió mientras la mirabas. Revisa su nueva fecha.'
    let pedidas = 0
    server.use(
      http.get(`${API}/portal/servicios`, () => {
        pedidas += 1
        return HttpResponse.json([cita({ id: 'a', puede_confirmar: true })])
      }),
      http.post(`${API}/portal/servicios/a/confirmacion`, () => HttpResponse.json({ detail }, { status: 409 })),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: 'Confirmar cita' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(detail)
    // La lista se vuelve a pedir: la familia ve la fecha de ahora.
    await waitFor(() => expect(pedidas).toBeGreaterThan(1))
  })

  it('cada próxima ofrece lo que el backend acepta; las pasadas están en su pestaña', async () => {
    const pedidas: (string | null)[] = []
    server.use(
      http.get(`${API}/portal/servicios`, ({ request }) => {
        const pasados = new URL(request.url).searchParams.get('incluir_pasados')
        pedidas.push(pasados)
        return HttpResponse.json(
          pasados
            ? [cita({ id: 'a' }), cita({ id: 'b', estado: 'completado', mascota_id: null, programado_para: '2026-01-10T14:00:00Z' })]
            : [cita({ id: 'a' }), cita({ id: 'c', estado: 'pendiente_autorizacion', falta_autorizacion: ['familia'] })],
        )
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    expect(await within(proximas).findAllByText('· Luna')).toHaveLength(2)
    // Solo la programada cambia de fecha; las dos se pueden cancelar.
    expect(within(proximas).getAllByRole('button', { name: 'Cambiar la fecha' })).toHaveLength(1)
    expect(within(proximas).getAllByRole('button', { name: 'Cancelar' })).toHaveLength(2)
    // La que espera la autorización de la familia se la pide (unidad 7c).
    // El «escríbenos por WhatsApp» de la explicación es su enlace (R4-CIE-02, unidad 8c).
    expect(proximas).toHaveTextContent('Falta tu autorización: escríbenos por WhatsApp para darla. La fecha es una propuesta.')
    expect(within(proximas).getByRole('link', { name: 'escríbenos por WhatsApp' })).toBeInTheDocument()
    await user.click(screen.getByRole('tab', { name: 'Pasadas' }))
    const anteriores = await screen.findByRole('list', { name: 'Citas pasadas' })
    expect(within(anteriores).getByText('Atendida')).toBeInTheDocument()
    expect(within(anteriores).queryByRole('button')).not.toBeInTheDocument()
    expect(pedidas).toEqual([null, 'true'])
  })

  it('con el plan en pausa, Peludos no ofrece agregar uno y dice por qué antes del formulario', async () => {
    const motivo = 'Tu plan está en pausa por cuotas vencidas: al pagarlas, podrás agregar un peludo.'
    server.use(http.get(`${API}/portal/plan`, () => HttpResponse.json({ ...PLAN, estado: 'congelada', motivo_sin_alta: motivo })))
    renderizar(<PortalMascotas />)
    expect(await screen.findByText(motivo)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ir a tus pagos' })).toHaveAttribute('href', '/portal/pagos')
    expect(screen.queryByRole('link', { name: /agregar un peludo/i })).not.toBeInTheDocument()
  })

  it('con el plan al día, Peludos ofrece agregar uno', async () => {
    server.use(http.get(`${API}/portal/plan`, () => HttpResponse.json(PLAN)))
    renderizar(<PortalMascotas />)
    expect(await screen.findByRole('link', { name: /agregar un peludo/i })).toHaveAttribute('href', '/portal/mascotas/nueva')
  })

  it('Peludos dice «Perro» como el alta, no el nombre del catálogo (DEU-80)', async () => {
    server.use(
      http.get(`${API}/portal/plan`, () => HttpResponse.json(PLAN)),
      http.get(`${API}/catalogos/especies`, () => HttpResponse.json([{ codigo: 'canino', nombre: 'Canino', activa: true }])),
      http.get(`${API}/portal/mi-familia`, () =>
        HttpResponse.json({ ...FAMILIA, mascotas: [{ ...FAMILIA.mascotas![0]!, especie: 'canino', raza: 'Criolla' }] }),
      ),
    )
    renderizar(<PortalMascotas />)
    expect(await screen.findByText(/Perro · Criolla/)).toBeInTheDocument()
    expect(screen.queryByText(/Canino/)).not.toBeInTheDocument()
  })

  it('«escríbenos por WhatsApp» es un enlace al WhatsApp de TIMU', async () => {
    // R4-CIE-02: ninguno de los «escríbenos» del portal era un enlace.
    renderizar(<PortalDatos />)
    expect(await screen.findByRole('link', { name: 'escríbenos por WhatsApp' })).toHaveAttribute('href', 'https://wa.me/573001234567')
  })

  it('con el plan en pausa no ofrece agendar y lleva a pagar', async () => {
    server.use(http.get(`${API}/portal/plan`, () => HttpResponse.json({ ...PLAN, estado: 'congelada', motivo_sin_agendar: 'Tu plan está en pausa por cuotas vencidas: al pagarlas, la cobertura vuelve 24 horas hábiles después y podrás agendar.' })))
    renderizar(<PortalCitas />)
    expect(await screen.findByText(/Tu plan está en pausa por cuotas vencidas/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ir a tus pagos' })).toHaveAttribute('href', '/portal/pagos')
    expect(screen.queryByRole('button', { name: /agendar/i })).not.toBeInTheDocument()
  })

  it('cambia la fecha a un horario con cupo y explica un rechazo', async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/portal/servicios`, () => HttpResponse.json([cita({})])),
      http.post(`${API}/portal/servicios/s1/reprogramacion`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ detail: 'Ese horario ya se ocupó' }, { status: 409 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: 'Cambiar la fecha' }))
    const modal = await screen.findByRole('dialog')
    const horarios = await within(modal).findByRole('group', { name: 'Horarios disponibles' })
    expect(within(horarios).getAllByRole('button')).toHaveLength(1)
    await user.click(within(horarios).getByRole('button'))
    await user.type(within(modal).getByLabelText('¿Por qué la cambias?'), ' Viaje ')
    await user.click(within(modal).getByRole('button', { name: 'Cambiar la fecha' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Ese horario ya se ocupó')
    expect(enviado).toEqual({ inicio: '2099-01-10T15:00:00Z', motivo: 'Viaje' })
  })

  it('cancela una cita con su motivo, confirmando en rojo, y explica un rechazo', async () => {
    const motivos: unknown[] = []
    server.use(
      http.get(`${API}/portal/servicios`, () => HttpResponse.json([cita({})])),
      http.post(`${API}/portal/servicios/s1/cancelacion`, async ({ request }) => {
        motivos.push(await request.json())
        return motivos.length === 1
          ? HttpResponse.json({ detail: 'Faltan menos de 12 horas' }, { status: 422 })
          : HttpResponse.json(cita({ estado: 'cancelado' }))
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: 'Cancelar' }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByLabelText('¿Por qué la cancelas?'), 'Viaje')
    const confirmar = within(modal).getByRole('button', { name: 'Cancelar la cita' })
    expect(confirmar).toHaveClass('btn-peligro')
    await user.click(confirmar)
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Faltan menos de 12 horas')
    await user.click(within(modal).getByRole('button', { name: 'Cancelar la cita' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(motivos).toEqual([{ motivo: 'Viaje', estado: 'agendado' }, { motivo: 'Viaje', estado: 'agendado' }])
  })

  it('el selector de horario guía hasta elegir tipo y avisa días sin cupo o sin agenda', async () => {
    server.use(
      http.get(`${API}/portal/disponibilidad`, () => HttpResponse.json([{ inicio: '2099-01-10T13:00:00Z', fin: '', disponibles: 0 }])),
      http.get(`${API}/portal/preventivos`, () => HttpResponse.json([])),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: /agendar una cita/i }))
    const modal = await screen.findByRole('dialog')
    expect(within(modal).getByText('Elige el tipo de visita para ver los horarios.')).toBeInTheDocument()
    await waitFor(() => expect(within(modal).getByRole('option', { name: 'Vacunación · en casa' })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByLabelText('Qué necesitas'), 'vacunacion')
    expect(await within(modal).findByText('No hay horarios ese día. Prueba otra fecha.')).toBeInTheDocument()
    // Sin preventivos de ese tipo por agendar lo dice, y no hay qué agendar.
    expect(await within(modal).findByText('Luna no tiene preventivos de este tipo por agendar.')).toBeInTheDocument()
    expect(within(modal).getByRole('button', { name: 'Agendar' })).toBeDisabled()

    server.use(http.get(`${API}/portal/disponibilidad`, () => HttpResponse.json({ detail: 'Agenda en mantenimiento' }, { status: 503 })))
    const dia = within(modal).getByLabelText('Día')
    await user.clear(dia)
    await user.type(dia, '2099-02-01')
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Agenda en mantenimiento')
  })

  it('una visita preventiva es la de un preventivo concreto, que se elige', async () => {
    let enviado: { url: string; cuerpo: unknown } | null = null
    server.use(
      http.get(`${API}/portal/disponibilidad`, () => HttpResponse.json([{ inicio: '2099-01-10T14:00:00Z', fin: '', disponibles: 1 }])),
      http.get(`${API}/portal/preventivos`, () =>
        HttpResponse.json([
          { id: 'e1', mascota_id: LUNA.id, mascota_nombre: 'Luna', nombre: 'Antirrábica canina, refuerzo', fecha_programada: '2026-11-04', vencido: true, tipo_servicio_codigo: 'vacunacion' },
          { id: 'e2', mascota_id: LUNA.id, mascota_nombre: 'Luna', nombre: 'Desparasitación interna canina, dosis 2', fecha_programada: '2026-12-01', vencido: false, tipo_servicio_codigo: 'desparasitacion' },
        ]),
      ),
      http.post(`${API}/portal/preventivos/:id/visita`, async ({ request }) => {
        enviado = { url: new URL(request.url).pathname, cuerpo: await request.json() }
        return HttpResponse.json(cita({ id: 's9', tipo_codigo: 'vacunacion', programado_para: '2099-01-10T14:00:00Z' }), { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: /agendar una cita/i }))
    const modal = await screen.findByRole('dialog')
    await waitFor(() => expect(within(modal).getByRole('option', { name: 'Vacunación · en casa' })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByLabelText('Qué necesitas'), 'vacunacion')
    // Solo los de ese tipo, dichos como en la bandeja.
    const cual = await within(modal).findByLabelText('Cuál')
    expect(within(cual).getAllByRole('option').map((o) => o.textContent)).toEqual(['Elige', 'Antirrábica canina, refuerzo · tocaba el mié 4 nov'])
    await user.selectOptions(cual, 'e1')
    await user.click(await within(modal).findByRole('button', { pressed: false }))
    await user.click(within(modal).getByRole('button', { name: 'Agendar' }))
    expect(await within(modal).findByText(/tu cita quedó/i)).toBeInTheDocument()
    expect(enviado).toEqual({ url: '/api/v1/portal/preventivos/e1/visita', cuerpo: { inicio: '2099-01-10T14:00:00Z' } })
  })

  it('explica por qué no se pudo agendar', async () => {
    server.use(
      http.post(`${API}/portal/servicios`, () => HttpResponse.json({ detail: 'Tu plan no cubre este servicio' }, { status: 422 })),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: /agendar una cita/i }))
    const modal = await screen.findByRole('dialog')
    await waitFor(() => expect(within(modal).getByRole('option', { name: 'Consulta domiciliaria · en casa' })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByLabelText('Qué necesitas'), 'consulta_domiciliaria')
    await user.click(await within(modal).findByRole('button', { pressed: false }))
    await user.type(within(modal).getByLabelText('¿Algo que debamos saber? (opcional)'), 'Perro nervioso')
    await user.click(within(modal).getByRole('button', { name: 'Agendar' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Tu plan no cubre este servicio')
  })
})

describe('pagos', () => {
  it('sin contrato no ofrece pagar', async () => {
    server.use(http.get(`${API}/portal/estado-cuenta`, () => HttpResponse.json({ detail: 'Sin contrato' }, { status: 404 })))
    renderizar(<PortalPagos />)
    expect(await screen.findByText(/Aún no tienes un plan con cuotas/)).toBeInTheDocument()
    expect(await screen.findByText(/^Aún no tienes pagos\. Los que hagas/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Pagar/ })).not.toBeInTheDocument()
  })

  it('con una sola cuota, un solo verde que la paga y lleva a la pasarela', async () => {
    const asignar = vi.fn()
    let cuerpo: unknown = null
    vi.stubGlobal('location', { ...window.location, assign: asignar })
    server.use(
      http.post(`${API}/portal/pagos`, async ({ request }) => {
        cuerpo = await request.json()
        return HttpResponse.json({ pago: { id: 'p1' }, enlace_pago: 'https://checkout.wompi.co/p/?reference=X' }, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalPagos />)
    expect(await screen.findByText(/vence el jue 5 nov/)).toBeInTheDocument()
    const pagar = screen.getAllByRole('button', { name: /^Pagar/ })
    expect(pagar).toHaveLength(1)
    expect(pagar[0]).toHaveClass('btn-primario')
    await user.click(pagar[0]!)
    await waitFor(() => expect(asignar).toHaveBeenCalledWith('https://checkout.wompi.co/p/?reference=X'))
    expect(cuerpo).toEqual({})
  })

  it('dice de qué plan es la cuenta, con su color', async () => {
    server.use(http.get(`${API}/portal/plan`, () => HttpResponse.json(PLAN)))
    renderizar(<PortalPagos />)
    const marca = (await screen.findByText('Colita Feliz')).closest('.portal-plan-marca')!
    expect(marca.querySelector('.marcador-plan')).toHaveAttribute('data-color', 'naranja')
  })

  it('con varias cuotas, el verde paga todo y cada una se paga sola', async () => {
    let cuerpo: unknown = null
    const dos = [CUENTA.cuotas[0]!, { ...CUENTA.cuotas[0]!, id: 'q2', periodo: '2026-12', fecha_vencimiento: '2026-12-05' }]
    server.use(
      http.get(`${API}/portal/estado-cuenta`, () => HttpResponse.json({ ...CUENTA, saldo_pendiente: '150000.00', cuotas: dos })),
      http.post(`${API}/portal/pagos`, async ({ request }) => {
        cuerpo = await request.json()
        return HttpResponse.json({ detail: 'Pasarela no disponible' }, { status: 503 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalPagos />)
    expect(await screen.findByRole('button', { name: /^Pagar \$\s150\.000$/ })).toHaveClass('btn-primario')
    const unaPorUna = screen.getAllByRole('button', { name: 'Pagar esta' })
    expect(unaPorUna).toHaveLength(2)
    expect(document.querySelectorAll('.btn-primario')).toHaveLength(1)
    await user.click(unaPorUna[1]!)
    expect(await screen.findByRole('alert')).toHaveTextContent('Pasarela no disponible')
    expect(cuerpo).toEqual({ cuota_id: 'q2' })
  })

  it('con todo vencido lo dice una vez, sin una pastilla por fila, y dice qué cambia al pagar', async () => {
    const vencidas = [
      { ...CUENTA.cuotas[0]!, dias_mora: 6 },
      { ...CUENTA.cuotas[0]!, id: 'q2', periodo: '2026-10', dias_mora: 36 },
    ]
    server.use(
      http.get(`${API}/portal/plan`, () => HttpResponse.json({ ...PLAN, estado: 'congelada', motivo_sin_agendar: 'Tu plan está en pausa por cuotas vencidas: al pagarlas, la cobertura vuelve 24 horas hábiles después y podrás agendar.' })),
      http.get(`${API}/portal/estado-cuenta`, () =>
        HttpResponse.json({ ...CUENTA, saldo_pendiente: '150000.00', saldo_vencido: '150000.00', cuotas: vencidas }),
      ),
    )
    renderizar(<PortalPagos />)
    expect(await screen.findByText(/todo vencido/)).toBeInTheDocument()
    expect(await screen.findByText(/tu plan sale de la pausa/)).toBeInTheDocument()
    expect(screen.queryByText('Vencida')).not.toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: 'Pagar esta' })[0]).toHaveClass('btn-plano')
  })

  it('antes de pagar dice que el pago es en Wompi, y el próximo cobro va aparte de lo que se debe', async () => {
    renderizar(<PortalPagos />)
    const verde = await screen.findByRole('button', { name: /^Pagar \$\s75\.000$/ })
    const saldo = verde.closest('.portal-saldo')!
    expect(saldo).toHaveTextContent(/El pago se hace en Wompi/)
    // DEU-77: el próximo cobro se leía junto al saldo, como si fuera parte de la deuda.
    expect(saldo).not.toHaveTextContent(/Próxima cuota/)
    const proximo = screen.getByRole('heading', { name: 'Próxima cuota' }).closest('section')!
    expect(proximo).toHaveTextContent(/\$\s75\.000 el/)
  })

  it('con varias vencidas y el plan en pausa, avisa antes de «Pagar esta» que una sola no lo saca de la pausa', async () => {
    const vencidas = [
      { ...CUENTA.cuotas[0]!, dias_mora: 6 },
      { ...CUENTA.cuotas[0]!, id: 'q2', periodo: '2026-10', dias_mora: 36 },
    ]
    server.use(
      http.get(`${API}/portal/plan`, () => HttpResponse.json({ ...PLAN, estado: 'congelada' })),
      http.get(`${API}/portal/estado-cuenta`, () =>
        HttpResponse.json({ ...CUENTA, saldo_pendiente: '150000.00', saldo_vencido: '150000.00', cuotas: vencidas }),
      ),
    )
    renderizar(<PortalPagos />)
    const cuotas = (await screen.findByRole('heading', { name: 'Cuotas por pagar' })).closest('section')!
    expect(await within(cuotas).findByText(/el plan puede seguir en pausa por las otras/)).toBeInTheDocument()
  })

  it('un pago rechazado está en el historial diciendo que no se cobró', async () => {
    server.use(
      http.get(`${API}/portal/pagos`, () =>
        HttpResponse.json([{ id: 'p2', referencia_externa: 'R2', valor: '75000.00', estado: 'rechazado', fecha_pago: null, created_at: '2026-11-01T14:00:00Z' }]),
      ),
    )
    renderizar(<PortalPagos />)
    const historial = await screen.findByRole('heading', { name: 'Tu historial de pagos' })
    expect(await screen.findByText(/No se cobró/)).toBeInTheDocument()
    expect(historial.closest('section')).toHaveTextContent('No se cobró')
  })

  it('una cuota pendiente con mora se ve vencida', async () => {
    const vencida = { ...CUENTA.cuotas[0]!, dias_mora: 6 }
    server.use(http.get(`${API}/portal/estado-cuenta`, () => HttpResponse.json({ ...CUENTA, cuotas: [vencida] })))
    renderizar(<PortalPagos />)
    expect(await screen.findByText('Vencida')).toBeInTheDocument()
    expect(screen.queryByText('Pendiente')).not.toBeInTheDocument()
  })

  it('al volver de la pasarela dice qué pasó con ese pago', async () => {
    server.use(
      http.get(`${API}/portal/pagos`, () =>
        HttpResponse.json([{ id: 'p2', referencia_externa: 'R2', valor: '75000.00', estado: 'rechazado', fecha_pago: null, created_at: '2026-11-01T14:00:00Z' }]),
      ),
    )
    renderizar(
      <Routes>
        <Route path="/portal/pagos/:pagoId" element={<PortalPagos />} />
      </Routes>,
      { ruta: '/portal/pagos/p2' },
    )
    expect(await screen.findByRole('status')).toHaveTextContent('no se hizo ningún cobro')
  })

  it('el comprobante solo existe para pagos aprobados y explica si falla', async () => {
    server.use(
      http.get(`${API}/portal/pagos`, () =>
        HttpResponse.json([
          { id: 'p1', referencia_externa: 'R1', valor: '75000.00', estado: 'aprobado', fecha_pago: '2026-10-05T15:00:00Z', created_at: '2026-10-05T14:00:00Z' },
          { id: 'p2', referencia_externa: 'R2', valor: '75000.00', estado: 'pendiente', fecha_pago: null, created_at: '2026-11-01T14:00:00Z' },
        ]),
      ),
      http.get(`${API}/portal/pagos/p1/comprobante`, () => HttpResponse.json({ detail: 'No disponible' }, { status: 503 })),
    )
    const user = userEvent.setup()
    renderizar(<PortalPagos />)
    const comprobantes = await screen.findAllByRole('button', { name: /comprobante/i })
    expect(comprobantes).toHaveLength(1)
    await user.click(comprobantes[0]!)
    expect(await screen.findByRole('alert')).toHaveTextContent('No pudimos descargar el comprobante.')
  })
})

describe('mis datos', () => {
  it('lista sus documentos con el tipo y la mascota, o dice que no tiene', async () => {
    server.use(
      http.get(`${API}/portal/documentos`, () =>
        HttpResponse.json([
          {
            archivo_id: 'a1',
            documento_id: 'd1',
            origen: 'subido',
            categoria: 'examen_externo',
            descripcion: 'Ecografía de Luna',
            mascota_id: FAMILIA.mascotas?.[0]?.id,
            nombre: 'eco.pdf',
            content_type: 'application/pdf',
            tamano_bytes: 1000,
            visible_familia: true,
            creado_en: '2026-11-02T15:00:00Z',
            url: 'https://s3/eco.pdf',
          },
          {
            archivo_id: 'a2',
            origen: 'contrato',
            descripcion: 'Contrato TM-0001',
            nombre: 'contrato.pdf',
            content_type: 'application/pdf',
            tamano_bytes: 1000,
            visible_familia: true,
            creado_en: '2026-10-01T15:00:00Z',
            url: 'https://s3/contrato.pdf',
          },
        ]),
      ),
    )
    renderizar(<PortalDatos />)
    const lista = await screen.findByRole('list', { name: 'Tus documentos' })
    expect(within(lista).getByRole('link', { name: 'Ecografía de Luna' })).toHaveAttribute('href', 'https://s3/eco.pdf')
    expect(within(lista).getByText(/Documento · Luna · lun 2 nov/)).toBeInTheDocument()
    expect(within(lista).getByRole('link', { name: 'Contrato TM-0001' })).toBeInTheDocument()
  })

  it('dice que todavía no tiene documentos', async () => {
    renderizar(<PortalDatos />)
    expect(await screen.findByText(/Todavía no tienes documentos/)).toBeInTheDocument()
  })

  it('explica si no pudo cargar sus documentos', async () => {
    server.use(http.get(`${API}/portal/documentos`, () => HttpResponse.json({ detail: 'Fallo' }, { status: 500 })))
    renderizar(<PortalDatos />)
    expect(await screen.findByText(/No pudimos cargar tus documentos/)).toBeInTheDocument()
  })

  it('el titular y el documento se leen pero no se editan', async () => {
    renderizar(<PortalDatos />)
    expect(await screen.findByText(FAMILIA.titular_nombre)).toBeInTheDocument()
    expect(screen.queryByLabelText('Titular')).not.toBeInTheDocument()
    expect(screen.getByText(/escríbenos por WhatsApp/)).toBeInTheDocument()
  })

  it('sin contrato vigente no ofrece abrirlo, y el vacío no lo promete', async () => {
    renderizar(<PortalDatos />)
    expect(await screen.findByText(/Todavía no tienes documentos/)).not.toHaveTextContent(/contrato/i)
    expect(screen.queryByRole('button', { name: /tu contrato/i })).not.toBeInTheDocument()
  })

  it('con el contrato sin PDF tampoco ofrece abrirlo', async () => {
    // «Tu contrato» salía igual y respondía «El contrato no tiene documento generado» (2026-12-30).
    let respondido = false
    server.use(
      http.get(`${API}/portal/plan`, () => {
        respondido = true
        return HttpResponse.json({ ...PLAN, contrato_en_pdf: false })
      }),
    )
    renderizar(<PortalDatos />)
    await waitFor(() => expect(respondido).toBe(true))
    await screen.findByText(/Todavía no tienes documentos/)
    await expect(screen.findByRole('button', { name: /tu contrato/i }, { timeout: 300 })).rejects.toThrow()
  })

  it('abre el contrato en otra pestaña', async () => {
    const abrir = vi.spyOn(window, 'open').mockReturnValue(null)
    server.use(
      http.get(`${API}/portal/plan`, () => HttpResponse.json(PLAN)),
      http.get(`${API}/portal/contrato`, () => HttpResponse.json({ url: 'https://s3/contrato.pdf' })),
    )
    const user = userEvent.setup()
    renderizar(<PortalDatos />)
    await user.click(await screen.findByRole('button', { name: /tu contrato/i }))
    await waitFor(() => expect(abrir).toHaveBeenCalledWith('https://s3/contrato.pdf', '_blank', 'noopener'))
  })

  it('explica por qué no se pudo abrir el contrato', async () => {
    server.use(
      http.get(`${API}/portal/plan`, () => HttpResponse.json(PLAN)),
      http.get(`${API}/portal/contrato`, () => HttpResponse.json({ detail: 'Contrato no generado' }, { status: 404 })),
    )
    const user = userEvent.setup()
    renderizar(<PortalDatos />)
    await user.click(await screen.findByRole('button', { name: /tu contrato/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Contrato no generado')
  })

  it('confirma lo guardado y explica un rechazo', async () => {
    let llamadas = 0
    server.use(
      http.patch(`${API}/portal/mi-familia`, () => {
        llamadas += 1
        return llamadas === 1
          ? HttpResponse.json(FAMILIA)
          : HttpResponse.json({ detail: 'Celular inválido' }, { status: 422 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalDatos />)
    const correo = await screen.findByLabelText('Correo')
    await user.type(correo, 'ana@correo.co')
    await user.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Datos guardados.')
    await user.clear(screen.getByLabelText('Celular (WhatsApp)'))
    await user.type(screen.getByLabelText('Celular (WhatsApp)'), '123')
    await user.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Celular inválido')
  })
})

// Unidad 66: con la afiliación en línea por aprobar o rechazada no hay contrato, y cada página decía lo
// de quien no tiene plan («escríbenos para afiliarte», «afilia a tu peludo»), cuando la familia ya pagó.
// El mismo aviso del Inicio, con lo propio de cada página; a la familia no se le nombra el área
// («nuestro equipo», pedido por el usuario el 2026-12-05).
describe('el portal con la afiliación por aprobar', () => {
  const porAprobar = (cambios: Partial<FamiliaRead> = {}) =>
    server.use(
      http.get(`${API}/portal/mi-familia`, () =>
        HttpResponse.json({ ...FAMILIA_CON_BAJA, estado: 'prospecto', por_aprobar_desde: '2026-12-05T14:00:00Z', ...cambios }),
      ),
      http.get(`${API}/portal/estado-cuenta`, () => HttpResponse.json({ detail: 'Sin contrato' }, { status: 404 })),
    )

  it('Citas dice que podrá agendar cuando nuestro equipo la apruebe', obligacion('6.12-01', 'la aprobación de Comercial antes de activar'), async () => {
    porAprobar()
    renderizar(<PortalCitas />)
    expect(await screen.findByRole('heading', { name: 'Tu afiliación está en revisión' })).toBeInTheDocument()
    expect(screen.getByText(/Podrás agendar cuando nuestro equipo apruebe tu afiliación/)).toBeInTheDocument()
    expect(screen.queryByText(/Necesitas un plan activo/)).not.toBeInTheDocument()
  })

  it('Pagos no la invita a afiliarse: ya pagó', async () => {
    porAprobar()
    renderizar(<PortalPagos />)
    expect(await screen.findByText(/Tus cuotas aparecen aquí cuando nuestro equipo apruebe tu afiliación/)).toBeInTheDocument()
    expect(screen.queryByText(/para afiliarte/)).not.toBeInTheDocument()
  })

  it('Peludos no dice que no tiene afiliación ni que están al día', async () => {
    porAprobar()
    renderizar(<PortalMascotas />)
    expect(await screen.findByText(/Podrás agregar peludos cuando nuestro equipo apruebe tu afiliación/)).toBeInTheDocument()
    expect(screen.queryByText(/No tienes una afiliación vigente/)).not.toBeInTheDocument()
    expect(await screen.findByRole('link', { name: /luna/i })).not.toHaveTextContent('Al día')
  })

  it('agregar un peludo espera a la aprobación', async () => {
    porAprobar()
    server.use(http.get(`${API}/portal/peludos/altas`, () => HttpResponse.json([])))
    renderizar(<PortalAgregarPeludo />)
    expect(await screen.findByText(/Podrás agregar peludos cuando nuestro equipo apruebe tu afiliación/)).toBeInTheDocument()
    expect(screen.queryByText(/afilia a tu peludo/)).not.toBeInTheDocument()
  })

  it('el plan de un peludo queda activo cuando se apruebe', async () => {
    porAprobar()
    server.use(
      http.get(`${API}/portal/mascotas/:id/carnet`, () =>
        HttpResponse.json({ mascota: { id: LUNA.id, nombre: LUNA.nombre, especie: 'perro', raza: null, fecha_nacimiento: null }, aplicados: [], vencidos: [], proximos: [] }),
      ),
    )
    renderizar(
      <Routes>
        <Route path="/portal/mascotas/:mascotaId" element={<PortalMascota />} />
      </Routes>,
      { ruta: `/portal/mascotas/${LUNA.id}` },
    )
    const user = userEvent.setup()
    await user.click(await screen.findByRole('tab', { name: 'Su plan' }))
    expect(await screen.findByText(/Su plan queda activo cuando nuestro equipo apruebe tu afiliación/)).toBeInTheDocument()
    expect(screen.queryByText(/no está en un plan vigente/)).not.toBeInTheDocument()
  })

})
