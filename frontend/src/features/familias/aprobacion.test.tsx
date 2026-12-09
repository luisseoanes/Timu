import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { FamiliaDetallePage } from './FamiliaDetallePage'
import { FAMILIA, PLAN, sesionDe } from '@/test/handlers'
import { obligacion } from '@/test/obligacion'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { FamiliaRead, PagoRead, SolicitudAfiliacionRead } from '@/types'

// Respuesta 52 de TIMU (unidad 66): Comercial aprueba cada afiliación en línea antes de activarla,
// desde la ficha de la familia (decidido con el usuario el 2026-12-05).

const API = '*/api/v1'

const POR_APROBAR: FamiliaRead = { ...FAMILIA, estado: 'prospecto', por_aprobar_desde: '2026-12-05T14:00:00Z' }

const SOLICITUD: SolicitudAfiliacionRead = {
  id: 's1',
  familia_id: FAMILIA.id,
  ciudad: 'Medellín',
  contacto_nombre: 'Ana Ruiz',
  periodicidad: 'mensual',
  peludos: [{ mascota_id: 'm1', nombre: 'Luna', especie: 'felino', plan_id: PLAN.id, valor_mensual: '35500.00' }],
  valor_inicial: '35500.00',
  referencia_pago: 'AFI-WEB-1A2B',
  estado: 'por_aprobar',
  origen: 'formulario',
  contrato_id: null,
  aceptacion: {},
  completada_en: null,
  error: null,
  created_at: '2026-12-05T13:50:00Z',
}

function abrirFicha(familia: FamiliaRead = POR_APROBAR) {
  server.use(
    http.get(`${API}/familias/:id`, () => HttpResponse.json(familia)),
    http.get(`${API}/planes`, () => HttpResponse.json([PLAN])),
  )
  return renderizar(
    <Routes>
      <Route path="/panel/familias/:id" element={<FamiliaDetallePage />} />
    </Routes>,
    { ruta: `/panel/familias/${FAMILIA.id}` },
  )
}

describe('La afiliación en línea por aprobar', () => {
  it('Comercial ve lo que eligió y pagó la familia y la aprueba', obligacion('6.12-01', 'la aprobación de Comercial antes de activar'), async () => {
    const aprobadas: string[] = []
    let filtros: URLSearchParams | null = null
    server.use(
      sesionDe('comercial'),
      http.get(`${API}/afiliaciones`, ({ request }) => {
        filtros = new URL(request.url).searchParams
        return HttpResponse.json([SOLICITUD])
      }),
      http.post(`${API}/afiliaciones/:id/aprobacion`, ({ params }) => {
        aprobadas.push(String(params.id))
        return HttpResponse.json({ ...SOLICITUD, estado: 'completada' })
      }),
    )
    const user = userEvent.setup()
    abrirFicha()
    const recuadro = (await screen.findByRole('heading', { name: 'Afiliación en línea por aprobar' })).closest('section')!
    expect(await within(recuadro).findByText('Luna')).toBeInTheDocument()
    expect(within(recuadro).getByText(/Colita Feliz/)).toBeInTheDocument()
    expect(within(recuadro).getByText('AFI-WEB-1A2B')).toBeInTheDocument()
    expect(within(recuadro).getByText(/La cobertura empieza el día en que se aprueba/)).toBeInTheDocument()
    expect(filtros!.get('familia_id')).toBe(FAMILIA.id)
    expect(filtros!.get('estado')).toBe('por_aprobar')
    expect(screen.getByText('Por aprobar')).toBeInTheDocument()
    await user.click(within(recuadro).getByRole('button', { name: 'Aprobar' }))
    await waitFor(() => expect(aprobadas).toEqual(['s1']))
  })

  it('Comercial la rechaza con su motivo, que es obligatorio', async () => {
    const motivos: unknown[] = []
    server.use(
      sesionDe('comercial'),
      http.get(`${API}/afiliaciones`, () => HttpResponse.json([SOLICITUD])),
      http.post(`${API}/afiliaciones/:id/rechazo`, async ({ request }) => {
        motivos.push(await request.json())
        return HttpResponse.json({ ...SOLICITUD, estado: 'rechazada' })
      }),
    )
    const user = userEvent.setup()
    abrirFicha()
    await user.click(await screen.findByRole('button', { name: 'Rechazar…' }))
    const modal = await screen.findByRole('dialog', { name: 'Rechazar la afiliación' })
    // No promete el aviso: depende de que su mensaje esté aprobado en Meta.
    expect(modal).toHaveTextContent('Si su mensaje está aprobado en Meta')
    await user.click(within(modal).getByRole('button', { name: 'Rechazar la afiliación' }))
    expect(motivos).toEqual([])
    await user.type(within(modal).getByLabelText('Motivo del rechazo'), 'La dirección queda fuera de cobertura')
    await user.click(within(modal).getByRole('button', { name: 'Rechazar la afiliación' }))
    await waitFor(() => expect(motivos).toEqual([{ motivo: 'La dirección queda fuera de cobertura' }]))
  })

  it('quien no aprueba solo ve que está por aprobar, y no pide la solicitud', async () => {
    let pedida = false
    server.use(
      sesionDe('atencion_cliente'),
      http.get(`${API}/afiliaciones`, () => {
        pedida = true
        return HttpResponse.json([SOLICITUD])
      }),
    )
    abrirFicha()
    const recuadro = (await screen.findByRole('heading', { name: 'Afiliación en línea por aprobar' })).closest('section')!
    expect(recuadro).toHaveTextContent('La aprueba Comercial')
    expect(within(recuadro).queryByRole('button')).not.toBeInTheDocument()
    expect(pedida).toBe(false)
  })

  it('sin afiliación por aprobar no hay recuadro', async () => {
    server.use(sesionDe('comercial'))
    abrirFicha({ ...FAMILIA, por_aprobar_desde: null })
    await screen.findByRole('heading', { name: FAMILIA.titular_nombre })
    expect(screen.queryByRole('heading', { name: 'Afiliación en línea por aprobar' })).not.toBeInTheDocument()
  })
})

