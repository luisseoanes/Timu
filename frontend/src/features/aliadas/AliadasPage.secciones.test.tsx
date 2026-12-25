import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it } from 'vitest'

import { AliadasPage } from './AliadasPage'
import { ALIADO, CONVENIO, FAMILIA, USUARIO_ADMIN } from '@/test/handlers'
import { obligacion } from '@/test/obligacion'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { AliadoParaRemitir, ClinicaRead, FamiliaRead, RemisionRead } from '@/types'

const API = '*/api/v1'
const LUNA = FAMILIA.mascotas![0]!
const como = (rol: string) => http.get(`${API}/auth/me`, () => HttpResponse.json({ ...USUARIO_ADMIN, rol, perfiles: [rol] }))

const CLINICA: ClinicaRead = {
  ...ALIADO,
  nit: '900123',
  telefonos: [{ numero: '+576017654321' }],
  servicios: 'Rayos X y hospitalización',
}

const NORTE: AliadoParaRemitir = {
  id: 'cl1',
  nombre: 'Clínica Norte',
  tipo_nombre: 'Clínica veterinaria',
  ciudad: 'Bogotá',
  convenios: [{ id: 'cv1', beneficio: 'Radiografía', cobertura_pct: 80, tope_cubierto: '200000.00' }],
}

const REMISION: RemisionRead = {
  id: 'r1',
  codigo: 'REM7K2Q',
  clinica_id: 'cl1',
  familia_id: 'f1',
  mascota_id: 'm1',
  servicio_id: 's1',
  motivo: 'Radiografía de cadera',
  beneficio_aplicado: 'Radiografía',
  cobertura_pct: 80,
  tope_cubierto: null,
  vence_en: '2026-11-10',
  estado: 'utilizada',
  fecha_atencion: '2026-10-30',
  valor_atencion: '150000.00',
  valor_cubierto: '120000.00',
  created_at: '2026-10-24T10:00:00Z',
  vencida: false,
  titular: 'Ana Ruiz',
  mascota: 'Luna',
  clinica: 'Clínica Norte',
}

const DE_ALIADA = { modalidad: 'aliada', duracion_min: 60, requiere_autorizacion: true, autorizacion_familia: false, activo: true, pasos: [] }
const TIPOS_ALIADA = [
  { ...DE_ALIADA, codigo: 'atencion_aliada', nombre: 'Atención en clínica aliada', beneficio_codigo: 'atencion_aliada' },
  { ...DE_ALIADA, codigo: 'consulta_aliada', nombre: 'Consulta en clínica aliada', beneficio_codigo: 'consulta_medica' },
]
const BENEFICIOS = [
  { codigo: 'consulta_medica', nombre: 'Consulta médica' },
  { codigo: 'atencion_aliada', nombre: 'Atención en clínica aliada' },
]

beforeEach(() =>
  server.use(
    http.get(`${API}/catalogos/tipos-servicio`, () => HttpResponse.json(TIPOS_ALIADA)),
    http.get(`${API}/catalogos/beneficios`, () => HttpResponse.json(BENEFICIOS)),
    http.get(`${API}/aliadas/remisiones/recuentos`, () => HttpResponse.json({ emitida: 1, utilizada: 1, anulada: 0, vencida: 0, todas: 2 })),
    http.get(`${API}/aliadas`, () => HttpResponse.json([CLINICA])),
    http.get(`${API}/aliadas/remisiones`, () => HttpResponse.json([])),
    http.get(`${API}/aliadas/:id/convenios`, () => HttpResponse.json([CONVENIO])),
    http.get(`${API}/aliadas/para-remitir`, () => HttpResponse.json([NORTE])),
  ),
)

/** Espera a la lista de a quién se remite, que llega al elegir la mascota y qué se remite. */
async function elegirA(user: ReturnType<typeof userEvent.setup>, modal: HTMLElement, id: string) {
  await within(modal).findByRole('option', { name: 'Elige a quién' })
  await user.selectOptions(within(modal).getByLabelText('A quién se remite'), id)
}

async function abrirPestana(nombre: string) {
  const user = userEvent.setup()
  renderizar(<AliadasPage />)
  await user.click(await screen.findByRole('tab', { name: nombre }))
  return user
}

