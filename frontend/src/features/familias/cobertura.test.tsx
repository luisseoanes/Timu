import { screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { FamiliaDetallePage } from './FamiliaDetallePage'
import { FAMILIA, PLAN, sesionDe } from '@/test/handlers'
import { obligacion } from '@/test/obligacion'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'
import type { FamiliaRead } from '@/types'

// Unidad 64 (respuestas 48 y 59 de TIMU): tras pagar estando congelada, la cobertura vuelve 24 horas
// hábiles después. La familia ya figura activa, y el equipo solo se enteraba al agendar.

const API = '*/api/v1'

function abrirFicha(familia: FamiliaRead) {
  server.use(
    sesionDe('atencion_cliente'),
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

describe('La ficha en la espera para reactivar', () => {
  it('dice hasta cuándo no hay cobertura aunque figure activa', obligacion('6.2-06'), async () => {
    abrirFicha({ ...FAMILIA, estado: 'activa', cobertura_vuelve: '2030-12-08T05:00:00Z' })
    // «hasta el 8» se lee con el 8 incluido; vuelve el 8 a las 00:00 (revisor, 2026-12-05).
    const insignia = await screen.findByText('Sin cobertura · vuelve el 8 dic 2030')
    expect(insignia.closest('[title]')).toHaveAttribute('title', expect.stringMatching(/^La cobertura vuelve el 08\/12\/2030/))
  })

  it('cuando ya volvió, no dice nada', async () => {
    abrirFicha({ ...FAMILIA, estado: 'activa', cobertura_vuelve: '2020-01-02T05:00:00Z' })
    expect(await screen.findByRole('heading', { name: FAMILIA.titular_nombre })).toBeInTheDocument()
    expect(screen.queryByText(/Sin cobertura/)).not.toBeInTheDocument()
  })
})
