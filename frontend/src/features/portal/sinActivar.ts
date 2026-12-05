import type { FamiliaRead } from '@/types'

/** Unidad 66 (respuesta 52 de TIMU): la afiliación en línea que aún no aprueba el equipo, o que no se
 * aprobó. Sin contrato no hay plan, cuotas ni agenda: cada página del portal lo dice de frente, en vez
 * de lo que diría a quien no tiene plan. A la familia no se le nombra el área: «nuestro equipo». */
export interface SinActivar {
  estado: 'revision' | 'rechazada'
  titulo: string
  texto: string
}

const RECHAZO = 'Afiliación rechazada: '
export const DUDAS = 'Si tienes dudas, escríbenos por WhatsApp.'

export function afiliacionSinActivar(f: FamiliaRead | undefined): SinActivar | null {
  if (!f) return null
  if (f.por_aprobar_desde)
    return {
      estado: 'revision',
      titulo: 'Tu afiliación está en revisión',
      texto: 'Recibimos tu pago y tus datos. Nuestro equipo revisa tu afiliación y, al aprobarla, queda activa aquí.',
    }
  if (f.dada_de_baja_en && f.motivo_baja?.startsWith(RECHAZO))
    return { estado: 'rechazada', titulo: 'Tu afiliación no fue aprobada', texto: `${f.motivo_baja.slice(RECHAZO.length)}.` }
  return null
}
