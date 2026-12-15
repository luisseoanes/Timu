import { mensajeError } from '@/lib/errores'
import { hora, hoyISO } from '@/lib/formato'

import { useDisponibilidad } from './api'

/**
 * El día y una franja con cupo en la agenda de la ciudad: al agendar un servicio y al programar
 * una solicitud o lo autorizado (unidad 8b). Sin ciudad o sin tipo, pide elegirlos antes.
 */
export function SelectorFranja({
  ciudad,
  tipo,
  dia,
  onDia,
  inicio,
  onInicio,
}: {
  ciudad: string | null
  tipo: string
  dia: string
  onDia: (dia: string) => void
  inicio: string
  onInicio: (inicio: string) => void
}) {
  const cupos = useDisponibilidad(ciudad && tipo ? { fecha: dia, ciudad, tipo_codigo: tipo } : null)

  return (
    <>
      <label className="campo">
        <span>Día</span>
        <input
          className="input"
          type="date"
          min={hoyISO()}
          value={dia}
          onChange={(e) => {
            onDia(e.target.value)
            onInicio('')
          }}
          required
        />
      </label>

      <fieldset className="ancho">
        <legend className="subtitulo">Franja</legend>
        {!ciudad || !tipo ? (
          <p className="apagado">Elige la familia y el tipo para ver los cupos.</p>
        ) : cupos.isPending ? (
          <p className="apagado">Buscando cupos…</p>
        ) : cupos.isError ? (
          <p className="error" role="alert">
            {mensajeError(cupos.error, 'No fue posible consultar la agenda.')}
          </p>
        ) : cupos.data.length === 0 ? (
          <p className="apagado">No hay franjas en {ciudad} ese día. Prueba otra fecha.</p>
        ) : (
          <div className="cupos">
            {cupos.data.map((c) => (
              <button
                key={c.inicio}
                type="button"
                className="cupo"
                aria-pressed={inicio === c.inicio}
                disabled={c.disponibles === 0}
                onClick={() => onInicio(c.inicio)}
                title={`${c.disponibles} cupos`}
              >
                {hora(c.inicio)} – {hora(c.fin)}
              </button>
            ))}
          </div>
        )}
      </fieldset>
    </>
  )
}
