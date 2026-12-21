import { describe, expect, it } from 'vitest'

import { obligacion } from '@/test/obligacion'
import type { ServicioPortalRead } from '@/types'

import { estadoDe, estadoDeCita, pasadas, proximas, puedeCambiar, puedeCancelar } from './citas'

const cita = (estado: string, programado_para: string | null, id = estado): ServicioPortalRead => ({
  id,
  mascota_id: null,
  tipo_codigo: 'consulta_domiciliaria',
  estado,
  programado_para,
  termina_en: null,
})

describe('lo remitido a una clínica aliada (unidad 72b)', () => {
  const remitida = (situacion: 'vigente' | 'suspendida' | 'vencida' | 'usada' | 'anulada', estado = 'agendado', fecha_atencion: string | null = null): ServicioPortalRead => ({
    ...cita(estado, null, situacion),
    tipo_codigo: 'consulta_aliada',
    remision: { situacion, clinica: 'Clínica Norte', direccion: null, telefono: null, codigo: null, emitida_en: '2026-11-01', vence_en: '2026-12-01', fecha_atencion },
  })

  it('lo sigue su remisión: no está «Programada» y, cerrada, se dice como las demás', () => {
    expect(estadoDe(remitida('vigente'))).toEqual({ label: 'Aprobada', tono: 'ok' })
    expect(estadoDe(remitida('usada', 'completado')).label).toBe('Atendida')
    expect(estadoDe(remitida('anulada', 'cancelado')).label).toBe('Cancelada')
    expect(estadoDe(cita('agendado', null)).label).toBe('Programada')
  })

  it('viene mientras sirva, y vencida pasa a las pasadas, ordenada por su día', () => {
    const todas = [remitida('vigente'), remitida('suspendida'), remitida('vencida'), remitida('usada', 'completado', '2026-11-20'), cita('completado', '2026-11-25T15:00:00Z')]
    expect(proximas(todas.slice(0, 3)).map((s) => s.id)).toEqual(['vigente', 'suspendida'])
    expect(pasadas(todas).map((s) => s.id)).toEqual(['vencida', 'completado', 'usada'])
  })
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
    const estados = ['solicitado', 'pendiente_autorizacion', 'autorizado', 'agendado', 'reprogramado', 'en_ruta', 'en_atencion', 'completado', 'cancelado', 'no_autorizado']
    const faltas = [[], ['familia'], ['profesional']]
    for (const estado of estados)
      for (const falta of faltas) {
        const texto = JSON.stringify(estadoDeCita(estado, falta))
        expect(texto).not.toMatch(/confirm/i)
        // Que TIMU escriba por WhatsApp depende de una plantilla que puede faltar: ningún estado lo
        // promete. Pedirle a la familia que escriba ella (unidad 7c) no es una promesa.
        expect(texto).not.toMatch(/(te|le) (escribimos|enviamos|mandamos|llega)[^.]*whatsapp/i)
      }
  })

  it('lo confirmado se dice Confirmada, con el tono de lo programado', obligacion('6.10-05', 'el portal dice Confirmada lo confirmado'), () => {
    expect(estadoDeCita('confirmado')).toEqual({ label: 'Confirmada', tono: 'ok' })
    expect(pasadas([cita('confirmado', '2099-01-10T15:00:00Z')])).toEqual([])
  })

  it('lo que espera dice qué autorización falta, y la fecha es una propuesta', obligacion('6.5-02', 'la fecha propuesta no ocupa cupo'), () => {
    expect(estadoDeCita('pendiente_autorizacion', ['familia']).explicacion).toBe(
      'Falta tu autorización: escríbenos por WhatsApp para darla. La fecha es una propuesta.',
    )
    expect(estadoDeCita('pendiente_autorizacion', ['profesional']).explicacion).toBe(
      'El médico la revisa antes de programarla. La fecha es una propuesta.',
    )
    // Si faltan las dos, se le pide la suya.
    expect(estadoDeCita('pendiente_autorizacion', ['profesional', 'familia']).explicacion).toMatch(/^Falta tu autorización/)
    expect(estadoDeCita('autorizado')).toEqual({
      label: 'Autorizada',
      tono: 'alerta',
      // IF-1 (unidad 8d-3, decidido con el usuario el 2026-12-17): la fecha pudo no quedar por el cupo,
      // un día bloqueado o el plan agotado, y la pudo poner el equipo.
      explicacion: 'Está autorizada, pero no pudo quedar en la fecha que tenía. El equipo de TIMU te escribe para acordar otra.',
    })
    // Unidad 8c (decidido con el usuario el 2026-12-15): la solicitud y lo que no se autorizó, dichos
    // sin prometer nada y sin decir quién (también la familia puede decir que no).
    expect(estadoDeCita('solicitado')).toEqual({ label: 'Recibida', tono: 'info', explicacion: 'TIMU la está revisando.' })
    expect(estadoDeCita('no_autorizado')).toEqual({
      label: 'No autorizada',
      tono: 'neutro',
      explicacion: 'No se autorizó. Si tienes dudas, escríbenos por WhatsApp.',
    })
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
      // Unidad 7c: lo que no se autorizó está cerrado; lo que espera, o quedó autorizado sin
      // cupo en su fecha propuesta, sigue abierto aunque esa fecha ya pasara.
      cita('no_autorizado', '2026-11-20T15:00:00Z', 'no-autorizada'),
      cita('pendiente_autorizacion', '2026-11-10T15:00:00Z', 'espera'),
      cita('autorizado', '2026-11-10T15:00:00Z', 'por-programar'),
    ]
    expect(pasadas(todas, ahora).map((c) => c.id)).toEqual(['cancelada', 'no-autorizada', 'sin-cerrar', 'vieja'])
  })
})
