import type { LineaWhatsApp } from '@/types/api'

/** Cómo se llama en pantalla cada número de WhatsApp de TIMU (respuesta 54, unidad 63f). */
export const NOMBRE_LINEA: Record<LineaWhatsApp, string> = {
  atencion: 'Atención al Afiliado',
  comercial: 'Comercial',
}
