import { describe, expect, it } from 'vitest'

import { perfilesDe, puede, tienePerfil } from './permisos'
import { usuarioDe } from '@/test/handlers'
import { obligacion } from '@/test/obligacion'

describe('permisos', () => {
  it('una persona con varios perfiles puede lo de todos, y nada más', obligacion('12-09'), () => {
    // Respuesta 51: una de las personas de Administración lleva además Comercial.
    const laura = usuarioDe('administracion', 'Laura', ['administracion', 'comercial'])
    expect(puede(laura, 'cartera')).toBe(true)
    expect(puede(laura, 'mercadeo')).toBe(true)
    expect(puede(laura, 'clinico')).toBe(false)
    expect(puede(laura, 'administrar')).toBe(false)
    expect(puede(usuarioDe('comercial'), 'cartera')).toBe(false)
  })

  it('sin la lista de perfiles, la persona tiene solo el principal', () => {
    const viejo = { rol: 'medico' as const, perfiles: [] }
    expect(perfilesDe(viejo)).toEqual(['medico'])
    expect(tienePerfil(viejo, ['medico', 'auxiliar'])).toBe(true)
    expect(tienePerfil(null, ['medico'])).toBe(false)
  })
})
