import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { obligacion } from '@/test/obligacion'
import type { MensajeRead } from '@/types'

import { ArchivoMensaje } from './ArchivoMensaje'
import { BurbujaMensaje } from './BurbujaMensaje'

const URL = 'https://almacenamiento.test/whatsapp/2026/12/a.bin?firma=prueba'

const MENSAJE: MensajeRead = {
  id: 'm1',
  familia_id: null,
  canal: 'whatsapp',
  direccion: 'entrante',
  destino: '+573001112233',
  plantilla: null,
  contenido: '[image]',
  estado: 'recibido',
  intentos: 0,
  error: null,
  masivo: false,
  enviado_en: null,
  entregado_en: null,
  leido_en: null,
  created_at: '2026-12-04T15:32:00Z',
  archivo_tipo: 'image/jpeg',
  archivo_url: URL,
}

// Unidad 63e-2 (decidido con el usuario el 2026-12-05): el archivo se ve en línea, sin salir de la
// conversación. La foto en miniatura abre la original; el audio y el video, con su reproductor.
describe('El archivo de un mensaje de WhatsApp', () => {
  it('muestra la foto en miniatura, que abre la original en otra pestaña', obligacion('6.19-08', 'los archivos de la conversación'), () => {
    render(<ArchivoMensaje tipo="image/jpeg" url={URL} />)
    const foto = screen.getByRole('img', { name: 'Foto del mensaje' })
    expect(foto).toHaveAttribute('src', URL)
    expect(screen.getByRole('link', { name: /Foto del mensaje/ })).toHaveAttribute('href', URL)
    expect(screen.getByRole('link', { name: /Foto del mensaje/ })).toHaveAttribute('target', '_blank')
  })

  it('da el audio y el video con su reproductor, y el video no se carga hasta que se pide', () => {
    const { container, rerender } = render(<ArchivoMensaje tipo="audio/ogg" url={URL} />)
    const audio = container.querySelector('audio')!
    expect(audio).toHaveAttribute('src', URL)
    expect(audio).toHaveAttribute('controls')
    expect(audio).toHaveAttribute('aria-label', 'Audio del mensaje')
    rerender(<ArchivoMensaje tipo="video/mp4" url={URL} />)
    const video = container.querySelector('video')!
    expect(video).toHaveAttribute('preload', 'none')
    expect(video).toHaveAttribute('aria-label', 'Video del mensaje')
  })

  it('abre el PDF en otra pestaña', () => {
    render(<ArchivoMensaje tipo="application/pdf" url={URL} />)
    expect(screen.getByRole('link', { name: 'Abrir el PDF' })).toHaveAttribute('href', URL)
  })

  it('dice que se borró si tiene tipo y no URL, y no muestra nada sin archivo', () => {
    const { container, rerender } = render(<ArchivoMensaje tipo="image/jpeg" url={null} />)
    expect(screen.getByText('Archivo borrado')).toBeInTheDocument()
    rerender(<ArchivoMensaje tipo={null} url={null} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('en la burbuja va encima del texto, sin el «[image]» que lo anotaba', () => {
    const { rerender } = render(
      <ul>
        <BurbujaMensaje mensaje={MENSAJE} />
      </ul>,
    )
    expect(screen.getByRole('img', { name: 'Foto del mensaje' })).toBeInTheDocument()
    expect(screen.queryByText('[image]')).not.toBeInTheDocument()
    rerender(
      <ul>
        <BurbujaMensaje mensaje={{ ...MENSAJE, contenido: 'Mira cómo tiene la pata' }} />
      </ul>,
    )
    expect(screen.getByText('Mira cómo tiene la pata')).toBeInTheDocument()
  })

  it('en la burbuja dice por qué no se guardó el archivo', () => {
    render(
      <ul>
        <BurbujaMensaje mensaje={{ ...MENSAJE, archivo_tipo: null, archivo_url: null, error: 'El archivo no se guardó: 360dialog no respondió' }} />
      </ul>,
    )
    expect(screen.getByText('[image]')).toBeInTheDocument()
    expect(screen.getByText('El archivo no se guardó: 360dialog no respondió')).toBeInTheDocument()
  })
})
