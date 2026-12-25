import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { PortalInicio } from './InicioPortal'
import { PortalCitas } from './CitasPortal'
import { PortalDatos } from './DatosPortal'
import { PortalPagos } from './PagosPortal'
import { fechaEnPalabras, hoyISO } from '@/lib/formato'
import { FAMILIA, USUARIO_ADMIN } from '@/test/handlers'
import { obligacion } from '@/test/obligacion'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { EstacionRead, LineaFamiliaRead } from '@/types'

const API = '*/api/v1'
const YA_PEDIDA = 'Ya le pediste a TIMU que revise esta cita. Verás la respuesta en «Tus citas».'

const LUNA_ID = FAMILIA.mascotas![0]!.id

/** Fecha ISO a `dias` de hoy: la línea sitúa «hoy» con el reloj del navegador. */
function dentroDe(dias: number): string {
  const d = new Date()
  d.setDate(d.getDate() + dias)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

let n = 0
function estacion(dias: number, estado: EstacionRead['estado'], titulo: string, extra: Partial<EstacionRead> = {}): EstacionRead {
  n += 1
  return { tipo: 'cuota', referencia_id: `e${n}`, fecha: dentroDe(dias), estado, titulo, mascota: null, mascota_id: null, ...extra }
}

const linea = (estaciones: EstacionRead[]): LineaFamiliaRead => ({
  familia_id: FAMILIA.id,
  planes: [{ plan_id: 'p1', nombre: 'Plan Familiar', color: 'verde', mascotas: ['Luna', 'Max'] }],
  estaciones,
})

// Lo que dice la API (`portal/service.py`): por qué no se agenda y qué se puede agendar.
const MOTIVOS: Record<string, string> = { congelada: 'Tu plan está en pausa por cuotas vencidas: al pagarlas, podrás agendar.' }
const plan = (estado: string) => ({
  estado,
  motivo_sin_agendar: MOTIVOS[estado] ?? null,
  motivo_sin_alta: null,
  aviso_pausa: null,
  motivo_sin_orientacion: null as string | null,
  cobertura_vuelve: null as string | null,
  modo_atencion: 'a_domicilio',
  atencion_en_casa: null as string | null,
  consulta_en_aliada: null as string | null,
  tipos_agendables: [
    { codigo: 'consulta_domiciliaria', nombre: 'Consulta domiciliaria', modalidad: 'domiciliario' },
    { codigo: 'vacunacion', nombre: 'Vacunación', modalidad: 'preventivo' },
    { codigo: 'consulta_clinica', nombre: 'Consulta clínica', modalidad: 'clinico' },
  ],
  periodicidad: 'mensual',
  valor_periodo: '75000.00',
  valor_mensual: '75000.00',
  fecha_inicio: '2026-01-01',
  fecha_renovacion: '2027-01-01',
  mascotas: [
    { mascota_id: LUNA_ID, mascota: 'Luna', plan: 'Plan Familiar', color: 'verde', valor_mensual: '37500.00', beneficios: [] },
    { mascota_id: 'max', mascota: 'Max', plan: 'Plan Familiar', color: 'verde', valor_mensual: '37500.00', beneficios: [] },
  ],
})

const comoFamilia = [
  http.get(`${API}/auth/me`, () => HttpResponse.json({ ...USUARIO_ADMIN, rol: 'familia', perfiles: ['familia'], nombre: 'Ana Ruiz' })),
  http.get(`${API}/portal/mi-familia`, () => HttpResponse.json(FAMILIA)),
]

describe('Portal de la familia', () => {
  it('con el plan congelado explica por qué, agrupa lo vencido y solo deja pagar', async () => {
    let pagado: unknown = null
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('congelada'))),
      http.get(`${API}/portal/estado-cuenta`, () =>
        HttpResponse.json({ saldo_pendiente: '225000.00', saldo_vencido: '225000.00', cuotas: [], pagos: [] }),
      ),
      http.get(`${API}/portal/servicios`, () => HttpResponse.json([])),
      http.get(`${API}/portal/linea`, () =>
        HttpResponse.json(
          linea([
            estacion(-83, 'vencida', 'Cuota de agosto'),
            estacion(-52, 'vencida', 'Cuota de septiembre'),
            estacion(-22, 'vencida', 'Cuota de octubre'),
            estacion(-8, 'vencida', 'Vacuna', { tipo: 'preventivo', mascota: 'Luna', mascota_id: LUNA_ID }),
            estacion(-8, 'vencida', 'Vacuna', { tipo: 'preventivo', mascota: 'Max', mascota_id: 'max' }),
          ]),
        ),
      ),
      http.post(`${API}/portal/pagos`, async ({ request }) => {
        pagado = await request.json()
        return HttpResponse.json({ detail: 'Pasarela no disponible' }, { status: 503 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalInicio />)
    expect(await screen.findByRole('heading', { name: 'Hola, Ana' })).toBeInTheDocument()
    expect(await screen.findByText(/Tus 3 cuotas vencidas pausaron el plan\. Al pagar, la cobertura de Luna y Max vuelve 24 horas hábiles después/)).toBeInTheDocument()
    const lista = await screen.findByRole('list', { name: /tu línea/i })
    await within(lista).findByRole('button', { name: /^Pagar \$\s225\.000$/ })
    expect(within(lista).getAllByRole('heading')[0]).toHaveTextContent(/^3 cuotas vencidas · \$\s225\.000$/)
    expect(within(lista).getByText('Las de agosto, septiembre y octubre.')).toBeInTheDocument()
    expect(within(lista).getByRole('heading', { name: /2 preventivos vencidos desde el/ })).toBeInTheDocument()
    // Con el plan congelado no se agenda: lo dice en vez de ofrecer algo que el backend rechaza.
    expect(within(lista).getByText('Tu plan está en pausa por cuotas vencidas: al pagarlas, podrás agendar.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /agendar/i })).not.toBeInTheDocument()
    // Una sola acción verde: pagar todo lo pendiente.
    const pagar = within(lista).getByRole('button', { name: /^Pagar \$\s225\.000$/ })
    expect(document.querySelectorAll('.btn-primario')).toHaveLength(1)
    expect(pagar).toHaveClass('btn-primario')
    expect(within(lista).getByText(/^Hoy · /)).toBeInTheDocument()
    await user.click(pagar)
    expect(await screen.findByRole('alert')).toHaveTextContent('Pasarela no disponible')
    expect(pagado).toEqual({})
  })

  it('al día con preventivos vencidos, agendarlos es la acción verde', async () => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
      http.get(`${API}/portal/estado-cuenta`, () => HttpResponse.json({ saldo_pendiente: '0.00', saldo_vencido: '0.00', cuotas: [], pagos: [] })),
      http.get(`${API}/portal/servicios`, () => HttpResponse.json([])),
      http.get(`${API}/portal/linea`, () =>
        HttpResponse.json(linea([estacion(-8, 'vencida', 'Vacuna', { tipo: 'preventivo', mascota: 'Luna', mascota_id: LUNA_ID })])),
      ),
      http.get(`${API}/portal/disponibilidad`, () => HttpResponse.json([])),
    )
    const user = userEvent.setup()
    renderizar(<PortalInicio />)
    expect(await screen.findByText('Tu plan está al día. Se renueva el 1 de enero de 2027.')).toBeInTheDocument()
    const agendar = await screen.findByRole('button', { name: 'Agendar' })
    expect(agendar).toHaveClass('btn-primario')
    expect(screen.getByRole('button', { name: /agendar una cita/i })).toHaveClass('btn-secundario')
    await user.click(agendar)
    expect(await screen.findByRole('dialog', { name: 'Agendar una cita' })).toBeInTheDocument()
  })

  it('sin domicilio, los preventivos vencidos no se agendan: se piden por WhatsApp para el reembolso', obligacion('6.5-06', 'la atención según el municipio'), async () => {
    server.use(
      http.get(`${API}/auth/me`, () => HttpResponse.json({ ...USUARIO_ADMIN, rol: 'familia', perfiles: ['familia'], nombre: 'Ana Ruiz' })),
      http.get(`${API}/portal/mi-familia`, () => HttpResponse.json({ ...FAMILIA, ciudad: 'Girardota' })),
      http.get(`${API}/portal/plan`, () =>
        HttpResponse.json({
          ...plan('activa'),
          modo_atencion: 'sin_domicilio',
          atencion_en_casa: 'En Girardota no tenemos atención a domicilio.',
          tipos_agendables: [{ codigo: 'consulta_clinica', nombre: 'Consulta clínica', modalidad: 'clinico' }],
        }),
      ),
      http.get(`${API}/portal/estado-cuenta`, () => HttpResponse.json({ saldo_pendiente: '0.00', saldo_vencido: '0.00', cuotas: [], pagos: [] })),
      http.get(`${API}/portal/servicios`, () => HttpResponse.json([])),
      http.get(`${API}/portal/linea`, () =>
        HttpResponse.json(linea([estacion(-8, 'vencida', 'Vacuna', { tipo: 'preventivo', mascota: 'Luna', mascota_id: LUNA_ID })])),
      ),
    )
    renderizar(<PortalInicio />)
    const pedir = await screen.findByRole('link', { name: 'Escríbenos para autorizarlo' })
    expect(pedir).toHaveClass('btn-primario')
    expect(pedir.getAttribute('href')).toMatch(/^https:\/\/wa\.me\/573001234567\?text=/)
    expect(decodeURIComponent(pedir.getAttribute('href')!.split('text=')[1]!)).toContain('reembolso')
    expect(screen.getByText('En Girardota se aplican en una veterinaria cerca de ti, por reembolso.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Agendar' })).not.toBeInTheDocument()
  })

  it('pinta lo hecho plegado, lo que viene con su estado y paga la próxima cuota', async () => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
      http.get(`${API}/portal/estado-cuenta`, () =>
        HttpResponse.json({
          saldo_pendiente: '75000.00',
          saldo_vencido: '0.00',
          cuotas: [{ id: 'q-dic', valor: '75000.00', valor_pagado: '0.00' }],
          pagos: [],
        }),
      ),
      http.get(`${API}/portal/servicios`, () =>
        HttpResponse.json([{ id: 's-1', mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', estado: 'en_ruta', programado_para: '2099-01-01T14:00:00Z', termina_en: null }]),
      ),
      http.get(`${API}/portal/linea`, () =>
        HttpResponse.json(
          linea([
            estacion(-40, 'hecha', 'Cuota de octubre'),
            estacion(0, 'futura', 'Consulta domiciliaria', { tipo: 'servicio', referencia_id: 's-1', mascota: 'Luna', mascota_id: LUNA_ID }),
            estacion(9, 'proxima', 'Cuota de diciembre', { referencia_id: 'q-dic' }),
          ]),
        ),
      ),
    )
    const user = userEvent.setup()
    renderizar(<PortalInicio />)
    const lista = await screen.findByRole('list', { name: /tu línea/i })
    const hechas = within(lista).getByRole('button', { name: /1 hecha/ })
    expect(within(lista).queryByText(/Cuota de octubre/)).not.toBeVisible()
    await user.click(hechas)
    expect(hechas).toHaveAttribute('aria-expanded', 'true')
    expect(within(lista).getByText(/Cuota de octubre/)).toBeVisible()
    expect(within(lista).getByText('En ruta')).toBeInTheDocument()
    expect(within(lista).getByRole('button', { name: /^Pagar \$\s75\.000$/ })).toHaveClass('btn-primario')
  })

  it('con dos planes la línea va en marino y cada estación en el plan de su peludo (DEU-78)', async () => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
      http.get(`${API}/portal/linea`, () =>
        HttpResponse.json({
          ...linea([
            estacion(5, 'futura', 'Vacuna', { tipo: 'preventivo', mascota: 'Luna', mascota_id: LUNA_ID }),
            estacion(6, 'futura', 'Desparasitación', { tipo: 'preventivo', mascota: 'Max', mascota_id: 'max' }),
            estacion(9, 'futura', 'Cuota de diciembre'),
          ]),
          planes: [
            { plan_id: 'p1', nombre: 'Mi Amigo Fiel', color: 'verde', mascotas: ['Luna'] },
            { plan_id: 'p2', nombre: 'Colita Feliz', color: 'naranja', mascotas: ['Max'] },
          ],
        }),
      ),
    )
    renderizar(<PortalInicio />)
    const lista = await screen.findByRole('list', { name: /tu línea/i })
    expect(lista).toHaveAttribute('data-color', 'varios')
    const estacionDe = (texto: RegExp) => within(lista).getByText(texto).closest('li')!
    expect(estacionDe(/Vacuna · Luna/)).toHaveAttribute('data-color', 'verde')
    expect(estacionDe(/Desparasitación · Max/)).toHaveAttribute('data-color', 'naranja')
    expect(estacionDe(/Cuota de diciembre/)).not.toHaveAttribute('data-color')
  })

  it('si la línea no carga, no afirma que los peludos estén al día ni cuenta cuotas', async () => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('congelada'))),
      http.get(`${API}/portal/linea`, () => HttpResponse.json({ detail: 'Servicio no disponible' }, { status: 503 })),
    )
    renderizar(<PortalInicio />)
    expect(await screen.findByText(/No pudimos cargar tus cuotas, vacunas, desparasitaciones y visitas/)).toBeInTheDocument()
    expect(await screen.findByText(/^Tus cuotas vencidas pausaron el plan/)).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: /luna/i })).not.toHaveTextContent('Al día')
    expect(screen.queryByText(/escríbenos por WhatsApp para reactivarlo/i)).not.toBeInTheDocument()
    expect(screen.getByText('Plan Familiar')).toBeInTheDocument()
  })

  it('con el plan en pausa no muere en hoy: pone el próximo cobro, sin pagarlo, y dice qué viene', async () => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('congelada'))),
      http.get(`${API}/portal/estado-cuenta`, () =>
        HttpResponse.json({ saldo_pendiente: '75000.00', saldo_vencido: '75000.00', proximo_cobro: { valor: '75000.00', fecha: dentroDe(9) }, cuotas: [], pagos: [] }),
      ),
      http.get(`${API}/portal/linea`, () => HttpResponse.json(linea([estacion(-22, 'vencida', 'Cuota de octubre')]))),
    )
    renderizar(<PortalInicio />)
    const lista = await screen.findByRole('list', { name: /tu línea/i })
    expect(await within(lista).findByText(/Próxima cuota/)).toBeInTheDocument()
    // Esa cuota aún no existe: se paga lo vencido, no ella.
    expect(within(lista).getAllByRole('button', { name: /^Pagar/ })).toHaveLength(1)
    expect(screen.getByText('En pausa')).toBeInTheDocument()
    expect(screen.queryByText('Congelada')).not.toBeInTheDocument()
  })

  it('sin nada después de hoy, la línea cierra diciendo qué viene', async () => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('congelada'))),
      http.get(`${API}/portal/linea`, () => HttpResponse.json(linea([estacion(-22, 'vencida', 'Cuota de octubre')]))),
    )
    renderizar(<PortalInicio />)
    const lista = await screen.findByRole('list', { name: /tu línea/i })
    expect(await within(lista).findByText(/^Al ponerte al día, aquí aparecen tus próximas cuotas/)).toBeInTheDocument()
  })

  it('sin contrato invita a afiliarse en lugar de fallar', async () => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json({ detail: 'Sin plan' }, { status: 404 })),
      http.get(`${API}/portal/estado-cuenta`, () => HttpResponse.json({ detail: 'Sin contrato' }, { status: 404 })),
      http.get(`${API}/portal/servicios`, () => HttpResponse.json([])),
    )
    renderizar(<PortalInicio />)
    expect(await screen.findByText(/aún no tienes un plan activo/i)).toBeInTheDocument()
    expect(await screen.findByText(/Nada pendiente/)).toBeInTheDocument()
  })

  it('agenda una visita eligiendo mascota, tipo y horario', async () => {
    let enviado: unknown = null
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/servicios`, () => HttpResponse.json([])),
      http.get(`${API}/portal/disponibilidad`, () =>
        HttpResponse.json([{ inicio: '2099-01-10T14:00:00Z', fin: '2099-01-10T14:45:00Z', disponibles: 1 }]),
      ),
      http.post(`${API}/portal/servicios`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ id: 's1', mascota_id: 'm', tipo_codigo: 'consulta_domiciliaria', estado: 'agendado', programado_para: '2099-01-10T14:00:00Z', termina_en: null }, { status: 201 })
      }),
    )
    server.use(http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))))
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    expect(await screen.findByText(/^No tienes citas próximas\. Cuando agendes una/)).toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: /agendar una cita/i }))
    const modal = await screen.findByRole('dialog')
    await waitFor(() => expect(within(modal).getByRole('option', { name: 'Consulta domiciliaria · en casa' })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByLabelText('Qué necesitas'), 'consulta_domiciliaria')
    await user.click(await within(modal).findByRole('button', { pressed: false }))
    await user.click(within(modal).getByRole('button', { name: 'Agendar' }))
    expect(await within(modal).findByText(/tu cita quedó/i)).toBeInTheDocument()
    expect(enviado).toMatchObject({ mascota_id: FAMILIA.mascotas?.[0]?.id, tipo_codigo: 'consulta_domiciliaria', inicio: '2099-01-10T14:00:00Z' })
  })

  it('sin domicilio, Mi plan y la ventana de agendar dicen por qué no hay visitas en casa', obligacion('6.5-06', 'la atención según el municipio'), async () => {
    const texto = 'En Girardota no tenemos atención a domicilio: lo que tu plan da en casa se atiende en una veterinaria cerca de ti, por reembolso. Antes de ir, escríbenos para autorizarlo.'
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/linea`, () => HttpResponse.json(linea([]))),
      http.get(`${API}/portal/plan`, () =>
        HttpResponse.json({
          ...plan('activa'),
          modo_atencion: 'sin_domicilio',
          atencion_en_casa: texto,
          tipos_agendables: [{ codigo: 'consulta_clinica', nombre: 'Consulta clínica', modalidad: 'clinico' }],
        }),
      ),
    )
    const user = userEvent.setup()
    renderizar(<PortalInicio />)
    expect(await screen.findByText(texto)).toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: /agendar una cita/i }))
    const modal = await screen.findByRole('dialog', { name: 'Agendar una cita' })
    expect(within(modal).getByText(texto)).toBeInTheDocument()
    expect(within(modal).queryByRole('option', { name: /en casa/ })).not.toBeInTheDocument()
  })

  it('en la zona céntrica, el aviso sale al elegir algo en casa', obligacion('6.5-06', 'la atención según el municipio'), async () => {
    const texto = 'En Copacabana vamos a domicilio solo en la zona céntrica, con cita programada. Si vives fuera de ella, escríbenos antes de agendar.'
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/servicios`, () => HttpResponse.json([])),
      http.get(`${API}/portal/disponibilidad`, () => HttpResponse.json([])),
      http.get(`${API}/portal/plan`, () => HttpResponse.json({ ...plan('activa'), modo_atencion: 'zona_centrica', atencion_en_casa: texto })),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: /agendar una cita/i }))
    const modal = await screen.findByRole('dialog')
    await waitFor(() => expect(within(modal).getByRole('option', { name: 'Consulta clínica · en la clínica' })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByLabelText('Qué necesitas'), 'consulta_clinica')
    expect(within(modal).queryByText(texto)).not.toBeInTheDocument()
    await user.selectOptions(within(modal).getByLabelText('Qué necesitas'), 'consulta_domiciliaria')
    expect(within(modal).getByText(texto)).toBeInTheDocument()
  })

  it('paga una cuota y lleva a la pasarela', async () => {
    let pagada: unknown = null
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/estado-cuenta`, () =>
        HttpResponse.json({
          saldo_pendiente: '75000.00',
          saldo_vencido: '0.00',
          proximo_cobro: null,
          cuotas: [{ id: 'q1', periodo: '2026-11', tipo: 'cuota', meses: 1, fecha_vencimiento: '2026-11-05', valor: '75000.00', valor_pagado: '0.00', estado: 'pendiente', dias_mora: 0, descripcion: 'Cuota noviembre' }],
          pagos: [],
        }),
      ),
      http.get(`${API}/portal/pagos`, () => HttpResponse.json([])),
      http.post(`${API}/portal/pagos`, async ({ request }) => {
        pagada = await request.json()
        return HttpResponse.json({ detail: 'Pasarela no disponible' }, { status: 503 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalPagos />)
    await user.click(await screen.findByRole('button', { name: /^Pagar \$\s75\.000$/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Pasarela no disponible')
    // Con una sola cuota, el verde paga todo lo pendiente.
    expect(pagada).toEqual({})
  })

  it('actualiza sólo los datos que cambiaron', async () => {
    let cambios: unknown = null
    server.use(
      ...comoFamilia,
      http.patch(`${API}/portal/mi-familia`, async ({ request }) => {
        cambios = await request.json()
        return HttpResponse.json(FAMILIA)
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalDatos />)
    await user.type(await screen.findByLabelText('Dirección de las visitas'), 'Calle 80 # 15-20')
    await user.click(screen.getByRole('button', { name: 'Guardar' }))
    await waitFor(() => expect(cambios).toEqual({ direccion: 'Calle 80 # 15-20' }))
  })
})

// Unidad 8c (problema de diseño 14, textos decididos con el usuario el 2026-12-15): al elegir peludo
// y servicio, el portal pregunta si puede; si no, dice por qué con las palabras de la familia y, si
// se puede, ofrece «Pedir que TIMU lo revise» en lugar de las franjas.
describe('pedir que TIMU lo revise', () => {
  const MOTIVO = 'Luna ya usó lo que su plan incluye de Consulta domiciliaria este mes (1 por mes).'

  async function abrirYElegir(respuesta: { elegible: boolean; motivos: string[]; puede_pedir: boolean; ya_pedida?: boolean }) {
    let pedida: unknown = null
    let preguntada: URLSearchParams | null = null
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
      http.get(`${API}/portal/disponibilidad`, () => HttpResponse.json([{ inicio: '2026-12-20T14:00:00Z', fin: '2026-12-20T14:45:00Z', disponibles: 1 }])),
      http.get(`${API}/portal/elegibilidad`, ({ request }) => {
        preguntada = new URL(request.url).searchParams
        return HttpResponse.json({ desde: null, ya_pedida: false, ...respuesta })
      }),
      http.post(`${API}/portal/solicitudes`, async ({ request }) => {
        pedida = await request.json()
        return HttpResponse.json({ id: 'sol1', mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', estado: 'solicitado', programado_para: null, termina_en: null }, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: /agendar una cita/i }))
    const modal = await screen.findByRole('dialog', { name: 'Agendar una cita' })
    await waitFor(() => expect(within(modal).getByRole('option', { name: 'Consulta domiciliaria · en casa' })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByLabelText('Qué necesitas'), 'consulta_domiciliaria')
    return { user, modal, pedida: () => pedida, preguntada: () => preguntada }
  }

  it('si no puede agendarlo, dice por qué y lo pide en lugar de elegir horario', obligacion('6.5-03'), async () => {
    const { user, modal, pedida, preguntada } = await abrirYElegir({ elegible: false, motivos: [MOTIVO], puede_pedir: true })
    // Aparece en lugar de las franjas tras preguntar: se anuncia.
    expect(await within(modal).findByRole('status')).toHaveTextContent(MOTIVO)
    expect(preguntada()?.get('mascota_id')).toBe(LUNA_ID)
    expect(within(modal).queryByRole('group', { name: 'Horarios disponibles' })).not.toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: 'Agendar' })).not.toBeInTheDocument()
    const pedir = within(modal).getByRole('button', { name: 'Pedir que TIMU lo revise' })
    expect(pedir).toHaveClass('btn-primario')
    await user.type(within(modal).getByLabelText('¿Algo que debamos saber? (opcional)'), 'Tiene tos')
    await user.click(pedir)
    await waitFor(() => expect(pedida()).toEqual({ mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', observaciones: 'Tiene tos' }))
    expect(await within(modal).findByRole('status')).toHaveTextContent('Listo. Le pedimos a TIMU que revise tu solicitud. Verás la respuesta en «Tus citas».')
  })

  it('si no se puede pedir, solo dice por qué', obligacion('6.5-03'), async () => {
    const { modal } = await abrirYElegir({ elegible: false, motivos: ['Tu plan venció y no se ha renovado: escríbenos por WhatsApp para renovarlo.'], puede_pedir: false })
    expect(await within(modal).findByText(/Tu plan venció/)).toBeInTheDocument()
    // Lo que manda a escribir por WhatsApp lleva su enlace (R4-CIE-02): no es un callejón sin salida.
    expect(within(modal).getByRole('link', { name: 'escríbenos por WhatsApp' })).toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: 'Pedir que TIMU lo revise' })).not.toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: 'Agendar' })).not.toBeInTheDocument()
  })

  it('si ya la pidió, no la pide otra vez', obligacion('6.5-03'), async () => {
    const { modal } = await abrirYElegir({ elegible: false, motivos: [MOTIVO], puede_pedir: false, ya_pedida: true })
    expect(await within(modal).findByText('Ya le pediste a TIMU que revise esta cita. Verás la respuesta en «Tus citas».')).toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: 'Pedir que TIMU lo revise' })).not.toBeInTheDocument()
  })

  it('si puede, elige el horario como siempre', async () => {
    const { modal } = await abrirYElegir({ elegible: true, motivos: [], puede_pedir: false })
    expect(await within(modal).findByRole('group', { name: 'Horarios disponibles' })).toBeInTheDocument()
    expect(within(modal).getByRole('button', { name: 'Agendar' })).toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: 'Pedir que TIMU lo revise' })).not.toBeInTheDocument()
  })

  // Unidad 13 (composición y textos decididos con el usuario el 2026-12-25): si otro mes sí tiene cupo, el
  // calendario se abre en él, y el porqué solo ocupa el sitio de las franjas en un día que no lo tiene.
  describe('con el mes gastado y otro con cupo', () => {
    const desde = dentroDe(20)
    const DESDE = fechaEnPalabras(desde)

    async function abrirGastado({ tipo = 'consulta_domiciliaria', ...extra }: { tipo?: string; motivos?: string[]; puede_pedir?: boolean; ya_pedida?: boolean; si_antes?: string } = {}) {
      const pedidas: unknown[] = []
      const agendadas: unknown[] = []
      const dias: (string | null)[] = []
      server.use(
        ...comoFamilia,
        http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
        http.get(`${API}/portal/preventivos`, () => HttpResponse.json([])),
        http.get(`${API}/portal/disponibilidad`, ({ request }) => {
          const fecha = new URL(request.url).searchParams.get('fecha')
          return HttpResponse.json([{ inicio: `${fecha}T14:00:00Z`, fin: `${fecha}T14:45:00Z`, disponibles: 1 }])
        }),
        http.get(`${API}/portal/elegibilidad`, ({ request }) => {
          const fecha = new URL(request.url).searchParams.get('fecha')
          dias.push(fecha)
          return HttpResponse.json(
            fecha && fecha >= desde
              ? { elegible: true, motivos: [], desde: null, puede_pedir: false, ya_pedida: false }
              : { elegible: false, motivos: [MOTIVO], desde, puede_pedir: true, ya_pedida: false, ...extra },
          )
        }),
        http.post(`${API}/portal/solicitudes`, async ({ request }) => {
          pedidas.push(await request.json())
          return HttpResponse.json({ id: 'sol1', mascota_id: LUNA_ID, tipo_codigo: tipo, estado: 'solicitado', programado_para: null, termina_en: null }, { status: 201 })
        }),
        http.post(`${API}/portal/servicios`, async ({ request }) => {
          agendadas.push(await request.json())
          return HttpResponse.json({ id: 's1', programado_para: `${desde}T14:00:00Z` }, { status: 201 })
        }),
      )
      const user = userEvent.setup()
      renderizar(<PortalCitas />)
      await user.click(await screen.findByRole('button', { name: /agendar una cita/i }))
      const modal = await screen.findByRole('dialog', { name: 'Agendar una cita' })
      await waitFor(() => expect(within(modal).getByRole('option', { name: 'Consulta domiciliaria · en casa' })).toBeInTheDocument())
      await user.selectOptions(within(modal).getByLabelText('Qué necesitas'), tipo)
      return { user, modal, pedidas, agendadas, dias }
    }

    it('abre el calendario en el primer día con cupo, dice por qué y se agenda', obligacion('6.5-10', 'el portal abre donde hay cupo'), async () => {
      const { user, modal, agendadas } = await abrirGastado()
      const aviso = await within(modal).findByRole('status')
      expect(aviso).toHaveTextContent(`${MOTIVO} Estos horarios son desde el ${DESDE}.`)
      expect(within(modal).getByLabelText('Día')).toHaveValue(desde)
      const horarios = await within(modal).findByRole('group', { name: 'Horarios disponibles' })
      await user.click(within(horarios).getByRole('button'))
      await user.click(within(modal).getByRole('button', { name: 'Agendar' }))
      await waitFor(() =>
        expect(agendadas).toEqual([{ mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', inicio: `${desde}T14:00:00Z` }]),
      )
    })

    it('si la necesita antes, el porqué ocupa el sitio de los horarios y puede pedirla para ese día', obligacion('6.5-03', 'pedir un día sin cupo'), async () => {
      const { user, modal, pedidas } = await abrirGastado()
      await user.click(await within(modal).findByRole('button', { name: 'La necesito antes' }))
      const dia = within(modal).getByLabelText('Día')
      expect(dia).toHaveValue(hoyISO())
      // El botón que se pulsó desaparece: el foco va al día, que es lo que se elige ahora (WCAG 2.4.3).
      expect(dia).toHaveFocus()
      const pedir = await within(modal).findByRole('button', { name: 'Pedir que TIMU lo revise' })
      expect(pedir).toHaveClass('btn-primario')
      expect(within(modal).getByRole('status')).toHaveTextContent(MOTIVO)
      expect(within(modal).getByRole('status')).not.toHaveTextContent('Estos horarios')
      expect(within(modal).queryByRole('group', { name: 'Horarios disponibles' })).not.toBeInTheDocument()
      expect(within(modal).queryByRole('button', { name: 'Agendar' })).not.toBeInTheDocument()
      fireEvent.change(dia, { target: { value: dentroDe(3) } })
      await user.click(await within(modal).findByRole('button', { name: 'Pedir que TIMU lo revise' }))
      await waitFor(() => expect(pedidas).toEqual([{ mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', fecha: dentroDe(3) }]))
    })

    it('desde un día sin cupo vuelve a los horarios que sí hay', obligacion('6.5-10', 'el portal abre donde hay cupo'), async () => {
      const { user, modal } = await abrirGastado()
      const dia = await within(modal).findByLabelText('Día')
      await waitFor(() => expect(dia).toHaveValue(desde))
      fireEvent.change(dia, { target: { value: dentroDe(5) } })
      await user.click(await within(modal).findByRole('button', { name: `Ver horarios desde el ${DESDE}` }))
      expect(dia).toHaveValue(desde)
      expect(dia).toHaveFocus()
      expect(await within(modal).findByRole('group', { name: 'Horarios disponibles' })).toBeInTheDocument()
    })

    it('si ya la pidió, lo dice en ese día y no la pide otra vez', obligacion('6.5-03', 'pedir un día sin cupo'), async () => {
      const { modal } = await abrirGastado({ puede_pedir: false, ya_pedida: true })
      const dia = await within(modal).findByLabelText('Día')
      await waitFor(() => expect(dia).toHaveValue(desde))
      expect(within(modal).queryByRole('button', { name: 'La necesito antes' })).not.toBeInTheDocument()
      fireEvent.change(dia, { target: { value: dentroDe(5) } })
      expect(await within(modal).findByText(YA_PEDIDA)).toBeInTheDocument()
      expect(within(modal).queryByRole('button', { name: 'Pedir que TIMU lo revise' })).not.toBeInTheDocument()
    })

    it('de un día pasado no pregunta ni dice nada del plan', async () => {
      const { modal, dias } = await abrirGastado()
      const dia = await within(modal).findByLabelText('Día')
      await waitFor(() => expect(dia).toHaveValue(desde))
      const antes = dias.length
      fireEvent.change(dia, { target: { value: '2020-01-15' } })
      await waitFor(() => expect(within(modal).queryByText(new RegExp('Estos horarios son'))).not.toBeInTheDocument())
      expect(within(modal).queryByRole('button', { name: 'Pedir que TIMU lo revise' })).not.toBeInTheDocument()
      expect(dias).toHaveLength(antes)
    })

    it('si el cupo se gasta con la ventana abierta, el rechazo deja pedir que lo revisen', obligacion('6.5-03', 'pedir un día sin cupo'), async () => {
      const { user, modal } = await abrirGastado()
      const horarios = await within(modal).findByRole('group', { name: 'Horarios disponibles' })
      await user.click(within(horarios).getByRole('button'))
      server.use(
        http.post(`${API}/portal/servicios`, () => HttpResponse.json({ detail: MOTIVO }, { status: 422 })),
        http.get(`${API}/portal/elegibilidad`, () => HttpResponse.json({ elegible: false, motivos: [MOTIVO], desde: dentroDe(60), puede_pedir: true, ya_pedida: false })),
      )
      await user.click(within(modal).getByRole('button', { name: 'Agendar' }))
      expect(await within(modal).findByRole('button', { name: 'Pedir que TIMU lo revise' })).toBeInTheDocument()
    })

    it('un preventivo también se abre donde hay cupo, y no se pide que lo revisen', obligacion('6.5-10', 'el portal abre donde hay cupo'), async () => {
      const { modal } = await abrirGastado({ tipo: 'vacunacion', puede_pedir: false })
      await waitFor(() => expect(within(modal).getByLabelText('Día')).toHaveValue(desde))
      expect(within(modal).getByRole('status')).toHaveTextContent(MOTIVO)
      expect(within(modal).queryByRole('button', { name: 'La necesito antes' })).not.toBeInTheDocument()
    })

    // Unidad 13, parte 3 (textos decididos con el usuario el 2026-12-25): la carencia se abre donde acaba y no
    // se pide que la revisen, porque el equipo tampoco la puede adelantar.
    const CARENCIA = `El plan de Luna cubre Consulta médica desde el ${DESDE}, 30 días después de afiliarse.`
    const PARTICULAR = 'Si la necesita antes, puedes pedirla por WhatsApp como servicio particular, con su costo.'
    const enCarencia = { motivos: [CARENCIA], puede_pedir: false, si_antes: PARTICULAR }

    it('en carencia abre el día en que acaba, y no repite la fecha', obligacion('6.5-10', 'el portal abre donde acaba la carencia'), async () => {
      const { modal } = await abrirGastado(enCarencia)
      const aviso = await within(modal).findByRole('status')
      expect(aviso).toHaveTextContent(`${CARENCIA} Estos horarios son desde ese día.`)
      expect(within(modal).getByLabelText('Día')).toHaveValue(desde)
      expect(aviso).not.toHaveTextContent('servicio particular')
    })

    it('en carencia, si la necesita antes, dice que la pida como particular y no que la revisen', obligacion('6.5-10', 'el portal abre donde acaba la carencia'), async () => {
      const { user, modal } = await abrirGastado(enCarencia)
      await user.click(await within(modal).findByRole('button', { name: 'La necesito antes' }))
      expect(await within(modal).findByText(/como servicio particular, con su costo/)).toHaveTextContent(PARTICULAR)
      expect(within(modal).getByRole('link', { name: 'pedirla por WhatsApp' })).toBeInTheDocument()
      expect(within(modal).getByText(CARENCIA)).toBeInTheDocument()
      expect(within(modal).queryByRole('button', { name: 'Pedir que TIMU lo revise' })).not.toBeInTheDocument()
      expect(within(modal).queryByLabelText('¿Algo que debamos saber? (opcional)')).not.toBeInTheDocument()
      await user.click(within(modal).getByRole('button', { name: `Ver horarios desde el ${DESDE}` }))
      expect(within(modal).getByLabelText('Día')).toHaveValue(desde)
    })
  })

  it('la solicitud sale en las próximas, por confirmar y recibida', obligacion('6.10-01'), async () => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
      http.get(`${API}/portal/servicios`, () =>
        HttpResponse.json([{ id: 'sol1', mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', estado: 'solicitado', programado_para: null, termina_en: null, puede_cambiar: false, puede_cancelar: false, sin_cambios: null, falta_autorizacion: [] }]),
      ),
    )
    renderizar(<PortalCitas />)
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    expect(within(proximas).getByText('Por confirmar')).toBeInTheDocument()
    expect(within(proximas).getByText('Recibida')).toBeInTheDocument()
    expect(within(proximas).getByText('TIMU la está revisando.')).toBeInTheDocument()
  })

  it('la que no se autorizó no promete una fecha y enlaza el WhatsApp', obligacion('6.10-01'), async () => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
      http.get(`${API}/portal/servicios`, () =>
        HttpResponse.json([{ id: 'rech', mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', estado: 'no_autorizado', programado_para: null, termina_en: null, puede_cambiar: false, puede_cancelar: false, sin_cambios: null, falta_autorizacion: [] }]),
      ),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('tab', { name: 'Pasadas' }))
    const pasadas = await screen.findByRole('list', { name: 'Citas pasadas' })
    expect(within(pasadas).getByText('Sin fecha')).toBeInTheDocument()
    expect(within(pasadas).queryByText('Por confirmar')).not.toBeInTheDocument()
    expect(within(pasadas).getByRole('link', { name: 'escríbenos por WhatsApp' })).toBeInTheDocument()
  })
})

// Unidad 72b, parte 4b (respuestas 67 y 68 de TIMU; decidido con el usuario el 2026-12-20 y el 2026-12-21): en
// Bogotá la consulta en clínica es en una aliada. Se pide sin fecha y, remitida, dice adónde ir.
describe('la consulta en una clínica aliada', () => {
  const EN_BOGOTA = 'En Bogotá, la consulta en clínica es en una clínica aliada. Pídela aquí y el equipo de TIMU la gestiona.'
  const deBogota = () => ({
    ...plan('activa'),
    consulta_en_aliada: EN_BOGOTA,
    tipos_agendables: [
      { codigo: 'consulta_domiciliaria', nombre: 'Consulta domiciliaria', modalidad: 'domiciliario' },
      { codigo: 'consulta_aliada', nombre: 'Consulta en clínica aliada', modalidad: 'aliada' },
    ],
  })

  async function elegirla(respuesta: { elegible: boolean; motivos: string[]; puede_pedir: boolean; ya_pedida: boolean; si_antes?: string }) {
    let pedida: unknown = null
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(deBogota())),
      http.get(`${API}/portal/elegibilidad`, () => HttpResponse.json(respuesta)),
      http.post(`${API}/portal/solicitudes`, async ({ request }) => {
        pedida = await request.json()
        return HttpResponse.json({ id: 'sol1', estado: 'solicitado', programado_para: null }, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: /agendar una cita/i }))
    const modal = await screen.findByRole('dialog', { name: 'Agendar una cita' })
    // Su nombre ya dice dónde es: ni «en casa» ni «en la clínica».
    await within(modal).findByRole('option', { name: 'Consulta en clínica aliada' })
    await user.selectOptions(within(modal).getByLabelText('Qué necesitas'), 'consulta_aliada')
    return { user, modal, pedida: () => pedida }
  }

  it('se pide sin elegir día ni hora', obligacion('6.5-10'), async () => {
    const { user, modal, pedida } = await elegirla({ elegible: true, motivos: [], puede_pedir: true, ya_pedida: false })
    expect(await within(modal).findByText(EN_BOGOTA)).toBeInTheDocument()
    expect(within(modal).queryByLabelText('Día')).not.toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: 'Agendar' })).not.toBeInTheDocument()
    await user.type(within(modal).getByLabelText('¿Algo que debamos saber? (opcional)'), 'Tose por las noches')
    const pedir = await within(modal).findByRole('button', { name: 'Pedir la consulta' })
    await waitFor(() => expect(pedir).toBeEnabled())
    await user.click(pedir)
    await waitFor(() => expect(pedida()).toEqual({ mascota_id: LUNA_ID, tipo_codigo: 'consulta_aliada', observaciones: 'Tose por las noches' }))
    expect(await within(modal).findByRole('status')).toHaveTextContent('Listo. Le pedimos a TIMU que gestione tu consulta. Verás la respuesta en «Tus citas».')
  })

  it('sin cupo dice por qué y ofrece que TIMU lo revise', obligacion('6.5-10'), async () => {
    const { modal } = await elegirla({ elegible: false, motivos: ['Luna ya usó lo que su plan incluye de Consulta médica este mes (1 por mes).'], puede_pedir: true, ya_pedida: false })
    expect(await within(modal).findByRole('status')).toHaveTextContent('Luna ya usó lo que su plan incluye de Consulta médica este mes (1 por mes).')
    expect(within(modal).getByRole('button', { name: 'Pedir que TIMU lo revise' })).toBeInTheDocument()
    // «Pídela aquí» junto al motivo por el que no se puede sería contradecirse.
    expect(within(modal).queryByText(EN_BOGOTA)).not.toBeInTheDocument()
  })

  it('en carencia dice desde qué día la puede pedir, y no la pide', obligacion('6.5-10'), async () => {
    const motivo = 'El plan de Luna cubre Consulta médica desde el 24 de enero, 30 días después de afiliarse.'
    const siAntes = 'Podrás pedirla desde ese día. Si la necesita antes, puedes pedirla por WhatsApp como servicio particular, con su costo.'
    const { modal } = await elegirla({ elegible: false, motivos: [motivo], puede_pedir: false, ya_pedida: false, si_antes: siAntes })
    const aviso = await within(modal).findByRole('status')
    expect(aviso).toHaveTextContent(`${motivo}${siAntes}`)
    expect(within(aviso).getByRole('link', { name: 'pedirla por WhatsApp' })).toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: /^pedir/i })).not.toBeInTheDocument()
    expect(within(modal).queryByText(EN_BOGOTA)).not.toBeInTheDocument()
  })

  it('si ya la pidió, no la pide otra vez', async () => {
    const { modal } = await elegirla({ elegible: true, motivos: [], puede_pedir: false, ya_pedida: true })
    expect(await within(modal).findByText('Ya le pediste a TIMU que revise esta cita. Verás la respuesta en «Tus citas».')).toBeInTheDocument()
    expect(within(modal).queryByRole('button', { name: /pedir/i })).not.toBeInTheDocument()
    expect(within(modal).queryByLabelText('¿Algo que debamos saber? (opcional)')).not.toBeInTheDocument()
  })

  const REMISION = {
    situacion: 'vigente', clinica: 'Clínica Norte', direccion: 'Calle 127 # 15-30', telefono: '+576017654321', codigo: 'BD6S8KKS',
    emitida_en: '2026-11-13', vence_en: '2026-12-13', fecha_atencion: null as string | null,
  }
  const cita = (remision: Partial<typeof REMISION> = {}, cambios = {}) => ({
    id: 'c1', mascota_id: LUNA_ID, tipo_codigo: 'consulta_aliada', estado: 'agendado', programado_para: null, termina_en: null,
    puede_cambiar: false, puede_cancelar: false, puede_confirmar: false, sin_cambios: 'Para cancelarla, escríbenos por WhatsApp.',
    falta_autorizacion: [], indicaciones: 'Tu cita es el jueves a las 3', remision: { ...REMISION, ...remision }, ...cambios,
  })
  const conCitas = (citas: { estado: string }[]) => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(deBogota())),
      // Como la API: sin pedir las pasadas, solo lo que sigue abierto.
      http.get(`${API}/portal/servicios`, ({ request }) =>
        HttpResponse.json(new URL(request.url).searchParams.get('incluir_pasados') === 'true' ? citas : citas.filter((c) => c.estado !== 'completado')),
      ),
    )
    renderizar(<PortalCitas />)
    return userEvent.setup()
  }

  it('remitida, dice adónde ir, con qué código y hasta cuándo, sin una hora que nadie dio', obligacion('6.5-10'), async () => {
    const user = conCitas([cita()])
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    expect(within(proximas).getByText('Hasta el 13 dic')).toBeInTheDocument()
    expect(within(proximas).getByText('Aprobada')).toBeInTheDocument()
    expect(proximas).toHaveTextContent('Tu consulta es en Clínica Norte, Calle 127 # 15-30. Muestra el código BD6S8KKS.')
    expect(within(proximas).getByRole('link', { name: '+57 601 765 4321' })).toHaveAttribute('href', 'tel:+576017654321')
    expect(proximas).toHaveTextContent('Indicaciones. Tu cita es el jueves a las 3')
    expect(within(proximas).queryByText('Programada')).not.toBeInTheDocument()
    expect(within(proximas).queryByText('Por confirmar')).not.toBeInTheDocument()
    expect(within(proximas).queryByRole('button', { name: 'Cancelar' })).not.toBeInTheDocument()
    // Lo que manda a escribir lleva su enlace.
    expect(await within(proximas).findByRole('link', { name: 'escríbenos por WhatsApp' })).toBeInTheDocument()
    await user.click(screen.getByRole('tab', { name: 'Pasadas' }))
    expect(await screen.findByText(/Aún no tienes citas pasadas/)).toBeInTheDocument()
  })

  it('con el plan en pausa no enseña un código que la clínica no recibe', async () => {
    conCitas([cita({ situacion: 'suspendida', codigo: null as never })])
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    expect(within(proximas).getByText('En pausa')).toBeInTheDocument()
    expect(proximas).toHaveTextContent('Tu plan está sin cobertura y Clínica Norte no la recibe todavía. Volverá a servir cuando vuelva la cobertura, hasta el 13 dic.')
    expect(proximas).not.toHaveTextContent('Muestra el código')
  })

  it('las indicaciones solo salen mientras sirve: en pausa o vencida mandarían a una cita que no va', async () => {
    const user = conCitas([
      cita({ situacion: 'suspendida', codigo: null as never }),
      cita({ situacion: 'vencida', codigo: null as never }, { id: 'c2' }),
    ])
    expect(await screen.findByText('En pausa')).toBeInTheDocument()
    expect(screen.queryByText('Indicaciones.')).not.toBeInTheDocument()
    await user.click(screen.getByRole('tab', { name: 'Pasadas' }))
    expect(await screen.findByText('Vencida')).toBeInTheDocument()
    expect(screen.queryByText('Indicaciones.')).not.toBeInTheDocument()
  })

  it('la vencida conserva su fecha también cuando TIMU ya la cerró, y la anulada no tiene ninguna', async () => {
    const user = conCitas([
      cita({ situacion: 'vencida', codigo: null as never }, { estado: 'cancelado', sin_cambios: null }),
      cita({ situacion: 'anulada', codigo: null as never }, { id: 'c2', estado: 'cancelado', sin_cambios: null }),
    ])
    await user.click(await screen.findByRole('tab', { name: 'Pasadas' }))
    const pasadas = await screen.findByRole('list', { name: 'Citas pasadas' })
    const textos = within(pasadas).getAllByRole('listitem').map((li) => li.textContent)
    expect(textos).toEqual([expect.stringMatching(/^Venció el 13 dic.*Vencida/), expect.stringMatching(/^Sin fecha.*Cancelada/)])
  })

  it('si no se puede comprobar, lo dice y deja reintentar: el botón apagado no es una salida', async () => {
    let intentos = 0
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(deBogota())),
      http.get(`${API}/portal/elegibilidad`, () =>
        ++intentos === 1 ? new HttpResponse(null, { status: 503 }) : HttpResponse.json({ elegible: true, motivos: [], puede_pedir: true, ya_pedida: false }),
      ),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    await user.click(await screen.findByRole('button', { name: /agendar una cita/i }))
    const modal = await screen.findByRole('dialog', { name: 'Agendar una cita' })
    await within(modal).findByRole('option', { name: 'Consulta en clínica aliada' })
    await user.selectOptions(within(modal).getByLabelText('Qué necesitas'), 'consulta_aliada')
    expect(await within(modal).findByRole('alert')).toHaveTextContent('No pudimos comprobar si puedes pedirla.')
    expect(within(modal).queryByRole('button', { name: 'Pedir la consulta' })).not.toBeInTheDocument()
    await user.click(within(modal).getByRole('button', { name: 'Reintentar' }))
    expect(await within(modal).findByRole('button', { name: 'Pedir la consulta' })).toBeEnabled()
  })

  it('vencida va a las pasadas, y atendida dice dónde y qué día', async () => {
    const user = conCitas([
      cita({ situacion: 'vencida', codigo: null as never }),
      cita({ situacion: 'usada', codigo: null as never, fecha_atencion: '2026-11-20' }, { id: 'c2', estado: 'completado', sin_cambios: null }),
    ])
    expect(await screen.findByText(/No tienes citas próximas/)).toBeInTheDocument()
    await user.click(screen.getByRole('tab', { name: 'Pasadas' }))
    const pasadas = await screen.findByRole('list', { name: 'Citas pasadas' })
    const [vencida, atendida] = within(pasadas).getAllByRole('listitem')
    expect(vencida).toHaveTextContent('Venció el 13 dic')
    expect(vencida).toHaveTextContent('Ya no sirve. Si la necesitas otra vez, escríbenos por WhatsApp.')
    expect(atendida).toHaveTextContent('vie 20 nov')
    expect(atendida).toHaveTextContent('Atendida')
    expect(atendida).toHaveTextContent('En Clínica Norte.')
  })
})

