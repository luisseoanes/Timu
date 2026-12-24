import { isAxiosError } from 'axios'

/**
 * Mensaje para mostrar cuando una petición falla. El backend responde siempre con el
 * mismo formato (`detail`, `codigo`, `request_id`); su `detail` ya está escrito para
 * quien usa el sistema. Si no hay respuesta, se dice qué pasó y qué hacer.
 */
export function mensajeError(error: unknown, porDefecto = 'No fue posible completar la acción. Intenta de nuevo.'): string {
  if (isAxiosError(error)) {
    if (!error.response) return 'No hay conexión con el servidor. Revisa tu red e intenta de nuevo.'
    const cuerpo = error.response.data as { detail?: unknown; errores?: { mensaje: string }[] } | undefined
    // Varios van como frases: los mensajes no llevan punto.
    if (cuerpo?.errores?.length) return cuerpo.errores.map((e) => e.mensaje.replace(/\.$/, '')).join('. ')
    if (typeof cuerpo?.detail === 'string') return cuerpo.detail
    if (error.response.status === 403) return 'Tu perfil no tiene permiso para esta acción.'
  }
  return porDefecto
}

/** Los campos que la API no aceptó (422), con su ruta sin el `body.` (`telefonos.1.numero`), para marcarlos. */
export function camposConError(error: unknown): { campo: string; mensaje: string }[] {
  if (!isAxiosError(error)) return []
  const cuerpo = error.response?.data as { errores?: { campo: string; mensaje: string }[] } | undefined
  return (cuerpo?.errores ?? []).map((e) => ({ campo: e.campo.replace(/^body\./, ''), mensaje: e.mensaje }))
}

/** El `codigo` de la respuesta (`nit_repetido`): qué pasó, para el programa y no para quien lee. */
export function codigoError(error: unknown): string | null {
  return isAxiosError(error) ? ((error.response?.data as { codigo?: string } | undefined)?.codigo ?? null) : null
}

/**
 * Un fallo que se arregla solo esperando: sin respuesta (red caída o servidor reiniciando),
 * 408, 429 (límite de peticiones) o 5xx. No dice nada de la sesión ni de los datos, así que
 * se reintenta o se avisa; un 4xx distinto es una respuesta firme del servidor.
 */
export function esErrorPasajero(error: unknown): boolean {
  if (!isAxiosError(error)) return false
  const estado = error.response?.status
  return estado === undefined || estado === 408 || estado === 429 || estado >= 500
}

/** Un 409: lo que se quería cambiar cambió antes (otra persona, otra pestaña). Reenviar daría lo mismo. */
export function esConflicto(error: unknown): boolean {
  return isAxiosError(error) && error.response?.status === 409
}
