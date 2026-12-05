import { useState } from 'react'

import { Distintivo } from '@/components/Distintivo'
import { Modal } from '@/components/Modal'
import { useAuth } from '@/features/auth'
import { RegistrarPagoModal, useEstadoCuenta } from '@/features/cartera'
import { mensajeError } from '@/lib/errores'
import { estadoCuota } from '@/lib/estados'
import { fecha, moneda } from '@/lib/formato'
import { puede } from '@/lib/permisos'
import type { FamiliaRead, PagoRead } from '@/types'

import { AfiliarModal } from './AfiliarModal'
import { usePagosPorDevolver, useRegistrarDevolucion } from './api'

/** Estado de cuenta de la familia y registro de pagos recibidos fuera de la pasarela. */
export function CarteraFamilia({ familia }: { familia: FamiliaRead }) {
  const { usuario } = useAuth()
  const cuenta = useEstadoCuenta(familia.id)
  const [pagando, setPagando] = useState(false)
  const [afiliando, setAfiliando] = useState(false)

  if (cuenta.isPending) return <p className="apagado">Cargando estado de cuenta…</p>
  if (cuenta.isError) {
    return (
      <p className="error" role="alert">
        No fue posible cargar el estado de cuenta. {mensajeError(cuenta.error, 'Intenta de nuevo en un momento.')}
      </p>
    )
  }
  if (cuenta.data === null) {
    return (
      <section className="tarjeta pila">
        <p className="apagado">
          {familia.por_aprobar_desde
            ? 'Su afiliación en línea espera la aprobación de Comercial: el contrato se crea al aprobarla.'
            : 'Esta familia aún no tiene contrato: no hay cuotas ni pagos.'}
        </p>
        {puede(usuario, 'cartera') && <PagosPorDevolver familiaId={familia.id} />}
        {puede(usuario, 'afiliar') && !familia.por_aprobar_desde && (
          <button className="btn btn-suave" type="button" style={{ marginTop: 'var(--e3)' }} onClick={() => setAfiliando(true)}>
            Afiliar a un plan
          </button>
        )}
        <AfiliarModal familia={familia} abierto={afiliando} onCerrar={() => setAfiliando(false)} />
      </section>
    )
  }

  const c = cuenta.data
  const abiertas = c.cuotas.filter((q) => q.estado !== 'pagada' && q.estado !== 'anulada')

  return (
    <div className="pila">
      <section className="tarjeta">
        <div className="tarjeta-cabeza">
          <h3>
            Contrato {c.contrato.numero} · pago {c.contrato.periodicidad}
          </h3>
          {puede(usuario, 'cartera') && (
            <button className="btn btn-suave" type="button" onClick={() => setPagando(true)}>
              Registrar pago
            </button>
          )}
        </div>
        <dl className="ficha">
          <div><dt>Valor de cada cuota</dt><dd className="numero">{moneda(c.contrato.valor_periodo)}</dd></div>
          <div><dt>Valor mensual de los peludos</dt><dd className="numero">{moneda(c.contrato.valor_mensual)}</dd></div>
          <div><dt>Saldo pendiente</dt><dd className="numero">{moneda(c.saldo_pendiente)}</dd></div>
          <div><dt>Saldo vencido</dt><dd className="numero">{moneda(c.saldo_vencido)}</dd></div>
          <div><dt>Días de mora</dt><dd className="numero">{c.dias_mora}</dd></div>
          <div><dt>Saldo a favor</dt><dd className="numero">{moneda(c.saldo_a_favor)}</dd></div>
          <div>
            <dt>Próximo cobro</dt>
            <dd className="numero">
              {c.proximo_cobro ? `${moneda(c.proximo_cobro.valor)} el ${fecha(c.proximo_cobro.fecha)}` : '—'}
            </dd>
          </div>
          <div><dt>Renovación</dt><dd className="numero">{fecha(c.contrato.fecha_renovacion)}</dd></div>
        </dl>
      </section>

      <section className="tarjeta">
        <div className="tarjeta-cabeza">
          <h3>Peludos afiliados</h3>
        </div>
        {c.mascotas.length === 0 ? (
          <p className="apagado">El contrato no tiene peludos vigentes.</p>
        ) : (
          <div className="scroll-x">
            <table className="tabla tabla-apilable" aria-label="Peludos afiliados">
              <thead>
                <tr>
                  <th>Peludo</th>
                  <th>Plan</th>
                  <th>Al mes</th>
                </tr>
              </thead>
              <tbody>
                {c.mascotas.map((m) => (
                  <tr key={m.mascota_id}>
                    <td data-etiqueta="Peludo" className="principal">{m.nombre}</td>
                    <td data-etiqueta="Plan">{m.plan_nombre}</td>
                    <td data-etiqueta="Al mes" className="numero">{moneda(m.valor_mensual)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="tarjeta">
        <div className="tarjeta-cabeza">
          <h3>Cuotas</h3>
        </div>
        {c.cuotas.length === 0 ? (
          <p className="apagado">El contrato todavía no ha generado cuotas.</p>
        ) : (
          <div className="scroll-x">
            <table className="tabla tabla-apilable">
              <thead>
                <tr>
                  <th>Periodo</th>
                  <th>Vence</th>
                  <th>Valor</th>
                  <th>Pagado</th>
                  <th>Estado</th>
                </tr>
              </thead>
              <tbody>
                {c.cuotas.map((q) => (
                  <tr key={q.id}>
                    <td data-etiqueta="Periodo" className="principal">{q.descripcion ?? q.periodo}</td>
                    <td data-etiqueta="Vence" className="numero">{fecha(q.fecha_vencimiento)}</td>
                    <td data-etiqueta="Valor" className="numero">{moneda(q.valor)}</td>
                    <td data-etiqueta="Pagado" className="numero">{moneda(q.valor_pagado)}</td>
                    <td data-etiqueta="Estado">
                      <Distintivo dominio="cuota" valor={estadoCuota(q)} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="tarjeta">
        <div className="tarjeta-cabeza">
          <h3>Pagos</h3>
        </div>
        {c.pagos.length === 0 ? (
          <p className="apagado">No hay pagos registrados.</p>
        ) : (
          <div className="scroll-x">
            <table className="tabla tabla-apilable">
              <thead>
                <tr>
                  <th>Fecha</th>
                  <th>Valor</th>
                  <th>Medio</th>
                  <th>Referencia</th>
                  <th>Estado</th>
                </tr>
              </thead>
              <tbody>
                {c.pagos.map((p) => (
                  <tr key={p.id}>
                    <td data-etiqueta="Fecha" className="numero">{fecha(p.fecha_pago?.slice(0, 10))}</td>
                    <td data-etiqueta="Valor" className="numero">{moneda(p.valor)}</td>
                    <td data-etiqueta="Medio">{p.medio ?? p.proveedor}</td>
                    <td data-etiqueta="Referencia" className="numero">{p.referencia_externa}</td>
                    <td data-etiqueta="Estado">
                      <Distintivo dominio="pago" valor={p.estado} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <RegistrarPagoModal
        familiaId={familia.id}
        cuotas={abiertas}
        abierto={pagando}
        onCerrar={() => setPagando(false)}
      />
    </div>
  )
}

/** Unidad 66: lo que pagó la familia y no quedó en un contrato (una afiliación rechazada). Lo devuelve
 * una persona por fuera de la plataforma y lo registra aquí, lo que cierra su tarea. */
function PagosPorDevolver({ familiaId }: { familiaId: string }) {
  const pagos = usePagosPorDevolver(familiaId, true)
  const [devolviendo, setDevolviendo] = useState<PagoRead | null>(null)
  if (!pagos.data?.length) return null
  return (
    <div className="aviso pila" role="region" aria-label="Pagos por devolver">
      {pagos.data.map((p) => (
        <div key={p.id} className="pago-por-devolver">
          <span>
            Pago por devolver: <span className="numero">{moneda(p.valor)}</span>, referencia <span className="numero">{p.referencia_externa}</span>.
          </span>
          <button className="btn btn-suave" type="button" onClick={() => setDevolviendo(p)}>
            Registrar la devolución
          </button>
        </div>
      ))}
      <DevolucionModal pago={devolviendo} onCerrar={() => setDevolviendo(null)} />
    </div>
  )
}

function DevolucionModal({ pago, onCerrar }: { pago: PagoRead | null; onCerrar: () => void }) {
  const devolucion = useRegistrarDevolucion()

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!pago) return
    const nota = String(new FormData(e.currentTarget).get('nota') ?? '').trim()
    devolucion.mutate({ pagoId: pago.id, nota }, { onSuccess: onCerrar })
  }

  return (
    <Modal
      abierto={pago !== null}
      onCambio={(v) => {
        if (!v) {
          devolucion.reset()
          onCerrar()
        }
      }}
      titulo="Registrar la devolución"
      descripcion={pago ? `Devolviste ${moneda(pago.valor)} (referencia ${pago.referencia_externa}). Di cómo, para que quede en el pago.` : undefined}
      pie={
        <button className="btn btn-primario" type="submit" form="devolucion-pago" disabled={devolucion.isPending}>
          {devolucion.isPending ? 'Guardando…' : 'Registrar la devolución'}
        </button>
      }
    >
      <form id="devolucion-pago" className="formulario" onSubmit={guardar}>
        <label className="campo ancho">
          <span>Cómo se devolvió</span>
          <input className="input" name="nota" required maxLength={300} placeholder="Transferencia, reverso en la pasarela…" />
        </label>
        {devolucion.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(devolucion.error, 'No fue posible registrar la devolución.')}
          </p>
        )}
      </form>
    </Modal>
  )
}
