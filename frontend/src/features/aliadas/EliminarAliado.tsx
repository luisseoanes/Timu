import { useId } from 'react'

import { Consulta } from '@/components/Consulta'
import { Modal } from '@/components/Modal'
import { mensajeError } from '@/lib/errores'
import type { AntesDeEliminar, ClinicaRead } from '@/types'

import { useActualizarClinica, useAntesDeEliminar, useEliminarAliado } from './api'

/** «2 remisiones por usar y 1 por reportar», o nada si no le queda ninguna abierta. */
function abiertas({ por_usar, por_reportar }: AntesDeEliminar): string | null {
  const partes = [por_usar > 0 && `${por_usar} por usar`, por_reportar > 0 && `${por_reportar} por reportar`].filter((p) => p !== false)
  // El nombre va una sola vez, tras el primer número.
  return partes.length ? partes.join(' y ').replace(/^(\d+)/, (n) => `${n} ${n === '1' ? 'remisión' : 'remisiones'}`) : null
}

/** Eliminar un aliado es definitivo (docs/portada-publica.md): antes dice qué pasa, y si le quedan
 * remisiones abiertas, cuántas son y quién las cierra, porque quien elimina no las ve. */
export function EliminarAliado({ aliado, onCerrar, onEliminado }: { aliado: ClinicaRead; onCerrar: () => void; onEliminado: () => void }) {
  const id = useId()
  const antes = useAntesDeEliminar(aliado.id)
  const eliminar = useEliminarAliado(aliado.id, onEliminado)
  const desactivar = useActualizarClinica()
  // Si la última respuesta falló no se ofrece nada, aunque haya una anterior.
  const sabe = antes.isSuccess
  const impiden = sabe ? abiertas(antes.data) : null
  const error = sabe ? (desactivar.error ?? (impiden ? null : eliminar.error)) : null
  // Cerrarla a mitad parecería que se conservó.
  const cerrar = () => !eliminar.isPending && onCerrar()

  return (
    <Modal
      abierto
      onCambio={(v) => !v && cerrar()}
      titulo={`Eliminar ${aliado.nombre}`}
      pie={
        <>
          <button className="btn btn-secundario" type="button" disabled={eliminar.isPending} onClick={cerrar}>
            {sabe && !impiden ? 'Conservarlo' : 'Cerrar'}
          </button>
          {sabe && !impiden && (
            // Sin `disabled`: perdería el foco, y si falla hay que repetirlo desde aquí.
            <button
              className="btn btn-peligro"
              type="button"
              aria-disabled={eliminar.isPending || undefined}
              aria-describedby={`${id}-que-pasa`}
              onClick={() => !eliminar.isPending && eliminar.mutate()}
            >
              {eliminar.isPending ? 'Eliminando…' : 'Eliminar aliado'}
            </button>
          )}
          {impiden && aliado.activa && (
            <button
              className="btn btn-secundario"
              type="button"
              disabled={desactivar.isPending}
              onClick={() => desactivar.mutate({ id: aliado.id, activa: false }, { onSuccess: onCerrar })}
            >
              {desactivar.isPending ? 'Desactivando…' : 'Desactivar'}
            </button>
          )}
        </>
      }
    >
      <div className="pila aliado-eliminar">
        {/* Llega después de abrirse, y puede cambiar al intentarlo: se anuncia. */}
        <div className="pila aliado-eliminar" aria-live="polite" id={`${id}-que-pasa`}>
          <Consulta consulta={antes} cargando="Mirando si le quedan remisiones…" error="No fue posible saber si se puede eliminar.">
            {(d) =>
              impiden ? (
                <>
                  <p>
                    <strong>No se puede eliminar todavía.</strong> Tiene {impiden}.
                  </p>
                  <p>
                    {d.por_usar + d.por_reportar === 1
                      ? `Atención al Afiliado puede anularla. Si no, se cierra cuando la clínica reporta la atención, o sola ${d.dias_para_reportar} días después de vencer.`
                      : `Atención al Afiliado puede anularlas. Si no, se cierran cuando la clínica reporta la atención, o solas ${d.dias_para_reportar} días después de vencer.`}
                  </p>
                  {aliado.activa && <p>Si lo desactivas, mientras tanto no recibe remisiones nuevas.</p>}
                </>
              ) : (
                <>
                  <p>
                    {aliado.activa && aliado.en_portada ? 'Sale de todas las listas y de la portada.' : 'Sale de todas las listas.'}{' '}
                    Sus remisiones y su liquidación se conservan. <strong>No se puede deshacer.</strong>
                  </p>
                  {d.usuarios > 0 && <p>{d.usuarios === 1 ? '1 persona deja de poder entrar.' : `${d.usuarios} personas dejan de poder entrar.`}</p>}
                  {aliado.activa && <p>Si es por un tiempo, desactívalo, y lo puedes volver a activar.</p>}
                </>
              )
            }
          </Consulta>
        </div>
        {error && (
          <p className="error" role="alert">
            {mensajeError(error, desactivar.error ? 'No fue posible desactivarlo. Intenta de nuevo.' : 'No fue posible eliminarlo. Intenta de nuevo.')}
          </p>
        )}
      </div>
    </Modal>
  )
}
