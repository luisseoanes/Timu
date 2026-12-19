/**
 * Etiqueta y tono de cada estado del sistema. Un solo mapeo para toda la aplicación,
 * para que el mismo estado se vea igual en cualquier módulo (docs/frontend/components.md).
 */

export type Tono = 'ok' | 'alerta' | 'info' | 'peligro' | 'neutro'

export interface Estado {
  label: string
  tono: Tono
  /** Icono propio cuando varios estados comparten tono y hay que distinguirlos sin leer:
   * programado, en ruta y en atención son todos del camino normal (tono informativo). «Por
   * autorizar» lleva la llave: el triángulo del tono de aviso es de lo vencido. «Pendiente» lleva
   * la entrada (unidad 8b): fuera del grupo de solicitudes no se distinguía de lo programado.
   * «Confirmado» lleva el visto (unidad 9d): es lo que se busca en la agenda de mañana. */
  icono?: 'rutas' | 'pulso' | 'arriba' | 'llave' | 'entrante' | 'check'
}

const AFILIACION: Record<string, Estado> = {
  activa: { label: 'Activa', tono: 'ok' },
  prospecto: { label: 'Prospecto', tono: 'info' },
  en_mora: { label: 'En mora', tono: 'alerta' },
  congelada: { label: 'Congelada', tono: 'neutro' },
  cancelada: { label: 'Cancelada', tono: 'peligro' },
}

// Con las palabras del documento de requerimientos (6.10, unidad 9d): el código guarda las suyas.
const SERVICIO: Record<string, Estado> = {
  solicitado: { label: 'Pendiente', tono: 'info', icono: 'entrante' },
  pendiente_autorizacion: { label: 'Por autorizar', tono: 'alerta', icono: 'llave' },
  autorizado: { label: 'Autorizado', tono: 'info' },
  agendado: { label: 'Programado', tono: 'info' },
  confirmado: { label: 'Confirmado', tono: 'info', icono: 'check' },
  reprogramado: { label: 'Reprogramado', tono: 'alerta' },
  en_ruta: { label: 'En ruta', tono: 'info', icono: 'rutas' },
  en_atencion: { label: 'En atención', tono: 'info', icono: 'pulso' },
  completado: { label: 'Realizado', tono: 'ok' },
  cancelado: { label: 'Cancelado', tono: 'peligro' },
  no_autorizado: { label: 'No autorizado', tono: 'neutro' },
}

const CUOTA: Record<string, Estado> = {
  pendiente: { label: 'Pendiente', tono: 'info' },
  parcial: { label: 'Abono parcial', tono: 'alerta' },
  pagada: { label: 'Pagada', tono: 'ok' },
  vencida: { label: 'Vencida', tono: 'peligro' },
  anulada: { label: 'Anulada', tono: 'neutro' },
}

const PAGO: Record<string, Estado> = {
  pendiente: { label: 'Pendiente', tono: 'info' },
  aprobado: { label: 'Aprobado', tono: 'ok' },
  rechazado: { label: 'Rechazado', tono: 'peligro' },
  reversado: { label: 'Reversado', tono: 'peligro' },
  anulado: { label: 'Anulado', tono: 'neutro' },
}

const TAREA: Record<string, Estado> = {
  abierta: { label: 'Abierta', tono: 'info' },
  en_progreso: { label: 'En progreso', tono: 'alerta' },
  cerrada: { label: 'Cerrada', tono: 'ok' },
}

const PRIORIDAD: Record<string, Estado> = {
  // La × del tono peligro se lee como anulado: una prioridad alta sube.
  alta: { label: 'Alta', tono: 'peligro', icono: 'arriba' },
  media: { label: 'Media', tono: 'alerta' },
  baja: { label: 'Baja', tono: 'neutro' },
}

const PREVENTIVO: Record<string, Estado> = {
  programado: { label: 'Programado', tono: 'info' },
  aplicado: { label: 'Aplicado', tono: 'ok' },
  cancelado: { label: 'Cancelado', tono: 'neutro' },
  vencido: { label: 'Vencido', tono: 'peligro' },
}

const RUTA: Record<string, Estado> = {
  planificada: { label: 'Planificada', tono: 'info' },
  en_curso: { label: 'En curso', tono: 'info' },
  finalizada: { label: 'Finalizada', tono: 'ok' },
  cancelada: { label: 'Cancelada', tono: 'neutro' },
  pendiente: { label: 'Pendiente', tono: 'info' },
  // Derivado: la parada pendiente que toca ahora (features/rutas/ruta.ts).
  proxima: { label: 'Próxima', tono: 'info' },
  // Derivado: pendiente con la franja ya pasada (features/rutas/ruta.ts, `atrasada`).
  atrasada: { label: 'Atrasada', tono: 'alerta' },
  en_camino: { label: 'En camino', tono: 'info' },
  en_sitio: { label: 'En sitio', tono: 'info' },
  completada: { label: 'Completada', tono: 'ok' },
  omitida: { label: 'Omitida', tono: 'neutro' },
}

const HISTORIA: Record<string, Estado> = {
  borrador: { label: 'Borrador', tono: 'alerta' },
  firmada: { label: 'Firmada', tono: 'ok' },
  corregida: { label: 'Corregida', tono: 'neutro' },
}

