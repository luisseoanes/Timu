import type { FamiliaRead } from '@/types'

/** Unidad 66 (respuesta 52 de TIMU): la afiliación en línea que aún no aprueba el equipo. Sin contrato
 * no hay plan, cuotas ni agenda: cada página del portal lo dice de frente, en vez de lo que diría a
 * quien no tiene plan. A la familia no se le nombra el área: «nuestro equipo». Una afiliación
 * rechazada da de baja la ficha, y sin ficha activa no hay portal (`PortalLayout` lo dice). */
export interface SinActivar {
  titulo: string
  texto: string
}

export const DUDAS = 'Si tienes dudas, escríbenos por WhatsApp.'

export function afiliacionSinActivar(f: FamiliaRead | undefined): SinActivar | null {
  if (!f?.por_aprobar_desde) return null
  return {
    titulo: 'Tu afiliación está en revisión',
    texto: 'Recibimos tu pago y tus datos. Nuestro equipo revisa tu afiliación y, si la aprueba, queda activa aquí.',
  }
}