// Unidad 8d-1 (textos decididos con el usuario el 2026-12-15): la familia cancela su solicitud desde
// la tarjeta «Recibida», con el modal de cancelar y sus palabras (no tiene horario que liberar).
describe('cancelar la solicitud', () => {
  it('desde la tarjeta Recibida, con su motivo', obligacion('6.5-03'), async () => {
    let cancelada: unknown = null
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
      http.get(`${API}/portal/servicios`, () =>
        HttpResponse.json([{ id: 'sol1', mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', estado: 'solicitado', programado_para: null, termina_en: null, puede_cambiar: false, puede_cancelar: true, sin_cambios: null, falta_autorizacion: [] }]),
      ),
      http.post(`${API}/portal/servicios/sol1/cancelacion`, async ({ request }) => {
        cancelada = await request.json()
        return HttpResponse.json({ id: 'sol1', estado: 'cancelado' })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    expect(within(proximas).queryByRole('button', { name: 'Cambiar la fecha' })).not.toBeInTheDocument()
    await user.click(within(proximas).getByRole('button', { name: 'Cancelar' }))
    const modal = await screen.findByRole('dialog', { name: 'Cancelar la solicitud' })
    expect(within(modal).getByText('TIMU deja de revisarla. Si la necesitas otra vez, pídela de nuevo.')).toBeInTheDocument()
    expect(within(modal).queryByText(/horario/)).not.toBeInTheDocument()
    await user.type(within(modal).getByLabelText('¿Por qué la cancelas?'), 'Ya no hace falta')
    await user.click(within(modal).getByRole('button', { name: 'Cancelar la solicitud' }))
    await waitFor(() => expect(cancelada).toEqual({ motivo: 'Ya no hace falta', estado: 'solicitado' }))
  })

  // Revisor de diseño de la 8d-3 (decidido con el usuario el 2026-12-17): lo autorizado que no pudo quedar
  // en su fecha no la muestra (ya no vale) y se cancela como la solicitud, sin horario que liberar.
  it('la autorizada sin fecha sale por confirmar y se cancela sin prometer un horario libre', async () => {
    let enviado: unknown = null
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
      http.get(`${API}/portal/servicios`, () =>
        HttpResponse.json([{ id: 'au1', mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', estado: 'autorizado', programado_para: '2026-12-21T14:00:00Z', termina_en: '2026-12-21T14:45:00Z', puede_cambiar: false, puede_cancelar: true, sin_cambios: null, falta_autorizacion: [] }]),
      ),
      http.post(`${API}/portal/servicios/au1/cancelacion`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ id: 'au1', estado: 'cancelado' })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    expect(within(proximas).getByText('Por confirmar')).toBeInTheDocument()
    expect(within(proximas).queryByText(/21 dic/)).not.toBeInTheDocument()
    await user.click(within(proximas).getByRole('button', { name: 'Cancelar' }))
    const modal = await screen.findByRole('dialog', { name: 'Cancelar la cita' })
    expect(modal).toHaveAccessibleDescription('El equipo de TIMU deja de buscarle fecha. Si la necesitas otra vez, agéndala de nuevo.')
    await user.type(within(modal).getByLabelText('¿Por qué la cancelas?'), 'Ya no hace falta')
    await user.click(within(modal).getByRole('button', { name: 'Cancelar la cita' }))
    await waitFor(() => expect(enviado).toEqual({ motivo: 'Ya no hace falta', estado: 'autorizado' }))
  })

  // IF-6 del inventario de promesas (unidad 8d-3, texto decidido con el usuario el 2026-12-16).
  it('si falla sin decir por qué, el error habla de la solicitud', async () => {
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
      http.get(`${API}/portal/servicios`, () =>
        HttpResponse.json([{ id: 'sol1', mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', estado: 'solicitado', programado_para: null, termina_en: null, puede_cambiar: false, puede_cancelar: true, sin_cambios: null, falta_autorizacion: [] }]),
      ),
      http.post(`${API}/portal/servicios/sol1/cancelacion`, () => new HttpResponse(null, { status: 500 })),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    await user.click(within(proximas).getByRole('button', { name: 'Cancelar' }))
    const modal = await screen.findByRole('dialog', { name: 'Cancelar la solicitud' })
    await user.type(within(modal).getByLabelText('¿Por qué la cancelas?'), 'Ya no hace falta')
    await user.click(within(modal).getByRole('button', { name: 'Cancelar la solicitud' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent(
      'No pudimos cancelar la solicitud. Inténtalo de nuevo en unos minutos.',
    )
  })

  // Fallo de paso de IF-6: TIMU la agendó con el modal abierto. La API no cancela la cita y el
  // portal vuelve a pedir la lista para que la familia vea cómo quedó.
  it('si TIMU la agendó mientras tanto, no la cancela y muestra cómo quedó', async () => {
    let pedidas = 0
    let enviado: unknown = null
    const solicitud = { id: 'sol1', mascota_id: LUNA_ID, tipo_codigo: 'consulta_domiciliaria', estado: 'solicitado', programado_para: null, termina_en: null, puede_cambiar: false, puede_cancelar: true, sin_cambios: null, falta_autorizacion: [] }
    server.use(
      ...comoFamilia,
      http.get(`${API}/portal/plan`, () => HttpResponse.json(plan('activa'))),
      http.get(`${API}/portal/servicios`, () => {
        pedidas += 1
        return HttpResponse.json([pedidas === 1 ? solicitud : { ...solicitud, estado: 'agendado', programado_para: '2099-01-10T14:00:00Z', termina_en: '2099-01-10T14:45:00Z', puede_cambiar: true }])
      }),
      http.post(`${API}/portal/servicios/sol1/cancelacion`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ detail: 'Esta cita cambió mientras la mirabas. Revisa cómo quedó antes de cancelarla.' }, { status: 409 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<PortalCitas />)
    const proximas = await screen.findByRole('list', { name: 'Citas próximas' })
    await user.click(within(proximas).getByRole('button', { name: 'Cancelar' }))
    const modal = await screen.findByRole('dialog', { name: 'Cancelar la solicitud' })
    await user.type(within(modal).getByLabelText('¿Por qué la cancelas?'), 'Ya no hace falta')
    await user.click(within(modal).getByRole('button', { name: 'Cancelar la solicitud' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Esta cita cambió mientras la mirabas.')
    expect(enviado).toEqual({ motivo: 'Ya no hace falta', estado: 'solicitado' })
    await waitFor(() => expect(pedidas).toBe(2))
    // Reenviar daría otro 409: solo queda cerrar, y la fila ya dice cómo quedó.
    expect(within(modal).queryByRole('button', { name: 'Cancelar la solicitud' })).not.toBeInTheDocument()
    expect(within(modal).getByLabelText('¿Por qué la cancelas?')).toBeDisabled()
    // El último «Cerrar» es el del pie; el primero, la equis de la ventana.
    await user.click(within(modal).getAllByRole('button', { name: 'Cerrar' }).at(-1)!)
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(await screen.findByText('Programada')).toBeInTheDocument()
  })
})
