import { moneda } from '@/lib/formato'
import type { AliadoParaRemitir } from '@/types'

/** «80 % hasta $ 200.000»: lo que cubre TIMU de una atención en la aliada, por remisión o por
 * convenio. El convenio la trae opcional en su tipo: el backend la deja en 100 si no se envía. */
export function cobertura(r: { cobertura_pct?: number; tope_cubierto?: string | null }): string {
  return `${r.cobertura_pct ?? 100} %${r.tope_cubierto ? ` hasta ${moneda(r.tope_cubierto)}` : ''}`
}

/** «AnesVet (especialista) · Medellín»: a quién se remite y dónde está. Lo que es, solo si no es una clínica. */
export function aQuien(a: AliadoParaRemitir): string {
  return `${a.nombre}${a.tipo_nombre === 'Clínica veterinaria' ? '' : ` (${a.tipo_nombre.toLowerCase()})`} · ${a.ciudad}`
}

/** Lo que se atiende en una aliada y no es la consulta: se cubre según el convenio con la clínica. En lo
 * demás manda el plan (unidad 72b; `TIPO_SERVICIO_ALIADA`, aliadas/service.py en el backend). */
export const SEGUN_EL_CONVENIO = 'atencion_aliada'
