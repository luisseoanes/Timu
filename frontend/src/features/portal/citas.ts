import type { NombreIcono } from '@/components/Icono'
import type { Tono } from '@/lib/estados'
import type { RemisionPortal, ServicioPortalRead } from '@/types'

// Las citas dichas a la familia (R3-POR-02): el estado con sus palabras y qué se puede hacer
// con cada una, según lo que dice el backend (`portal/service.py`, `que_puede`).

type EstadoCita = { label: string; tono: Tono; icono?: NombreIcono; explicacion?: string }

const ESTADOS: Record<string, EstadoCita> = {
  // Unidad 8c (decidido con el usuario el 2026-12-15): sin fecha, «Por confirmar» en su lugar.
  solicitado: { label: 'Recibida', tono: 'info', explicacion: 'TIMU la está revisando.' },
  // Unidad 7c (textos decididos con el usuario el 2026-12-12): la explicación cambia según qué
  // autorización falta (`estadoDeCita`); esta, si el backend no lo dice.
  pendiente_autorizacion: { label: 'Por autorizar', tono: 'alerta', explicacion: 'Espera una autorización antes de programarse: la fecha es una propuesta.' },
  // Autorizada, pero su fecha propuesta ya no se podía (sin cupo, un día bloqueado, en el pasado o con
  // el plan agotado): Atención tiene la tarea de acordar otra (`_al_autorizar`). La fecha pudo ponerla
  // el equipo, así que no es «la que pediste», y a la familia no se le nombra el perfil (IF-1, unidad 8d-3,
  // decidido con el usuario el 2026-12-17).
  autorizado: {
    label: 'Autorizada',
    tono: 'alerta',
    explicacion: 'Está autorizada, pero no pudo quedar en la fecha que tenía. El equipo de TIMU te escribe para acordar otra.',
  },
  // Programada es que tiene fecha; Confirmada, que la familia dijo que sí (6.10-05). Las dos llevan el
  // visto; lo que pasa ahora (en camino, en atención) va en informativo.
  agendado: { label: 'Programada', tono: 'ok' },
  confirmado: { label: 'Confirmada', tono: 'ok' },
  reprogramado: { label: 'Con otra fecha', tono: 'alerta' },
  en_ruta: { label: 'En camino', tono: 'info', explicacion: 'El médico va en camino.' },
  en_atencion: { label: 'En atención', tono: 'info', explicacion: 'El médico está con tu peludo.' },
  // Atendida comparte el tono de Programada, pero no el visto: lleva la huella del peludo atendido.
  completado: { label: 'Atendida', tono: 'ok', icono: 'huella' },
  cancelado: { label: 'Cancelada', tono: 'neutro' },
  // Sin decir quién: también la familia puede no autorizarla (unidad 7c), y el motivo es del equipo.
  no_autorizado: { label: 'No autorizada', tono: 'neutro', explicacion: 'No se autorizó. Si tienes dudas, escríbenos por WhatsApp.' },
}

const FALTA_LA_FAMILIA = 'Falta tu autorización: escríbenos por WhatsApp para darla. La fecha es una propuesta.'
const FALTA_EL_MEDICO = 'El médico la revisa antes de programarla. La fecha es una propuesta.'

/** El estado de la cita en palabras. Si espera autorización, `falta` (lo dice el backend) decide a
 * quién: la de la familia se la pide a ella; la del médico, la revisa él. */
export function estadoDeCita(estado: string, falta: readonly string[] = []): EstadoCita {
  const base = ESTADOS[estado] ?? { label: estado, tono: 'neutro' }
  if (estado !== 'pendiente_autorizacion' || falta.length === 0) return base
  return { ...base, explicacion: falta.includes('familia') ? FALTA_LA_FAMILIA : FALTA_EL_MEDICO }
}

/** Lo remitido a una clínica aliada (unidad 72b, decidido con el usuario el 2026-12-21): lo sigue su remisión, no
 * una hora de TIMU. Atendida o cancelada se dice como cualquier cita. */
const DE_LA_REMISION: Partial<Record<RemisionPortal['situacion'], EstadoCita>> = {
  vigente: { label: 'Aprobada', tono: 'ok' },
  suspendida: { label: 'En pausa', tono: 'alerta' },
  vencida: { label: 'Vencida', tono: 'neutro', explicacion: 'Ya no sirve. Si la necesitas otra vez, escríbenos por WhatsApp.' },
}

/** El estado de una cita, esté en la agenda de TIMU o en una clínica aliada. */
export const estadoDe = (s: ServicioPortalRead): EstadoCita =>
  (s.remision && DE_LA_REMISION[s.remision.situacion]) || estadoDeCita(s.estado, s.falta_autorizacion)

/** Venció sin que la clínica la reportara: ya no viene, aunque TIMU todavía no la haya cerrado. */
const vencio = (s: ServicioPortalRead) => s.remision?.situacion === 'vencida'

/** Lo que viene: lo que la API da por abierto, menos la remisión que ya venció. */
export const proximas = (abiertas: ServicioPortalRead[]) => abiertas.filter((s) => !vencio(s))

/** Qué se puede hacer con una cita lo dice el backend en cada una (estado, ruta y antelación): el
 * portal no copia sus reglas (DEU-2). */
export const puedeCambiar = (s: ServicioPortalRead) => s.puede_cambiar ?? false

export const puedeCancelar = (s: ServicioPortalRead) => s.puede_cancelar ?? false

const CERRADAS = new Set(['completado', 'cancelado', 'no_autorizado'])

/**
 * La fecha que se le muestra a la familia. La de lo autorizado que no pudo quedar en ella ya no vale:
 * sale «Por confirmar», como la solicitud (revisor de diseño de la 8d-3, decidido con el usuario el
 * 2026-12-17).
 */
export const fechaQueVale = (s: ServicioPortalRead) => (s.estado === 'autorizado' ? null : s.programado_para)

/** Atendida, cancelada o no autorizada: ya no tendrá fecha si no la tiene. */
export const estaCerrada = (estado: string) => CERRADAS.has(estado)
/** Una visita en camino o en atención es de ahora, aunque su hora ya pasó. */
// Siguen abiertas aunque su fecha ya pasara: en curso, o esperando autorización o una fecha nueva.
const ESTA_EN_CURSO = new Set(['en_ruta', 'en_atencion', 'pendiente_autorizacion', 'autorizado'])

/** Para ordenar las pasadas: de una remisión, el día en que la atendieron o en que venció. */
const cuandoFue = (s: ServicioPortalRead) => (s.remision ? (s.remision.fecha_atencion ?? s.remision.vence_en) : (s.programado_para ?? ''))

/** Las pasadas: atendidas, canceladas o con la hora ya cumplida; de la más reciente a la más antigua. */
export function pasadas(todas: ServicioPortalRead[], ahora = new Date()): ServicioPortalRead[] {
  return todas
    .filter((s) => CERRADAS.has(s.estado) || vencio(s) || (s.programado_para !== null && new Date(s.programado_para) < ahora && !ESTA_EN_CURSO.has(s.estado)))
    .sort((a, b) => cuandoFue(b).localeCompare(cuandoFue(a)))
}
