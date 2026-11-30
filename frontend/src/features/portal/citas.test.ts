import { describe, expect, it } from 'vitest'

import { obligacion } from '@/test/obligacion'
import type { ServicioPortalRead } from '@/types'

import { estadoDeCita, pasadas, puedeCambiar, puedeCancelar } from './citas'

const cita = (estado: string, programado_para: string | null, id = estado): ServicioPortalRead => ({
  id,
  mascota_id: null,
  tipo_codigo: 'consulta_domiciliaria',
  estado,
  programado_para,
  termina_en: null,
})

describe('las citas dichas a la familia', () => {
  it('nombra cada estado con sus palabras, y explica los que piden algo', () => {
    expect(estadoDeCita('en_ruta')).toEqual({ label: 'En camino', tono: 'info', explicacion: 'El médico va en camino.' })
    expect(estadoDeCita('completado').label).toBe('Atendida')
    // Comparte el tono de Programada, no su icono (techo 41).
    expect(estadoDeCita('completado').icono).toBe('huella')
    expect(estadoDeCita('agendado').icono).toBeUndefined()
    expect(estadoDeCita('desconocido')).toEqual({ label: 'desconocido', tono: 'neutro' })
  })

  it('lo agendado está programado, no confirmado, y ningún estado promete un WhatsApp', obligacion(['6.10-05', '6.5-13'], 'no dice confirmado lo que nadie confirmó'), () => {
    expect(estadoDeCita('agendado')).toEqual({ label: 'Programada', tono: 'ok' })
    expect(estadoDeCita('pendiente_autorizacion').explicacion).toBe('TIMU la autoriza antes de atenderla.')
    const estados = ['solicitado', 'pendiente_autorizacion', 'agendado', 'reprogramado', 'en_ruta', 'en_atencion', 'completado', 'cancelado']
    for (const estado of estados) expect(JSON.stringify(estadoDeCita(estado))).not.toMatch(/confirm|whatsapp/i)
  })

  it('ofrece lo que dice el backend en cada cita, no lo que deduciría de su estado', () => {
    const programada = cita('agendado', null)
    expect(puedeCambiar(programada)).toBe(false)
    expect(puedeCambiar({ ...programada, puede_cambiar: true })).toBe(true)
    // Programada pero en la ruta del día, o a pocas horas: el backend dice que no (DEU-2).
    expect(puedeCancelar({ ...programada, puede_cancelar: false, sin_cambios: 'Faltan menos de 4 horas' })).toBe(false)
    expect(puedeCancelar({ ...cita('pendiente_autorizacion', null), puede_cancelar: true })).toBe(true)
  })

  it('las pasadas: cerradas o con la hora cumplida, sin las que están en curso, la más reciente primero', () => {
    const ahora = new Date('2026-11-12T15:00:00Z')
    const todas = [
      cita('agendado', '2026-11-20T15:00:00Z', 'futura'),
      cita('completado', '2026-10-01T15:00:00Z', 'vieja'),
      cita('en_ruta', '2026-11-12T13:00:00Z', 'en-curso'),
      cita('agendado', '2026-11-05T15:00:00Z', 'sin-cerrar'),
      cita('cancelado', '2026-12-01T15:00:00Z', 'cancelada'),
    ]
    expect(pasadas(todas, ahora).map((c) => c.id)).toEqual(['cancelada', 'sin-cerrar', 'vieja'])
  })
})
