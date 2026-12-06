import { Icono } from '@/components/Icono'

import { useAtencionEnCasa } from './registro'

/** Cómo es la atención en casa en la ciudad elegida (6.5, unidad 70): bajo el selector de ciudad del
 * registro, la portada y la página del plan, la misma frase en los tres (composición elegida por el
 * usuario el 2026-12-06). El texto lo da el backend; donde se va a domicilio no dice nada. */
export function AvisoMunicipio({ ciudad }: { ciudad: string }) {
  const atencion = useAtencionEnCasa()
  const texto = atencion.data?.find((a) => a.ciudad === ciudad)?.texto
  if (!texto) return null
  return (
    <p className="aviso-alerta" role="status">
      <Icono nombre="info" size={16} /> <span>{texto}</span>
    </p>
  )
}
