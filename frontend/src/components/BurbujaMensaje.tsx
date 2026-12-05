import type { MensajeRead } from '@/types'

import { esAnotacionDeArchivo } from '@/lib/archivos'
import { diaISO, fechaCompacta, fechaHora, hora } from '@/lib/formato'

import { ArchivoMensaje } from './ArchivoMensaje'

/**
 * Un mensaje de una conversación de WhatsApp: lo que escribió la persona a la izquierda, lo que le
 * escribimos a la derecha (`.comercial-mensaje`). Va dentro de una lista `.comercial-mensajes`.
 * `destacado` marca el mensaje desde el que se abrió la conversación.
 */
export function BurbujaMensaje({
  mensaje: m,
  nombrePlantilla = (codigo) => codigo,
  destacado = false,
}: {
  mensaje: MensajeRead
  nombrePlantilla?: (codigo: string) => string
  destacado?: boolean
}) {
  const entrante = m.direccion === 'entrante'
  // Con el archivo a la vista (o borrado), el «[image]» que lo anotaba sobra; el pie de foto, no.
  const soloAnotacion = !!m.archivo_tipo && esAnotacionDeArchivo(m.contenido)
  return (
    <li className="comercial-mensaje" data-direccion={m.direccion} data-destacado={destacado || undefined} aria-current={destacado || undefined}>
      <span className="sr-only">{entrante ? 'Escribió:' : 'Le escribimos:'}</span>
      <ArchivoMensaje tipo={m.archivo_tipo} url={m.archivo_url} />
      {!soloAnotacion && <p>{m.contenido ?? (m.plantilla ? `Plantilla «${nombrePlantilla(m.plantilla)}»` : '—')}</p>}
      {entrante && m.error && <p className="comercial-mensaje-error">{m.error}</p>}
      <span className="comercial-mensaje-hora numero" title={fechaHora(m.created_at)}>
        {fechaCompacta(diaISO(m.created_at))} · {hora(m.created_at)}
        {m.estado === 'fallido' && ' · no se envió'}
      </span>
    </li>
  )
}
