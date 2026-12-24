import { telefonoNacional } from '@/lib/formato'
import type { ClinicaRead, DiaHorario, TelefonoAliada, TipoAliada } from '@/types'

// Lo que se escribe en la ventana de un aliado (`EditorAliado`) y lo que se manda a la API.

export const DIAS = [
  { clave: 'lunes', nombre: 'Lunes' },
  { clave: 'martes', nombre: 'Martes' },
  { clave: 'miercoles', nombre: 'Miércoles' },
  { clave: 'jueves', nombre: 'Jueves' },
  { clave: 'viernes', nombre: 'Viernes' },
  { clave: 'sabado', nombre: 'Sábado' },
  { clave: 'domingo', nombre: 'Domingo' },
  { clave: 'festivos', nombre: 'Festivos' },
] as const
export type Dia = (typeof DIAS)[number]['clave']

export interface HorarioBorrador {
  siempre: boolean
  /** Un día que no está no se nombra: no se sabe. Cerrado es otra cosa, y se dice. */
  dias: Partial<Record<Dia, Required<DiaHorario>>>
  nota: string
}

export interface Borrador {
  nombre: string
  nit: string
  tipos: TipoAliada[]
  servicios: string
  tiene_sede: boolean
  a_domicilio: boolean
  ciudad: string
  barrio: string
  direccion: string
  como_llegar: string
  telefonos: { numero: string; whatsapp: boolean; nota: string }[]
  email: string
  horario: HorarioBorrador
  en_portada: boolean
  orden_portada: string
  presentacion: string
}

/** Lo que admite la API de un aliado: lo suyo, sin lo que ella arma (el texto del horario, el logo). */
export type DatosAliado = Omit<ClinicaRead, 'id' | 'activa' | 'tipo_nombre' | 'horario' | 'atiende_24h' | 'logo_url'>

const NUEVO: Borrador = {
  nombre: '',
  nit: '',
  tipos: [],
  servicios: '',
  tiene_sede: true,
  a_domicilio: false,
  ciudad: '',
  barrio: '',
  direccion: '',
  como_llegar: '',
  telefonos: [],
  email: '',
  horario: { siempre: false, dias: {}, nota: '' },
  en_portada: false,
  orden_portada: '0',
  presentacion: '',
}

const telefonoEscrito = (t: TelefonoAliada) => ({ numero: telefonoNacional(t.numero), whatsapp: t.whatsapp ?? false, nota: t.nota ?? '' })

export function borradorDe(a?: ClinicaRead): Borrador {
  if (!a) return NUEVO
  const h = a.horario_semanal
  return {
    nombre: a.nombre,
    nit: a.nit ?? '',
    tipos: a.tipos,
    servicios: a.servicios ?? '',
    tiene_sede: a.tiene_sede,
    a_domicilio: a.a_domicilio,
    ciudad: a.ciudad,
    barrio: a.barrio ?? '',
    direccion: a.direccion ?? '',
    como_llegar: a.como_llegar ?? '',
    telefonos: a.telefonos.map(telefonoEscrito),
    email: a.email ?? '',
    horario: { siempre: h?.siempre ?? false, dias: (h?.dias ?? {}) as HorarioBorrador['dias'], nota: h?.nota ?? '' },
    en_portada: a.en_portada,
    orden_portada: String(a.orden_portada),
    presentacion: a.presentacion ?? '',
  }
}

const nada = (s: string) => s.trim() || null

/** El horario como lo guarda la API, o nada si no se ha escrito. */
export function horarioDe({ siempre, dias, nota }: HorarioBorrador): DatosAliado['horario_semanal'] {
  if (siempre) return { siempre, dias: {}, nota: nada(nota) }
  const escritos = Object.fromEntries(
    DIAS.flatMap(({ clave }) => {
      const d = dias[clave]
      return d ? [[clave, { como: d.como, franjas: d.como === 'franjas' ? d.franjas : [] }]] : []
    }),
  )
  return Object.keys(escritos).length || nada(nota) ? { siempre: false, dias: escritos, nota: nada(nota) } : null
}

/** Con todas las horas puestas: a medias, no hay qué leer. */
export const horarioCompleto = ({ siempre, dias }: HorarioBorrador) =>
  siempre || Object.values(dias).every((d) => d.como !== 'franjas' || d.franjas.every((f) => f.desde && f.hasta))

export const datosDe = (b: Borrador): DatosAliado => ({
  nombre: b.nombre.trim(),
  nit: nada(b.nit),
  tipos: b.tipos,
  servicios: nada(b.servicios),
  tiene_sede: b.tiene_sede,
  a_domicilio: b.a_domicilio,
  ciudad: b.ciudad,
  barrio: nada(b.barrio),
  direccion: nada(b.direccion),
  como_llegar: nada(b.como_llegar),
  telefonos: b.telefonos.map((t) => ({ numero: t.numero.trim(), whatsapp: t.whatsapp, nota: nada(t.nota) })),
  email: nada(b.email),
  horario_semanal: horarioDe(b.horario),
  en_portada: b.en_portada,
  orden_portada: Number(b.orden_portada || 0),
  presentacion: nada(b.presentacion),
})

/** Solo lo que cambió: si dos personas editan a la vez, ninguna le pisa a la otra lo que no tocó. */
export function cambios(antes: DatosAliado, ahora: DatosAliado): Partial<DatosAliado> {
  return Object.fromEntries(Object.entries(ahora).filter(([campo, valor]) => JSON.stringify(valor) !== JSON.stringify(antes[campo as keyof DatosAliado])))
}

/** Dónde atiende, en palabras, para la ficha. */
export function dondeAtiende({ tiene_sede, a_domicilio }: Pick<ClinicaRead, 'tiene_sede' | 'a_domicilio'>): string {
  if (tiene_sede) return a_domicilio ? 'En su sede y a domicilio' : 'En su sede'
  return a_domicilio ? 'A domicilio, sin sede' : 'Sin sede abierta'
}