describe('remisiones', () => {
  // Las emite y anula Atención al cliente (6.22, docs/perfiles-y-permisos.md).
  beforeEach(() => server.use(como('atencion_cliente')))

  it('una utilizada dice cuándo se atendió y lo que cubrió, y ya no se anula', async () => {
    server.use(http.get(`${API}/aliadas/remisiones`, () => HttpResponse.json([REMISION])))
    renderizar(<AliadasPage />, { ruta: '/panel/aliadas?vista=utilizada' })
    // Dice de quién es: el titular y la mascota llevan a la familia.
    const fila = (await screen.findByRole('link', { name: 'Ana Ruiz · Luna' })).closest('tr')!
    expect(within(fila).getByText('REM7K2Q')).toBeInTheDocument()
    expect(within(fila).getByText(/^Cubrió\s\$\s120\.000$/)).toBeInTheDocument()
    expect(within(fila).getByText(/^30 oct( 2026)?$/)).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'Atendida' })).toBeInTheDocument()
    expect(within(fila).queryByRole('button', { name: /anular/i })).not.toBeInTheDocument()
  })

  it('desde la ficha de una clínica muestra solo las suyas, sin columna de acciones si no se anula', async () => {
    const pedidas: (string | null)[] = []
    server.use(
      http.get(`${API}/aliadas/remisiones`, ({ request }) => {
        pedidas.push(new URL(request.url).searchParams.get('clinica_id'))
        return HttpResponse.json([REMISION])
      }),
    )
    const user = userEvent.setup()
    renderizar(<AliadasPage />, { ruta: '/panel/aliadas?pestana=remisiones&vista=utilizada&remisiones_de=cl1' })
    expect(await screen.findByText(/Solo las de Clínica Norte/)).toBeInTheDocument()
    await waitFor(() => expect(pedidas).toContain('cl1'))
    // En Utilizadas no se anula nada: la columna de acciones no existe (techo 61).
    expect(screen.queryByRole('columnheader', { name: 'Acciones' })).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Ver las de todas' }))
    expect(screen.queryByText(/Solo las de/)).not.toBeInTheDocument()
    await waitFor(() => expect(pedidas.at(-1)).toBeNull())
  })

  it('las vistas llevan su recuento, piden su estado y dicen su vacío', async () => {
    const estados: (string | null)[] = []
    server.use(
      http.get(`${API}/aliadas/remisiones`, ({ request }) => {
        estados.push(new URL(request.url).searchParams.get('estado'))
        return HttpResponse.json([])
      }),
    )
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    expect(await screen.findByText(/No hay remisiones por usar/)).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Por usar 1' })).toHaveAttribute('aria-pressed', 'true')
    await user.click(screen.getByRole('button', { name: 'Vencidas 0' }))
    expect(await screen.findByText(/Ninguna remisión ha vencido sin usarse/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Todas 2' }))
    await waitFor(() => expect(estados).toEqual(['emitida', 'vencida', null]))
    expect(await screen.findByText('Aún no se ha emitido ninguna remisión.')).toBeInTheDocument()
  })

  it('una vencida lo dice con icono y palabra', async () => {
    server.use(
      http.get(`${API}/aliadas/remisiones`, () =>
        HttpResponse.json([{ ...REMISION, estado: 'emitida', fecha_atencion: null, valor_cubierto: null, vencida: true }]),
      ),
    )
    renderizar(<AliadasPage />)
    const fila = (await screen.findByRole('link', { name: 'Ana Ruiz · Luna' })).closest('tr')!
    expect(within(fila).getByText('Venció el')).toBeInTheDocument()
    expect(within(fila).getByText(/^10 nov( 2026)?$/)).toBeInTheDocument()
  })

  it('anular confirma en rojo, y explica por qué no se pudo', async () => {
    server.use(
      http.get(`${API}/aliadas/remisiones`, () => HttpResponse.json([{ ...REMISION, estado: 'emitida' }])),
      http.post(`${API}/aliadas/remisiones/r1/anulacion`, () => HttpResponse.json({ detail: 'Ya fue utilizada' }, { status: 409 })),
    )
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: 'Anular la remisión REM7K2Q' }))
    const modal = await screen.findByRole('dialog', { name: 'Anular la remisión REM7K2Q' })
    await user.type(within(modal).getByLabelText('Motivo'), 'Error de digitación')
    const confirmar = within(modal).getByRole('button', { name: 'Anular remisión' })
    expect(confirmar).toHaveClass('btn-peligro')
    await user.click(confirmar)
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Ya fue utilizada')
    // «Mantenerla» olvida el intento: al volver a abrirla no arrastra el error.
    await user.click(within(modal).getByRole('button', { name: 'Mantenerla' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await user.click(screen.getByRole('button', { name: 'Anular la remisión REM7K2Q' }))
    expect(within(await screen.findByRole('dialog')).queryByRole('alert')).not.toBeInTheDocument()
  })

  it('emite una remisión a una aliada de la ciudad con su convenio y da el código', obligacion('6.22-11', 'no dice que el código le llega a la familia'), async () => {
    let enviado: unknown = null
    const pedidas: Record<string, string>[] = []
    const familia: FamiliaRead = { ...FAMILIA, mascotas: [LUNA, { ...LUNA, id: 'm2', nombre: 'Tom', activa: false }] }
    server.use(
      http.get(`${API}/familias`, () => HttpResponse.json({ items: [familia], total: 1, limit: 6, offset: 0 })),
      http.get(`${API}/aliadas/para-remitir`, ({ request }) => {
        pedidas.push(Object.fromEntries(new URL(request.url).searchParams))
        return HttpResponse.json([NORTE])
      }),
      http.post(`${API}/aliadas/remisiones`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...REMISION, codigo: 'REM9X', estado: 'emitida' }, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    const modal = await screen.findByRole('dialog')
    expect(within(modal).getByRole('button', { name: 'Emitir' })).toBeDisabled()
    expect(within(modal).getByLabelText('Mascota')).toHaveDisplayValue('Elige primero la familia')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    expect(within(modal).queryByRole('option', { name: 'Tom' })).not.toBeInTheDocument()
    // No elige la mascota por nadie.
    expect(within(modal).getByLabelText('Mascota')).toHaveDisplayValue('Elige la mascota')
    await user.selectOptions(within(modal).getByLabelText('Mascota'), LUNA.id)
    // Unidad 72b, parte 3: qué se remite decide qué gasta, así que tampoco lo elige por nadie.
    const que = within(modal).getByLabelText('Qué se remite')
    expect(que).toHaveDisplayValue('Elige qué se remite')
    // A quién depende de las dos cosas: hasta entonces no se ofrece a nadie.
    const aQuien = within(modal).getByLabelText('A quién se remite')
    expect(aQuien).toBeDisabled()
    expect(aQuien).toHaveDisplayValue('Elige antes la mascota y qué se remite')
    expect(pedidas).toEqual([])
    await user.selectOptions(que, 'Atención en clínica aliada')
    await elegirA(user, modal, 'cl1')
    expect(pedidas).toEqual([{ ciudad: 'Bogotá', tipo_codigo: 'atencion_aliada', mascota_id: LUNA.id }])
    expect(modal).toHaveTextContent('Gasta «Atención en clínica aliada» del plan y se cubre según el convenio con la clínica.')
    // Con un solo convenio no se pregunta: se dice cuál es.
    expect(within(modal).queryByLabelText('Convenio')).not.toBeInTheDocument()
    expect(within(modal).getByRole('status')).toHaveTextContent(/^Radiografía · 80 %\shasta\s\$\s200\.000$/)
    expect(within(modal).getByLabelText('A quién se remite')).toHaveAccessibleDescription(/^Radiografía · 80 %/)
    await user.type(within(modal).getByLabelText('Motivo de la remisión'), ' Radiografía de cadera ')
    await user.click(within(modal).getByRole('button', { name: 'Emitir' }))
    await waitFor(() =>
      expect(enviado).toEqual({ clinica_id: 'cl1', mascota_id: LUNA.id, tipo_codigo: 'atencion_aliada', motivo: 'Radiografía de cadera', convenio_id: 'cv1' }),
    )
    expect(await within(modal).findByRole('status')).toHaveTextContent(
      'Remisión emitida con código REM9X. Dáselo a la familia: la plataforma no se lo envía.',
    )
    // El aviso es flexible: con el texto suelto, el código salía en una columna aparte.
    expect(within(modal).getByRole('status').childNodes).toHaveLength(1)
    expect(within(modal).queryByRole('button', { name: 'Emitir' })).not.toBeInTheDocument()
  })

  it('si la familia tiene portal, dice que allí ve el código y que nadie le avisa', async () => {
    server.use(
      http.get(`${API}/familias`, () => HttpResponse.json({ items: [{ ...FAMILIA, mascotas: [LUNA] }], total: 1, limit: 6, offset: 0 })),
      http.post(`${API}/aliadas/remisiones`, () => HttpResponse.json({ ...REMISION, codigo: 'REM9X', estado: 'emitida', familia_en_portal: true }, { status: 201 })),
    )
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    await user.selectOptions(within(modal).getByLabelText('Mascota'), LUNA.id)
    await user.selectOptions(within(modal).getByLabelText('Qué se remite'), 'Consulta en clínica aliada')
    await elegirA(user, modal, 'cl1')
    await user.type(within(modal).getByLabelText('Motivo de la remisión'), 'Consulta por tos')
    await user.click(within(modal).getByRole('button', { name: 'Emitir' }))
    expect(await within(modal).findByRole('status')).toHaveTextContent(
      'Remisión emitida con código REM9X. La familia lo ve en «Tus citas» del portal. La plataforma no le avisa, avísale tú.',
    )
  })

  it('una consulta gasta la consulta médica con la cobertura del plan, y la del especialista no es esta', obligacion('6.22-08', 'la remisión de una consulta'), async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/familias`, () => HttpResponse.json({ items: [{ ...FAMILIA, mascotas: [LUNA] }], total: 1, limit: 6, offset: 0 })),
      http.post(`${API}/aliadas/remisiones`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...REMISION, codigo: 'REM9X', estado: 'emitida' }, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    await user.selectOptions(within(modal).getByLabelText('Mascota'), LUNA.id)
    await user.selectOptions(within(modal).getByLabelText('Qué se remite'), 'Consulta en clínica aliada')
    expect(modal).toHaveTextContent('Gasta «Consulta médica» del plan y se cubre con el porcentaje y el tope del plan. Si es con especialista, elige «Atención en clínica aliada».')
    await elegirA(user, modal, 'cl1')
    // El convenio no decide nada en una consulta: no se pregunta.
    expect(within(modal).queryByLabelText('Convenio')).not.toBeInTheDocument()
    await user.type(within(modal).getByLabelText('Motivo de la remisión'), 'Consulta por tos')
    await user.click(within(modal).getByRole('button', { name: 'Emitir' }))
    await waitFor(() => expect(enviado).toEqual({ clinica_id: 'cl1', mascota_id: LUNA.id, tipo_codigo: 'consulta_aliada', motivo: 'Consulta por tos' }))
  })

  it('no manda a un tipo apagado ni enseña un código, y dice si no se pudo cargar qué se remite', async () => {
    server.use(
      http.get(`${API}/catalogos/tipos-servicio`, () => HttpResponse.json(TIPOS_ALIADA.map((t) => ({ ...t, activo: t.codigo === 'consulta_aliada' })))),
      http.get(`${API}/catalogos/beneficios`, () => HttpResponse.json({ detail: 'x' }, { status: 500 })),
    )
    const user = userEvent.setup()
    const { unmount } = renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    let modal = await screen.findByRole('dialog')
    await within(modal).findByRole('option', { name: 'Consulta en clínica aliada' })
    await user.selectOptions(within(modal).getByLabelText('Qué se remite'), 'Consulta en clínica aliada')
    expect(within(modal).getByLabelText('Qué se remite')).toHaveAccessibleDescription('Al emitirla, se cubre con el porcentaje y el tope del plan.')
    unmount()

    server.use(http.get(`${API}/catalogos/tipos-servicio`, () => HttpResponse.json({ detail: 'x' }, { status: 500 })))
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    modal = await screen.findByRole('dialog')
    expect(await within(modal).findByRole('option', { name: 'No se pudo cargar' })).toBeInTheDocument()
  })

  it('dice cuándo la familia no tiene mascotas activas', async () => {
    server.use(
      http.get(`${API}/familias`, () =>
        HttpResponse.json({ items: [{ ...FAMILIA, mascotas: [{ ...LUNA, activa: false }] }], total: 1, limit: 6, offset: 0 }),
      ),
    )
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    expect(within(modal).getByLabelText('Mascota')).toHaveDisplayValue('La familia no tiene mascotas activas')
  })

  it('ofrece los de su municipio y los cercanos, dice dónde está cada uno y qué es el que no es clínica', obligacion('6.22-08', 'a quién se remite'), async () => {
    const VETE = { ...NORTE, id: 'cl2', nombre: 'La Vete', ciudad: 'Itagüí', convenios: [{ ...NORTE.convenios[0]!, id: 'cv9', beneficio: 'Hospitalización' }] }
    const ANESVET = { ...NORTE, id: 'cl3', nombre: 'AnesVet', tipo_nombre: 'Especialista', ciudad: 'Medellín' }
    server.use(
      http.get(`${API}/familias`, () => HttpResponse.json({ items: [{ ...FAMILIA, ciudad: 'Itagüí', mascotas: [LUNA] }], total: 1, limit: 6, offset: 0 })),
      http.get(`${API}/aliadas/para-remitir`, ({ request }) =>
        HttpResponse.json(new URL(request.url).searchParams.get('tipo_codigo') === 'consulta_aliada' ? [VETE] : [VETE, ANESVET]),
      ),
    )
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    await user.selectOptions(within(modal).getByLabelText('Mascota'), LUNA.id)
    const que = within(modal).getByLabelText('Qué se remite')
    await user.selectOptions(que, 'Atención en clínica aliada')
    await elegirA(user, modal, 'cl3')
    const aQuien = within(modal).getByLabelText('A quién se remite')
    expect(within(aQuien).getAllByRole('option').map((o) => o.textContent)).toEqual(['Elige a quién', 'La Vete · Itagüí', 'AnesVet (especialista) · Medellín'])
    // Al cambiar lo que se remite, el que ya no lo atiende deja de estar elegido.
    await user.selectOptions(que, 'Consulta en clínica aliada')
    await waitFor(() => expect(aQuien).toHaveDisplayValue('Elige a quién'))
    expect(within(modal).getByRole('button', { name: 'Emitir' })).toBeDisabled()
    // El convenio es el del elegido.
    await user.selectOptions(que, 'Atención en clínica aliada')
    await elegirA(user, modal, 'cl2')
    expect(within(modal).getByText(/^Hospitalización ·/)).toBeInTheDocument()
    expect(within(modal).queryByText(/^Radiografía ·/)).not.toBeInTheDocument()
  })

  it('con varios convenios hay que elegir con cuál, y al cambiar de aliado se vuelve a preguntar', obligacion('6.22-08', 'con qué convenio'), async () => {
    const HOSPITAL = { ...NORTE.convenios[0]!, id: 'cv2', beneficio: 'Hospitalización', cobertura_pct: 40 }
    let enviado: unknown = null
    server.use(
      http.get(`${API}/aliadas/para-remitir`, () =>
        HttpResponse.json([{ ...NORTE, convenios: [NORTE.convenios[0], HOSPITAL] }, { ...NORTE, id: 'cl2', nombre: 'La Vete', convenios: [HOSPITAL, NORTE.convenios[0]] }]),
      ),
      http.post(`${API}/aliadas/remisiones`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json({ ...REMISION, codigo: 'REM9X', estado: 'emitida' }, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    await user.selectOptions(within(modal).getByLabelText('Mascota'), LUNA.id)
    await user.selectOptions(within(modal).getByLabelText('Qué se remite'), 'Atención en clínica aliada')
    await elegirA(user, modal, 'cl1')
    expect(within(modal).getByLabelText('Convenio')).toHaveDisplayValue('Elige con cuál se remite')
    expect(within(modal).getByLabelText('Convenio')).toBeRequired()
    await user.selectOptions(within(modal).getByLabelText('Convenio'), 'cv1')
    await user.selectOptions(within(modal).getByLabelText('A quién se remite'), 'cl2')
    expect(within(modal).getByLabelText('Convenio')).toHaveDisplayValue('Elige con cuál se remite')
    expect(within(modal).getByRole('button', { name: 'Emitir' })).toBeDisabled()
    await user.selectOptions(within(modal).getByLabelText('Convenio'), 'cv2')
    await user.type(within(modal).getByLabelText('Motivo de la remisión'), 'Parvovirus')
    await user.click(within(modal).getByRole('button', { name: 'Emitir' }))
    await waitFor(() =>
      expect(enviado).toEqual({ clinica_id: 'cl2', mascota_id: LUNA.id, tipo_codigo: 'atencion_aliada', motivo: 'Parvovirus', convenio_id: 'cv2' }),
    )
  })

  it('sin nadie a quien remitir, dice por qué y quién lo arregla', async () => {
    server.use(http.get(`${API}/aliadas/para-remitir`, () => HttpResponse.json([])))
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    await user.selectOptions(within(modal).getByLabelText('Mascota'), LUNA.id)
    await user.selectOptions(within(modal).getByLabelText('Qué se remite'), 'Atención en clínica aliada')
    expect(await within(modal).findByRole('option', { name: 'No hay a quién remitirla' })).toBeInTheDocument()
    // El campo, apagado, no recibe el foco: el porqué se anuncia solo.
    expect(within(modal).getByRole('status')).toHaveTextContent(/^Ningún aliado cercano/)
    expect(within(modal).getByLabelText('A quién se remite')).toHaveAccessibleDescription(
      'Ningún aliado cercano atiende esto con un convenio vigente para el plan de Luna. Los convenios los registra Administración.',
    )
  })

  it('si no se pudo cargar a quién se remite, lo dice y deja reintentar', async () => {
    let falla = true
    server.use(http.get(`${API}/aliadas/para-remitir`, () => (falla ? HttpResponse.json({ detail: 'x' }, { status: 503 }) : HttpResponse.json([NORTE]))))
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    await user.selectOptions(within(modal).getByLabelText('Mascota'), LUNA.id)
    await user.selectOptions(within(modal).getByLabelText('Qué se remite'), 'Atención en clínica aliada')
    expect(await within(modal).findByRole('option', { name: 'No se pudo cargar' })).toBeInTheDocument()
    expect(within(modal).getByRole('alert')).toHaveTextContent('No fue posible cargar a quién se remite.')
    falla = false
    await user.click(within(modal).getByRole('button', { name: 'Reintentar' }))
    await elegirA(user, modal, 'cl1')
    expect(within(modal).queryByRole('alert')).not.toBeInTheDocument()
  })

  it('explica por qué no se pudo emitir', async () => {
    server.use(
      http.post(`${API}/aliadas/remisiones`, () => HttpResponse.json({ detail: 'La familia está en mora' }, { status: 409 })),
    )
    const user = userEvent.setup()
    renderizar(<AliadasPage />)
    await user.click(await screen.findByRole('button', { name: /emitir remisión/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByRole('searchbox'), 'Ana')
    await user.click(await within(modal).findByRole('button', { name: /ana ruiz/i }))
    await user.selectOptions(within(modal).getByLabelText('Mascota'), LUNA.id)
    await user.selectOptions(within(modal).getByLabelText('Qué se remite'), 'Atención en clínica aliada')
    await elegirA(user, modal, 'cl1')
    await user.type(within(modal).getByLabelText('Motivo de la remisión'), 'Radiografía')
    await user.click(within(modal).getByRole('button', { name: 'Emitir' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('La familia está en mora')
  })
})

describe('aliados y convenios', () => {
  // La red de aliadas la lleva Administración.
  beforeEach(() => server.use(como('administracion')))

  async function abrirClinica() {
    const user = userEvent.setup()
    renderizar(<AliadasPage />, { ruta: '/panel/aliadas?clinica=cl1' })
    await user.click(await screen.findByRole('tab', { name: 'Aliados y convenios' }))
    const ficha = await screen.findByRole('region', { name: 'Aliado abierto' })
    await within(ficha).findByRole('heading', { level: 2, name: 'Clínica Norte' })
    return { user, ficha }
  }

  it('sin clínica abierta lo indica, y al abrir una muestra sus datos y convenios', async () => {
    const user = await abrirPestana('Aliados y convenios')
    expect(await screen.findByText(/Abre un aliado para ver sus datos y sus convenios/)).toBeInTheDocument()
    await user.click(await screen.findByRole('link', { name: 'Clínica Norte' }))
    const ficha = screen.getByRole('region', { name: 'Aliado abierto' })
    expect(await within(ficha).findByText('Rayos X y hospitalización')).toBeInTheDocument()
    const convenio = (await within(ficha).findByText('Radiografía')).closest('tr')!
    expect(within(convenio).getByText(/^80 %\shasta\s\$\s200\.000$/)).toBeInTheDocument()
    expect(within(convenio).getByText('Todos los planes')).toBeInTheDocument()
    expect(within(convenio).getByText(/^Desde el 1\sene(\s2026)?$/)).toBeInTheDocument()
    // Las remisiones son de Atención al cliente: la ficha de Administración no las pide (Sección 12).
    expect(within(ficha).queryByRole('heading', { name: 'Remisiones' })).not.toBeInTheDocument()
  })

  it('Administración desactiva una clínica desde el menú', async () => {
    let activa = true
    let cambio: unknown = null
    server.use(
      http.get(`${API}/aliadas`, () => HttpResponse.json([{ ...CLINICA, activa }])),
      http.patch(`${API}/aliadas/cl1`, async ({ request }) => {
        cambio = await request.json()
        activa = false
        return HttpResponse.json({ ...CLINICA, activa: false })
      }),
    )
    const { user, ficha } = await abrirClinica()
    await user.click(within(ficha).getByRole('button', { name: 'Más acciones con Clínica Norte' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Desactivar' }))
    await waitFor(() => expect(cambio).toEqual({ activa: false }))
    expect(await within(ficha).findByText('Inactivo, no recibe remisiones nuevas ni sale en la portada.')).toBeInTheDocument()
    expect(within(ficha).getByRole('button', { name: /nuevo convenio/i })).toBeDisabled()
  })

  it('Administración registra un convenio con su plan', async () => {
    let enviado: unknown = null
    server.use(
      http.get(`${API}/planes`, () => HttpResponse.json([{ id: 'p1', nombre: 'Plan Familiar' }])),
      http.get(`${API}/aliadas/cl1/convenios`, () => HttpResponse.json([])),
      http.post(`${API}/aliadas/cl1/convenios`, async ({ request }) => {
        enviado = await request.json()
        return HttpResponse.json(CONVENIO, { status: 201 })
      }),
    )
    const { user, ficha } = await abrirClinica()
    expect(await within(ficha).findByText('Sin convenios: no se le puede remitir hasta registrar uno.')).toBeInTheDocument()
    // Con la ficha abierta, el verde es de ella: «Nuevo aliado» pasa a suave.
    expect(screen.getByRole('button', { name: /nuevo aliado/i })).toHaveClass('btn-suave')
    await user.click(within(ficha).getByRole('button', { name: /nuevo convenio/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByLabelText('Beneficio'), ' Ecografía ')
    await user.selectOptions(within(modal).getByLabelText('Plan'), 'p1')
    const cobertura = within(modal).getByLabelText('Cobertura (%)')
    await user.clear(cobertura)
    await user.type(cobertura, '70')
    await user.type(within(modal).getByLabelText('Tarifa acordada (COP, opcional)'), '90000')
    const desde = within(modal).getByLabelText('Vigente desde')
    await user.clear(desde)
    await user.type(desde, '2026-12-01')
    await user.click(within(modal).getByRole('button', { name: 'Guardar convenio' }))
    await waitFor(() =>
      expect(enviado).toEqual({ beneficio: 'Ecografía', cobertura_pct: 70, tarifa: '90000', vigente_desde: '2026-12-01', plan_id: 'p1' }),
    )
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('explica por qué no se pudo guardar el convenio', async () => {
    server.use(
      http.post(`${API}/aliadas/cl1/convenios`, () => HttpResponse.json({ detail: 'Ya hay un convenio vigente' }, { status: 409 })),
    )
    const { user, ficha } = await abrirClinica()
    await user.click(within(ficha).getByRole('button', { name: /nuevo convenio/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByLabelText('Beneficio'), 'Ecografía')
    await user.type(within(modal).getByLabelText('Tarifa acordada (COP, opcional)'), '90000')
    await user.type(within(modal).getByLabelText('Tope cubierto (COP, opcional)'), '100000')
    await user.click(within(modal).getByRole('button', { name: 'Guardar convenio' }))
    expect(await within(modal).findByRole('alert')).toHaveTextContent('Ya hay un convenio vigente')
  })

  it('quien no lleva la red no ve las clínicas ni la liquidación', async () => {
    server.use(como('atencion_cliente'))
    renderizar(<AliadasPage />)
    expect(await screen.findByRole('tab', { name: 'Remisiones' })).toBeInTheDocument()
    expect(screen.queryByRole('tab', { name: 'Aliados y convenios' })).not.toBeInTheDocument()
    expect(screen.queryByRole('tab', { name: 'Liquidación' })).not.toBeInTheDocument()
  })

  it('Administración ve también las inactivas', async () => {
    const pedidas: (string | null)[] = []
    server.use(
      http.get(`${API}/aliadas`, ({ request }) => {
        pedidas.push(new URL(request.url).searchParams.get('incluir_inactivas'))
        return HttpResponse.json([{ ...CLINICA, activa: false, telefonos: [] }])
      }),
    )
    await abrirPestana('Aliados y convenios')
    expect(await screen.findByText('Inactivo')).toBeInTheDocument()
    expect(pedidas.at(-1)).toBe('true')
  })

  it('una clínica que no está en el listado lo dice', async () => {
    const user = userEvent.setup()
    renderizar(<AliadasPage />, { ruta: '/panel/aliadas?clinica=otra' })
    await user.click(await screen.findByRole('tab', { name: 'Aliados y convenios' }))
    expect(await screen.findByText('Este aliado ya no existe o no lo puedes ver.')).toBeInTheDocument()
  })
})

describe('liquidación', () => {
  beforeEach(() => server.use(como('administracion')))

  const FILA = {
    clinica_id: 'cl1',
    clinica: 'Clínica Norte',
    nit: '900123',
    atenciones: 3,
    valor_atenciones: '450000.00',
    valor_cubierto: '360000.00',
    valor_familias: '90000.00',
    detalle: [],
  }

  it('liquida el período elegido por clínica', async () => {
    const periodos: string[] = []
    server.use(
      http.get(`${API}/aliadas/liquidacion`, ({ request }) => {
        const p = new URL(request.url).searchParams
        periodos.push(`${p.get('desde')}..${p.get('hasta')}`)
        return HttpResponse.json([FILA, { ...FILA, clinica_id: 'cl2', clinica: 'Sin NIT', nit: null }])
      }),
    )
    const user = await abrirPestana('Liquidación')
    expect(await screen.findByText('NIT 900123')).toBeInTheDocument()
    expect(screen.getByText('Sin NIT')).toBeInTheDocument()
    // Con más de una clínica, el total del período.
    const total = screen.getByText('Total').closest('tr')!
    expect(within(total).getByText('6')).toBeInTheDocument()
    expect(within(total).getByText(/^\$\s720\.000$/)).toBeInTheDocument()
    const desde = screen.getByLabelText('Desde')
    await user.clear(desde)
    await user.type(desde, '2026-09-01')
    const hasta = screen.getByLabelText('Hasta')
    await user.clear(hasta)
    await user.type(hasta, '2026-09-30')
    await waitFor(() => expect(periodos).toContain('2026-09-01..2026-09-30'))
  })

  it('cada clínica abre ahí mismo el detalle de sus atenciones, sin descargar el CSV', async () => {
    const detalle = [
      { codigo: 'ABCD2345', fecha_atencion: '2026-11-06', beneficio: 'Radiografía', valor_atencion: '180000.00', valor_cubierto: '144000.00' },
      { codigo: 'EFGH6789', fecha_atencion: '2026-11-14', beneficio: null, valor_atencion: '270000.00', valor_cubierto: '216000.00' },
    ]
    server.use(http.get(`${API}/aliadas/liquidacion`, () => HttpResponse.json([{ ...FILA, detalle }])))
    const user = await abrirPestana('Liquidación')
    const abrir = await screen.findByRole('button', { name: 'Clínica Norte' })
    expect(abrir).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('table', { name: 'Atenciones de Clínica Norte' })).not.toBeInTheDocument()
    await user.click(abrir)
    expect(abrir).toHaveAttribute('aria-expanded', 'true')
    const tabla = screen.getByRole('table', { name: 'Atenciones de Clínica Norte' })
    const filas = within(tabla).getAllByRole('row').slice(1)
    expect(filas).toHaveLength(2)
    expect(within(filas[0]).getByText('ABCD2345')).toBeInTheDocument()
    expect(within(filas[0]).getByText('Radiografía')).toBeInTheDocument()
    // Lo que paga la familia: el valor menos lo que cubre TIMU.
    expect(within(filas[0]).getByText(/^\$\s36\.000$/)).toBeInTheDocument()
    expect(within(filas[1]).getByText('—')).toBeInTheDocument()
    await user.click(abrir)
    expect(screen.queryByRole('table', { name: 'Atenciones de Clínica Norte' })).not.toBeInTheDocument()
  })

  it('sin atenciones lo dice y explica si el CSV falla', async () => {
    server.use(
      http.get(`${API}/aliadas/liquidacion`, ({ request }) =>
        new URL(request.url).searchParams.get('formato') === 'csv'
          ? HttpResponse.json({ detail: 'No disponible' }, { status: 503 })
          : HttpResponse.json([]),
      ),
    )
    const user = await abrirPestana('Liquidación')
    expect(await screen.findByText('Ningún aliado reportó atenciones en el período.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Descargar CSV' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No fue posible descargar la liquidación.')
  })
})
