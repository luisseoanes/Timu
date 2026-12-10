import { describe, expect, it } from 'vitest'

import { revisarPeticion } from './contrato'

const API = 'http://localhost/api/v1'

describe('el contrato de la API', () => {
  it('deja pasar una petición que la API admite', () => {
    expect(revisarPeticion('GET', `${API}/cartera/contratos?por_renovar=true&limit=1`, null)).toEqual([])
    expect(revisarPeticion('GET', `${API}/tareas?area=operaciones&area=cartera`, null)).toEqual([])
    expect(revisarPeticion('PATCH', `${API}/auth/usuarios/u1`, JSON.stringify({ rol: 'comercial', perfiles: ['comercial', 'administracion'] }))).toEqual([])
  })

  it('caza el orden que la cartera rechazaba en el Inicio de Comercial (2026-12-09)', () => {
    expect(revisarPeticion('GET', `${API}/cartera/contratos?por_renovar=true&orden=fecha_renovacion`, null)).toEqual([
      'GET /api/v1/cartera/contratos: orden=fecha_renovacion: la API solo admite saldo, titular',
    ])
  })

  it('caza lo que la API ignora sin decir nada: un parámetro, un campo o una lista con corchetes', () => {
    expect(revisarPeticion('GET', `${API}/familias?estdo=activa`, null)).toEqual([
      'GET /api/v1/familias: estdo: la API no tiene este parámetro y lo ignora',
    ])
    expect(revisarPeticion('GET', `${API}/tareas?area%5B%5D=cartera`, null)).toEqual([
      'GET /api/v1/tareas: area[]: FastAPI no lee una lista con corchetes (paramsSerializer: { indexes: null })',
    ])
    expect(revisarPeticion('PATCH', `${API}/auth/usuarios/u1`, JSON.stringify({ perfil: ['comercial'] }))).toEqual([
      'PATCH /api/v1/auth/usuarios/{usuario_id}: campo perfil: la API no lo tiene y lo ignora',
    ])
  })

  it('caza un valor fuera de los admitidos, un tipo que no es y un campo obligatorio que falta', () => {
    expect(revisarPeticion('POST', `${API}/auth/usuarios`, JSON.stringify({ nombre: 'X', rol: 'jefe', perfiles: ['jefe'] }))).toEqual([
      expect.stringContaining('campo rol=jefe: la API solo admite'),
      expect.stringContaining('campo perfiles=jefe: la API solo admite'),
      'POST /api/v1/auth/usuarios: falta el campo obligatorio password',
    ])
    expect(revisarPeticion('GET', `${API}/cartera/contratos?por_renovar=si`, null)).toEqual([
      'GET /api/v1/cartera/contratos: por_renovar=si: la API espera un booleano',
    ])
  })

  it('caza una ruta o un método que la API no tiene, y deja lo que no es de la API', () => {
    expect(revisarPeticion('GET', `${API}/familia`, null)).toEqual(['GET /api/v1/familia: la API no tiene esta ruta'])
    expect(revisarPeticion('DELETE', `${API}/familias`, null)).toEqual(['DELETE /api/v1/familias: la ruta no admite DELETE'])
    expect(revisarPeticion('GET', 'https://almacenamiento.local/adjunto.pdf?firma=x', null)).toEqual([])
  })
})
