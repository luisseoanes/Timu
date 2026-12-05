import { useId } from 'react'

import { ConWhatsApp } from './Contacto'
import { DUDAS, type SinActivar } from './sinActivar'

/** El aviso de la afiliación en revisión en una página del portal (unidad 66), con lo propio de la
 * página (`detalle`: «Podrás agendar cuando…»). */
export function AvisoSinActivar({ sinActivar, detalle }: { sinActivar: SinActivar; detalle: string }) {
  const id = useId()
  return (
    <section className="portal-aviso portal-aviso-info portal-aviso-afiliacion" aria-labelledby={id}>
      <h2 id={id} className="portal-aviso-afiliacion-titulo">
        {sinActivar.titulo}
      </h2>
      <p>
        <ConWhatsApp texto={`${detalle} ${DUDAS}`} />
      </p>
    </section>
  )
}
