import { useId } from 'react'

import { ConWhatsApp } from './Contacto'
import { DUDAS, type SinActivar } from './sinActivar'

/** El aviso de la afiliación sin activar en una página del portal (unidad 66): en revisión, lo propio
 * de la página (`detalle`: «Podrás agendar cuando…»); rechazada, el motivo. */
export function AvisoSinActivar({ sinActivar, detalle }: { sinActivar: SinActivar; detalle: string }) {
  const id = useId()
  const texto = sinActivar.estado === 'revision' ? detalle : sinActivar.texto
  return (
    <section className={`portal-aviso portal-aviso-${sinActivar.estado === 'revision' ? 'info' : 'alerta'} portal-aviso-afiliacion`} aria-labelledby={id}>
      <h2 id={id} className="portal-aviso-afiliacion-titulo">
        {sinActivar.titulo}
      </h2>
      <p>
        <ConWhatsApp texto={`${texto} ${DUDAS}`} />
      </p>
    </section>
  )
}
