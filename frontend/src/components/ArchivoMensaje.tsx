import { Icono } from './Icono'

/**
 * La foto, el audio, el video o el PDF de un mensaje de WhatsApp (unidad 63e), en línea: se atiende
 * sin salir de la conversación (decidido con el usuario el 2026-12-05). La URL es firmada y caduca:
 * la da la API con cada lectura. Con tipo y sin URL, el archivo se borró (anonimización o retención).
 */
export function ArchivoMensaje({ tipo, url }: { tipo: string | null | undefined; url: string | null | undefined }) {
  if (!tipo) return null
  if (!url) return <span className="archivo-mensaje-borrado">Archivo borrado</span>
  if (tipo.startsWith('image/')) {
    return (
      <a className="archivo-mensaje" href={url} target="_blank" rel="noreferrer">
        <img className="archivo-mensaje-foto" src={url} alt="Foto del mensaje" loading="lazy" />
      </a>
    )
  }
  if (tipo.startsWith('audio/')) {
    return <audio className="archivo-mensaje archivo-mensaje-audio" src={url} controls preload="metadata" aria-label="Audio del mensaje" />
  }
  if (tipo.startsWith('video/')) {
    return <video className="archivo-mensaje archivo-mensaje-video" src={url} controls preload="none" aria-label="Video del mensaje" />
  }
  return (
    <a className="archivo-mensaje archivo-mensaje-enlace" href={url} target="_blank" rel="noreferrer">
      <Icono nombre="descargar" size={16} /> Abrir el PDF
    </a>
  )
}
