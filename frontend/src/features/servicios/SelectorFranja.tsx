import type { ReactNode, Ref } from 'react'

import { mensajeError } from '@/lib/errores'
import { hora, hoyISO } from '@/lib/formato'

import { useDisponibilidad } from './api'

/**
 * El día y una franja con cupo en la agenda de la ciudad: al agendar un servicio y al programar
 * una solicitud o lo autorizado (unidad 8b), y al reprogramar. Sin ciudad o sin tipo, pide elegirlos
 * antes. Lo que dice el plan de ese día va entre el día y las franjas (`aviso`), que no salen si ese día no
 * se puede (`sinFranjas`, unidad 13).
 */
export function SelectorFranja({
  ciudad,
  tipo,
  dia,
  onDia,
  inicio,
  onInicio,
  aviso,
  sinFranjas = false,
  campoDia,
}: {
  ciudad: string | null
  tipo: string
  dia: string
  onDia: (dia: string) => void
  inicio: string
  onInicio: (inicio: string) => void
  aviso?: ReactNode
  sinFranjas?: boolean
  /** Para llevar el foco al día cuando desaparece el botón que lo cambió (WCAG 2.4.3). */
  campoDia?: Ref<HTMLInputElement>
}) {
  const cupos = useDisponibilidad(ciudad && tipo ? { fecha: dia, ciudad, tipo_codigo: tipo } : null)

  return (
    <>
      <label className="campo">
        <span>Día</span>
        <input
          ref={campoDia}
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

      {aviso}

      {!sinFranjas && (
        <fieldset className="ancho">
          <legend className="subtitulo">Franja</legend>
          {!ciudad || !tipo ? (
            <p className="apagado">Elige la familia y el tipo para ver los cupos.</p>
          ) : !dia ? (
            <p className="apagado">Elige el día para ver los cupos.</p>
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
      )}
    </>
  )
}