describe('El pago de una afiliación rechazada', () => {
  const PAGO: PagoRead = {
    id: 'pago1',
    familia_id: FAMILIA.id,
    cuota_id: null,
    referencia_externa: 'AFI-WEB-1A2B',
    proveedor: 'wompi',
    medio: null,
    valor: '35500.00',
    estado: 'aprobado',
    fecha_pago: '2026-12-05T13:50:00Z',
    aplicado: false,
  }

  it('cartera registra cómo lo devolvió', obligacion('6.12-01', 'la aprobación de Comercial antes de activar'), async () => {
    const devoluciones: unknown[] = []
    server.use(
      sesionDe('administracion'), // devolver es de Administración, que lleva el cobro (unidad 59)
      http.get(`${API}/cartera/familias/:id/pagos-por-devolver`, () => HttpResponse.json([PAGO])),
      http.post(`${API}/cartera/pagos/:id/devolucion`, async ({ params, request }) => {
        devoluciones.push({ pago: params.id, ...((await request.json()) as object) })
        return HttpResponse.json({ ...PAGO, estado: 'reversado' })
      }),
    )
    const user = userEvent.setup()
    abrirFicha({ ...FAMILIA, estado: 'cancelada', dada_de_baja_en: '2026-12-05T15:00:00Z', motivo_baja: 'Afiliación rechazada: Datos falsos' })
    await user.click(await screen.findByRole('tab', { name: 'Cartera' }))
    const region = await screen.findByRole('region', { name: 'Pagos por devolver' })
    expect(region).toHaveTextContent('AFI-WEB-1A2B')
    await user.click(within(region).getByRole('button', { name: 'Registrar la devolución' }))
    const modal = await screen.findByRole('dialog', { name: 'Registrar la devolución' })
    await user.type(within(modal).getByLabelText('Cómo se devolvió'), 'Transferencia Bancolombia 123')
    await user.click(within(modal).getByRole('button', { name: 'Registrar la devolución' }))
    await waitFor(() => expect(devoluciones).toEqual([{ pago: 'pago1', nota: 'Transferencia Bancolombia 123' }]))
  })

  it('con la afiliación por aprobar, cartera no ofrece afiliar a otro plan', async () => {
    server.use(sesionDe('comercial'), http.get(`${API}/afiliaciones`, () => HttpResponse.json([SOLICITUD])))
    const user = userEvent.setup()
    abrirFicha()
    await user.click(await screen.findByRole('tab', { name: 'Cartera' }))
    expect(await screen.findByText(/espera la aprobación de Comercial/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Afiliar a un plan' })).not.toBeInTheDocument()
  })
})