const VIRTUAL: Record<string, Estado> = {
  en_cola: { label: 'En cola', tono: 'alerta' },
  en_atencion: { label: 'En atención', tono: 'info' },
  respondida: { label: 'Respondida', tono: 'ok' },
  cerrada: { label: 'Cerrada', tono: 'neutro' },
}

const CAMPANA: Record<string, Estado> = {
  borrador: { label: 'Borrador', tono: 'neutro' },
  programada: { label: 'Programada', tono: 'info' },
  en_envio: { label: 'Enviando', tono: 'alerta' },
  finalizada: { label: 'Finalizada', tono: 'ok' },
  cancelada: { label: 'Cancelada', tono: 'peligro' },
}

const ETAPA: Record<string, Estado> = {
  nuevo: { label: 'Nuevo', tono: 'info' },
  contactado: { label: 'Contactado', tono: 'info' },
  cotizado: { label: 'Cotizado', tono: 'alerta' },
  en_afiliacion: { label: 'En afiliación', tono: 'alerta' },
  afiliado: { label: 'Afiliado', tono: 'ok' },
  perdido: { label: 'Perdido', tono: 'neutro' },
}

const REMISION: Record<string, Estado> = {
  emitida: { label: 'Emitida', tono: 'info' },
  utilizada: { label: 'Utilizada', tono: 'ok' },
  anulada: { label: 'Anulada', tono: 'neutro' },
  vencida: { label: 'Vencida', tono: 'neutro' },
}

const PENDIENTE: Record<string, Estado> = {
  pendiente_autorizacion: { label: 'Por autorizar', tono: 'alerta', icono: 'llave' },
  autorizado: { label: 'Autorizado', tono: 'info' },
  en_gestion: { label: 'En gestión', tono: 'info' },
  resuelto: { label: 'Resuelto', tono: 'ok' },
  no_autorizado: { label: 'No autorizado', tono: 'neutro' },
}

// core/enums.py, EstadoEventoPasarela.
const EVENTO_PASARELA: Record<string, Estado> = {
  recibido: { label: 'Recibido', tono: 'info' },
  procesado: { label: 'Procesado', tono: 'ok' },
  ignorado: { label: 'Ignorado', tono: 'neutro' },
  error: { label: 'Con error', tono: 'peligro' },
}

// core/enums.py, EstadoPrompt.
const PROMPT: Record<string, Estado> = {
  borrador: { label: 'Borrador', tono: 'alerta' },
  activo: { label: 'Activa', tono: 'ok' },
  retirado: { label: 'Retirada', tono: 'neutro' },
}

// core/enums.py, EstadoConsultaIa.
const CONSULTA_IA: Record<string, Estado> = {
  ok: { label: 'Respondió', tono: 'ok' },
  rechazo: { label: 'Se negó', tono: 'alerta' },
  error: { label: 'Falló', tono: 'peligro' },
  presupuesto_agotado: { label: 'Sin presupuesto', tono: 'alerta' },
  desactivada: { label: 'IA apagada', tono: 'neutro' },
}

const MENSAJE: Record<string, Estado> = {
  encolado: { label: 'En cola', tono: 'neutro' },
  enviado: { label: 'Enviado', tono: 'info' },
  entregado: { label: 'Entregado', tono: 'info' },
  leido: { label: 'Leído', tono: 'ok' },
  fallido: { label: 'Fallido', tono: 'peligro' },
  // Unidad 8d-3 (IP-14): sin el número o sin el correo configurado no sale; antes quedaba «Enviado».
  sin_configurar: { label: 'Sin enviar', tono: 'alerta' },
  recibido: { label: 'Recibido', tono: 'info' },
  omitido: { label: 'Omitido', tono: 'neutro' },
}

export const ESTADOS = {
  evento_pasarela: EVENTO_PASARELA,
  prompt: PROMPT,
  consulta_ia: CONSULTA_IA,
  afiliacion: AFILIACION,
  servicio: SERVICIO,
  cuota: CUOTA,
  pago: PAGO,
  tarea: TAREA,
  prioridad: PRIORIDAD,
  preventivo: PREVENTIVO,
  ruta: RUTA,
  historia: HISTORIA,
  virtual: VIRTUAL,
  campana: CAMPANA,
  etapa: ETAPA,
  remision: REMISION,
  pendiente: PENDIENTE,
  mensaje: MENSAJE,
} as const

export type Dominio = keyof typeof ESTADOS

/**
 * El estado que se muestra de una cuota. La API no guarda «vencida»: una cuota pendiente o con
 * abono parcial está vencida si ya tiene días de mora, y así debe verse.
 */
export function estadoCuota(cuota: { estado: string; dias_mora: number }): string {
  const abierta = cuota.estado === 'pendiente' || cuota.estado === 'parcial'
  return abierta && cuota.dias_mora > 0 ? 'vencida' : cuota.estado
}

/** Estado desconocido: se muestra tal cual, en tono neutro, en vez de romper la pantalla. */
export function estado(dominio: Dominio, valor: string): Estado {
  return ESTADOS[dominio][valor] ?? { label: valor.replaceAll('_', ' '), tono: 'neutro' }
}
