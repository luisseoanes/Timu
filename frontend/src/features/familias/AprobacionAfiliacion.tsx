import { useState } from 'react'

import { Modal } from '@/components/Modal'
import { useAuth } from '@/features/auth'
import { usePlanes } from '@/features/catalogos'
import { mensajeError } from '@/lib/errores'
import { diaISO, fecha, moneda } from '@/lib/formato'
import { puede } from '@/lib/permisos'
import type { FamiliaRead, SolicitudAfiliacionRead } from '@/types'

import { useAprobarAfiliacion, useRechazarAfiliacion, useSolicitudPorAprobar } from './api'

/**
 * Respuesta 52 de TIMU (unidad 66): cada afiliación en línea la aprueba Comercial antes de activarla.
 * El recuadro va en la ficha, debajo de la cabecera, donde Comercial revisa los datos (decidido con el
 * usuario el 2026-12-05). Quien no aprueba ve solo que está por aprobar.
 */
export function AprobacionAfiliacion({ familia }: { familia: FamiliaRead }) {
  const { usuario } = useAuth()
  const aprueba = puede(usuario, 'afiliar')
  const solicitud = useSolicitudPorAprobar(familia.id, aprueba && Boolean(familia.por_aprobar_desde))
  if (!familia.por_aprobar_desde) return null
  const desde = fecha(diaISO(familia.por_aprobar_desde))
  return (
    <section className="aviso aprobacion-afiliacion" aria-labelledby="aprobacion-titulo">
      <h3 id="aprobacion-titulo" className="aprobacion-afiliacion-titulo">
        Afiliación en línea por aprobar
      </h3>
      {!aprueba ? (
        <p>Llegó el {desde}, pagada y con el formulario lleno. La aprueba Comercial.</p>
      ) : solicitud.isPending ? (
        <p>Cargando la afiliación…</p>
      ) : solicitud.isError || !solicitud.data ? (
        <p className="error">No fue posible cargar la afiliación por aprobar.</p>
      ) : (
        <PorAprobar solicitud={solicitud.data} />
      )}
    </section>
  )
}

function PorAprobar({ solicitud: s }: { solicitud: SolicitudAfiliacionRead }) {
  const planes = usePlanes()
  const aprobar = useAprobarAfiliacion()
  const [rechazando, setRechazando] = useState(false)
  const nombrePlan = (id: string) => planes.data?.find((p) => p.id === id)?.nombre ?? 'su plan'
  return (
    <>
      <ul className="aprobacion-afiliacion-peludos">
        {s.peludos.map((p) => (
          <li key={`${p.nombre}-${p.plan_id}`}>
            <b>{p.nombre}</b> · {nombrePlan(p.plan_id)}
          </li>
        ))}
      </ul>
      <p>
        Pagó <span className="numero">{moneda(s.valor_inicial)}</span> el {fecha(diaISO(s.created_at))} · referencia{' '}
        <span className="numero">{s.referencia_pago}</span>. La cobertura empieza el día en que se aprueba.
      </p>
      {aprobar.isError && (
        <p className="error" role="alert">
          {mensajeError(aprobar.error, 'No fue posible aprobar la afiliación.')}
        </p>
      )}
      <div className="acciones aprobacion-afiliacion-acciones">
        <button className="btn btn-secundario" type="button" onClick={() => setRechazando(true)}>
          Rechazar…
        </button>
        <button className="btn btn-primario" type="button" disabled={aprobar.isPending} onClick={() => aprobar.mutate(s.id)}>
          {aprobar.isPending ? 'Aprobando…' : 'Aprobar'}
        </button>
      </div>
      <RechazoModal solicitudId={s.id} abierto={rechazando} onCerrar={() => setRechazando(false)} />
    </>
  )
}

function RechazoModal({ solicitudId, abierto, onCerrar }: { solicitudId: string; abierto: boolean; onCerrar: () => void }) {
  const rechazo = useRechazarAfiliacion()

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const motivo = String(new FormData(e.currentTarget).get('motivo') ?? '').trim()
    rechazo.mutate({ solicitudId, motivo }, { onSuccess: onCerrar })
  }

  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => {
        if (!v) {
          rechazo.reset()
          onCerrar()
        }
      }}
      titulo="Rechazar la afiliación"
      descripcion="La ficha se da de baja sin activarse. Si su mensaje está aprobado en Meta, la familia recibe el motivo por WhatsApp, y cartera recibe la tarea de devolverle el pago."
      pie={
        <button className="btn btn-peligro" type="submit" form="rechazo-afiliacion" disabled={rechazo.isPending}>
          {rechazo.isPending ? 'Rechazando…' : 'Rechazar la afiliación'}
        </button>
      }
    >
      <form id="rechazo-afiliacion" className="formulario" onSubmit={guardar}>
        <label className="campo ancho">
          <span>Motivo del rechazo</span>
          <textarea className="input" name="motivo" rows={3} required maxLength={500} />
        </label>
        {rechazo.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(rechazo.error, 'No fue posible rechazar la afiliación.')}
          </p>
        )}
      </form>
    </Modal>
  )
}
