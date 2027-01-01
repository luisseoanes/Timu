import { describe, expect, it } from 'vitest'

import type { PlanPortal } from './api'
import { alPagar, cupo, estadoDelPlan, finDeLinea, frase, motivoSinAgendar, planesDe } from './plan'

const plan = (estado: string, mascotas = ['Luna', 'Michi'], motivo: string | null = null): PlanPortal => ({
  estado,
  motivo_sin_agendar: motivo,
  motivo_sin_alta: null,
  aviso_pausa: null,
  motivo_sin_orientacion: null,
  cobertura_vuelve: null,
  modo_atencion: 'a_domicilio',
  atencion_en_casa: null, consulta_en_aliada: null,
  tipos_agendables: [],
  periodicidad: 'mensual',
  valor_periodo: '75000.00',
  valor_mensual: '75000.00',
  fecha_inicio: '2026-01-01',
  fecha_renovacion: '2027-01-01',
  contrato_en_pdf: true,
  mascotas: mascotas.map((m) => ({ mascota_id: m, mascota: m, plan: 'Plan Familiar', color: 'verde' as const, valor_mensual: '37500.00', beneficios: [] })),
})

describe('el plan dicho a la familia', () => {
  it('dice por qué está como está y qué hacer', () => {
    expect(frase(plan('activa'), 0)).toBe('Tu plan está al día. Se renueva el 1 de enero de 2027.')
    expect(frase(plan('congelada'), 3)).toBe('Tus 3 cuotas vencidas pausaron el plan. Al pagar, la cobertura de Luna y Michi vuelve 24 horas hábiles después.')
    expect(frase(plan('congelada', ['Luna']), 1)).toBe('Tu cuota vencida pausó el plan. Al pagar, la cobertura de Luna vuelve 24 horas hábiles después.')
    // En la espera para reactivar ya salió de la pausa; la hora la dice el aviso del backend.
    expect(frase({ ...plan('activa'), cobertura_vuelve: '2026-12-14T20:00:00Z' }, 0)).toBe('Tu plan salió de la pausa.')
    expect(frase(plan('congelada'), 0)).toMatch(/en pausa/)
    // Sin la línea no se sabe cuántas: no inventa un número ni dice que no hay ninguna.
    expect(frase(plan('congelada'), null)).toBe('Tus cuotas vencidas pausaron el plan. Al pagar, la cobertura de Luna y Michi vuelve 24 horas hábiles después.')
    // Respuesta 47 de TIMU: en los días de gracia conserva todos los servicios del plan.
    expect(frase(plan('en_mora'), 2)).toBe('Tienes cuotas vencidas. Mientras tanto sigues con todos los servicios del plan; págalas para que no se pause.')
    expect(frase(plan('cancelada'), 0)).toMatch(/cancelado/)
    // Sin prometer un WhatsApp que nada envía (unidad 8d-3, IF-29).
    expect(frase(plan('prospecto'), 0)).toBe('Tu afiliación está en proceso.')
    expect(frase(null, 0)).toMatch(/Aún no tienes un plan activo/)
  })

  it('dice por qué no se puede agendar con las palabras del backend, sin copiar su regla', () => {
    expect(motivoSinAgendar(plan('activa'))).toBeNull()
    // Lo decide la API: con el plan activo pero vencido, tampoco (el portal no lo sabría solo).
    expect(motivoSinAgendar(plan('activa', ['Luna'], 'Tu plan venció y no se ha renovado.'))).toBe('Tu plan venció y no se ha renovado.')
    expect(motivoSinAgendar(null)).toMatch(/plan activo/)
    expect(motivoSinAgendar(undefined)).not.toBeNull()
  })

  it('dice el cupo de frente, sin «ilimitado»', () => {
    const b = { beneficio_codigo: 'x', nombre: 'X', cupo: 6, periodo: 'anual', usados: 2, disponibles: 4, cobertura_pct: 100 }
    expect(cupo(b)).toBe('le quedan 4 de 6 este año')
    expect(cupo({ ...b, periodo: 'mensual', cupo: 2, disponibles: 1 })).toBe('le queda 1 de 2 este mes')
    expect(cupo({ ...b, cupo: null, disponibles: null })).toBe('sin tope de usos este año')
  })

  it('para la familia el plan congelado está «en pausa», la misma palabra que la frase, y avisa', () => {
    expect(estadoDelPlan('congelada')).toEqual({ label: 'En pausa', tono: 'alerta' })
    // En la espera de 24 horas hábiles tras pagar ya no está en pausa, pero aún no cubre: dice cuándo vuelve.
    const anio = new Date().getFullYear()
    expect(estadoDelPlan('activa', `${anio}-12-08T05:00:00Z`)).toEqual({ label: 'Vuelve el 8 dic', tono: 'info' })
    expect(estadoDelPlan('activa', null)).toEqual({ label: 'Activo', tono: 'ok' })
    expect(estadoDelPlan('activa').tono).toBe('ok')
    expect(estadoDelPlan('otro')).toEqual({ label: 'En proceso', tono: 'info' })
  })

  it('agrupa los peludos por plan, con el color del catálogo', () => {
    const p = plan('activa', ['Luna', 'Michi'])
    p.mascotas[1] = { ...p.mascotas[1], plan: 'Colita Feliz', color: 'naranja' }
    expect(planesDe(p)).toEqual([
      { nombre: 'Plan Familiar', color: 'verde', mascotas: ['Luna'] },
      { nombre: 'Colita Feliz', color: 'naranja', mascotas: ['Michi'] },
    ])
  })

  it('cierra la línea diciendo qué viene, según el plan', () => {
    expect(finDeLinea(plan('congelada'))).toMatch(/^Al ponerte al día/)
    expect(finDeLinea(plan('activa'), 'Luna')).toBe('Nada más programado. Cuando agendes una visita para Luna, aparece aquí.')
    // En mora se agenda igual: el cierre no le pide ponerse al día.
    expect(finDeLinea(plan('en_mora'))).toMatch(/^Nada más programado/)
    // La línea de un peludo no lleva cuotas: su cierre no las promete.
    expect(finDeLinea(plan('congelada'), 'Michi')).toBe('Al ponerte al día, aquí aparecen las vacunas, desparasitaciones y visitas que agendes para Michi.')
  })

  it('junto al saldo dice qué cambia al pagar', () => {
    expect(alPagar(plan('congelada'))).toMatch(/sale de la pausa y la cobertura vuelve 24 horas hábiles después/)
    expect(alPagar(plan('en_mora'))).toMatch(/no se pausa/)
    expect(alPagar(plan('activa'))).toBeNull()
  })
})
