import { Fragment } from 'react'

import { enlaceWhatsApp } from '@/lib/enlaces'
import { telefono } from '@/lib/formato'

import { useContactoTimu } from './api'

// R4-CIE-02: el portal decía «escríbenos por WhatsApp» en varias frases sin que ninguna fuera un
// enlace, y la urgencia mandaba a «la línea de emergencias» sin número. El número es el que guarda
// Configuración → Datos de TIMU.

/** «Escríbenos por WhatsApp» como enlace a TIMU; sin número guardado, el texto solo. */
export function EnlaceWhatsApp({ texto = 'Escríbenos por WhatsApp' }: { texto?: string }) {
  const numero = useContactoTimu().data?.whatsapp
  if (!numero) return <>{texto}</>
  return (
    <a href={enlaceWhatsApp(numero)} target="_blank" rel="noreferrer">
      {texto}
    </a>
  )
}

/** Una acción que abre el WhatsApp de TIMU con el mensaje ya escrito; sin número guardado, nada (quien
 * la usa dice antes, en palabras, que hay que escribir). */
export function BotonWhatsApp({ texto, mensaje, className }: { texto: string; mensaje: string; className: string }) {
  const numero = useContactoTimu().data?.whatsapp
  if (!numero) return null
  return (
    <a className={className} href={`${enlaceWhatsApp(numero)}?text=${encodeURIComponent(mensaje)}`} target="_blank" rel="noreferrer">
      {texto}
    </a>
  )
}

const CONTACTO = /([Ee]scríbenos por WhatsApp|pedirla por WhatsApp)/

/** Un texto (también los del backend) con cada «escríbenos por WhatsApp» convertido en enlace, y también
 * «pedirla por WhatsApp», el servicio particular en carencia (`COMO_PARTICULAR`, `portal/service.py`). */
export function ConWhatsApp({ texto }: { texto: string }) {
  return (
    <>
      {texto.split(CONTACTO).map((parte, i) => (
        <Fragment key={i}>{CONTACTO.test(parte) ? <EnlaceWhatsApp texto={parte} /> : parte}</Fragment>
      ))}
    </>
  )
}

/** Qué hacer ante una urgencia: llamar al teléfono de urgencias de Datos de TIMU o, sin él, escribirle.
 * No el primero de sus teléfonos: las urgencias las atiende el número de Comercial (respuesta 54). */
export function Urgencias() {
  const numero = useContactoTimu().data?.telefono_urgencias
  return (
    <p className="portal-aviso portal-urgencias">
      ¿Es una urgencia?{' '}
      {numero ? (
        <>
          Llámanos al <a href={`tel:${numero}`}>{telefono(numero)}</a>.
        </>
      ) : (
        <>
          <EnlaceWhatsApp />.
        </>
      )}
    </p>
  )
}
