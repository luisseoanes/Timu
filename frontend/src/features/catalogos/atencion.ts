import type { ModoAtencion } from '@/types'

// Dónde va TIMU a casa en cada municipio (6.5, respuesta 63; core/enums.py, ModoAtencion).
export const MODOS_ATENCION: ModoAtencion[] = ['a_domicilio', 'zona_centrica', 'sin_domicilio']

export const NOMBRE_MODO_ATENCION: Record<ModoAtencion, string> = {
  a_domicilio: 'A domicilio',
  zona_centrica: 'Solo zona céntrica',
  sin_domicilio: 'Sin domicilio',
}

/** «Girardota queda sin domicilio»: cómo se lee el modo detrás del nombre del municipio. */
export const MODO_EN_FRASE: Record<ModoAtencion, string> = {
  a_domicilio: 'a domicilio',
  zona_centrica: 'solo en la zona céntrica',
  sin_domicilio: 'sin domicilio',
}
