import type { ReactNode } from 'react'

import { esErrorPasajero, mensajeError } from '@/lib/errores'
import { fechaEnPalabras } from '@/lib/formato'

/**
 * Lo que el plan dice del día de la cita, con el texto que escribe la API: lo que queda, qué cupo gasta o por
 * qué no (unidad 13). Va bajo el día y cambia con él; si es otro día el que sí se puede, lleva a él.
 */
export function AvisoDelPlan({
  tono,
  texto,
  dia,
  desde,
  onDesde,
  children,
}: {
  tono: 'ok' | 'info' | 'alerta' | 'error'
  texto: string
  /** El día puesto: el de la vuelta de la cobertura puede ser ese mismo, desde una hora. */
  dia?: string
  desde?: string | null
  onDesde?: (dia: string) => void
  children?: ReactNode
}) {
  const lleva = desde && onDesde && desde !== dia
  return (
    <div className={`ancho aviso-${tono}${lleva || children ? ' aviso-con-accion' : ''}`} role="status">
      <p>{texto}</p>
      {(lleva || children) && (
        <div className="aviso-acciones">
          {lleva && (
            <button className="btn btn-secundario" type="button" onClick={() => onDesde(desde)}>
              Ir al {fechaEnPalabras(desde)}
            </button>
          )}
          {children}
        </div>
      )}
    </div>
  )
}

/** Sin la respuesta del plan no se sabe si se puede: se dice en su sitio, y quien agenda reintenta. El botón
 * desaparece al hacerlo, así que quien la usa lleva el foco a otro campo (WCAG 2.4.3). */
export function PlanSinRespuesta({ error, onReintentar }: { error: unknown; onReintentar: () => void }) {
  return (
    <div className="ancho pila">
      <p className="error" role="alert">
        {mensajeError(error, 'No fue posible consultar el plan.')}
      </p>
      {/* Ante un rechazo firme, repetir da lo mismo: el mensaje dice por qué. */}
      {esErrorPasajero(error) && (
        <div>
          <button className="btn btn-secundario" type="button" onClick={onReintentar}>
            Reintentar
          </button>
        </div>
      )}
    </div>
  )
}
