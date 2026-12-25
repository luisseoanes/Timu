import { useState } from 'react'
import { Link } from 'react-router-dom'

import { Consulta } from '@/components/Consulta'
import { Insignia } from '@/components/Distintivo'
import { Icono } from '@/components/Icono'
import { Modal } from '@/components/Modal'
import { Pestanas } from '@/components/Pestanas'
import { useNombreTipoServicio } from '@/features/catalogos'
import { esConflicto, mensajeError } from '@/lib/errores'
import { diaISO, fechaCorta, fechaCortaConDia, hora, hoyISO, telefono } from '@/lib/formato'
import type { RemisionPortal, ServicioPortalRead } from '@/types'

import { AgendarModal, SelectorCupo } from './Agenda'
import { useAlReprogramarPortal, useCancelarPortal, useConfirmarPortal, useMiFamilia, useMiPlan, useMisServicios, useReprogramarPortal } from './api'
import { ConWhatsApp } from './Contacto'
import { estadoDe, estaCerrada, fechaQueVale, pasadas, proximas, puedeCambiar, puedeCancelar } from './citas'
import { AvisoSinActivar } from './AvisoAfiliacion'
import { motivoSinAgendar } from './plan'
import { afiliacionSinActivar } from './sinActivar'

/**
 * R3-POR-02 Las citas de la familia: las próximas con lo que se puede hacer con cada una y las
 * pasadas. Agendar es la acción verde de la vista, solo si el plan lo permite.
 */
export function PortalCitas() {
  const plan = useMiPlan()
  const sinActivar = afiliacionSinActivar(useMiFamilia().data)
  const sinAgendar = motivoSinAgendar(plan.data)
  const [agendando, setAgendando] = useState(false)

  return (
    <div className="pila">
      <header className="portal-cabecera">
        <h1>Tus citas</h1>
        {sinAgendar === null && (
          <button className="btn btn-primario" type="button" onClick={() => setAgendando(true)}>
            <Icono nombre="calendario" size={18} /> Agendar una cita
          </button>
        )}
      </header>
      {sinActivar ? (
        <AvisoSinActivar sinActivar={sinActivar} detalle="Podrás agendar cuando nuestro equipo apruebe tu afiliación." />
      ) : plan.data !== undefined && sinAgendar !== null && (
        <p className="portal-aviso">
          {sinAgendar} {plan.data?.estado === 'congelada' && <Link to="/portal/pagos">Ir a tus pagos</Link>}
        </p>
      )}
      <div className="portal-panel">
        <Pestanas
          etiqueta="Tus citas"
          pestanas={[
            { valor: 'proximas', titulo: 'Próximas', contenido: <Proximas /> },
            { valor: 'pasadas', titulo: 'Pasadas', contenido: <Pasadas /> },
          ]}
        />
      </div>
      <AgendarModal abierto={agendando} onCerrar={() => setAgendando(false)} />
    </div>
  )
}

const enfocar = (el: HTMLElement | null) => el?.focus()

function Proximas() {
  const citas = useMisServicios()
  const confirmar = useConfirmarPortal()
  const [reprogramando, setReprogramando] = useState<ServicioPortalRead | null>(null)
  const [cancelando, setCancelando] = useState<ServicioPortalRead | null>(null)
  // Otra acción se lleva la respuesta de «Confirmar cita»: con otra fecha, ya no está confirmada.
  const abrir = (ventana: () => void) => {
    confirmar.reset()
    ventana()
  }
  return (
    <>
      <Consulta
        consulta={citas}
        cargando="Cargando tus citas…"
        error="No pudimos cargar tus citas."
        vacio="No tienes citas próximas. Cuando agendes una, la verás aquí con su fecha y su franja."
        estaVacio={(d) => proximas(d).length === 0}
      >
        {(d) => (
          <ul className="citas" aria-label="Citas próximas">
            {proximas(d).map((s) => (
              <Cita key={s.id} cita={s}>
                {s.sin_cambios && (
                  <p className="cita-nota">
                    <ConWhatsApp texto={s.sin_cambios} />
                  </p>
                )}
                {(s.puede_confirmar || puedeCambiar(s) || puedeCancelar(s)) && (
                  <div className="cita-acciones">
                    {s.puede_confirmar && s.programado_para && (
                      <button
                        className="btn btn-suave"
                        type="button"
                        disabled={confirmar.isPending}
                        onClick={() => confirmar.mutate({ id: s.id, programado_para: s.programado_para! })}
                      >
                        Confirmar cita
                      </button>
                    )}
                    {puedeCambiar(s) && (
                      <button className="btn btn-secundario" type="button" onClick={() => abrir(() => setReprogramando(s))}>
                        Cambiar la fecha
                      </button>
                    )}
                    {puedeCancelar(s) && (
                      <button className="btn btn-plano btn-plano-peligro" type="button" onClick={() => abrir(() => setCancelando(s))}>
                        Cancelar
                      </button>
                    )}
                  </div>
                )}
                {/* El botón desaparece al confirmar: el foco pasa a la respuesta, que así se lee. */}
                {confirmar.variables?.id === s.id && confirmar.isSuccess && s.estado === 'confirmado' && (
                  <div className="cita-respuesta">
                    <p className="aviso-ok" role="status" tabIndex={-1} ref={enfocar}>
                      Listo. Tu cita quedó confirmada.
                    </p>
                  </div>
                )}
                {confirmar.variables?.id === s.id && confirmar.isError && (
                  <div className="cita-respuesta">
                    <p className="error" role="alert">
                      {mensajeError(confirmar.error, 'No pudimos confirmar tu cita. Inténtalo de nuevo en unos minutos.')}
                    </p>
                  </div>
                )}
              </Cita>
            ))}
          </ul>
        )}
      </Consulta>
      {reprogramando && <ReprogramarModal cita={reprogramando} onCerrar={() => setReprogramando(null)} />}
      <CancelarCitaModal cita={cancelando} onCerrar={() => setCancelando(null)} />
    </>
  )
}

function Pasadas() {
  const todas = useMisServicios(true)
  return (
    <Consulta
      consulta={todas}
      cargando="Cargando tus citas…"
      error="No pudimos cargar tus citas."
      vacio="Aún no tienes citas pasadas. Las atendidas y las canceladas quedan aquí."
      estaVacio={(d) => pasadas(d).length === 0}
    >
      {(d) => (
        <ul className="citas" aria-label="Citas pasadas">
          {pasadas(d).map((s) => (
            <Cita key={s.id} cita={s} />
          ))}
        </ul>
      )}
    </Consulta>
  )
}

/** Una cita: cuándo, qué y para quién, y su estado dicho a la familia. */
function Cita({ cita, children }: { cita: ServicioPortalRead; children?: React.ReactNode }) {
  const nombreTipo = useNombreTipoServicio()
  const familia = useMiFamilia()
  const peludo = familia.data?.mascotas?.find((m) => m.id === cita.mascota_id)?.nombre
  const estado = estadoDe(cita)
  const remision = cita.remision
  const cuando = fechaQueVale(cita)
  return (
    <li className="cita">
      <p className="cita-cuando">
        {remision && remision.situacion !== 'anulada' ? (
          // De una clínica aliada no hay hora de TIMU: el día en que la atendieron o hasta cuándo sirve.
          <strong>{plazo(remision)}</strong>
        ) : cuando ? (
          <>
            <strong>{fechaCortaConDia(diaISO(cuando))}</strong>
            <span className="numero">{hora(cuando)}</span>
          </>
        ) : (
          // «Por confirmar» solo promete una fecha a lo que sigue abierto (unidad 8c).
          <strong>{estaCerrada(cita.estado) ? 'Sin fecha' : 'Por confirmar'}</strong>
        )}
      </p>
      <div className="cita-que">
        {/* h2: la página no tiene otro nivel entre su h1 y cada cita (el barrido falla si se salta). */}
        <h2>
          {nombreTipo(cita.tipo_codigo)}
          {peludo && <span className="apagado"> · {peludo}</span>}
        </h2>
        <Insignia tono={estado.tono} icono={estado.icono}>
          {estado.label}
        </Insignia>
        {estado.explicacion && (
          <p>
            <ConWhatsApp texto={estado.explicacion} />
          </p>
        )}
        {remision && <EnLaAliada cita={cita} remision={remision} />}
        {/* La franja y quién va según la ruta de ahora (unidad 9c). Si cambió quien va, el mensaje de
            WhatsApp puede decir otro nombre: solo se avisa si cambia la hora. */}
        {cita.llegada_desde && cita.llegada_hasta && !estaCerrada(cita.estado) && (
          <p>
            Llegamos entre <span className="numero">{hora(cita.llegada_desde)}</span> y <span className="numero">{hora(cita.llegada_hasta)}</span>
            {cita.atiende_nombre && <>, con {cita.atiende_nombre}</>}.
          </p>
        )}
        {/* De una remisión, solo mientras sirve, como su código: en pausa mandarían a una cita que no va. */}
        {cita.indicaciones && !estaCerrada(cita.estado) && (!remision || remision.situacion === 'vigente') && (
          <p>
            <strong>Indicaciones.</strong> {cita.indicaciones}
          </p>
        )}
      </div>
      {children}
    </li>
  )
}

const plazo = (r: RemisionPortal) =>
  r.fecha_atencion ? fechaCortaConDia(r.fecha_atencion) : `${r.situacion === 'vencida' ? 'Venció' : 'Hasta'} el ${fechaCorta(r.vence_en)}`

/** Adónde va la familia con lo remitido a una clínica aliada (unidad 72b): el código, solo mientras la
 * clínica lo recibe (lo dice el backend). */
function EnLaAliada({ cita, remision: r }: { cita: ServicioPortalRead; remision: RemisionPortal }) {
  if (r.situacion === 'usada') return <p>En {r.clinica}.</p>
  if (r.situacion === 'suspendida')
    return (
      <p>
        Tu plan está sin cobertura y {r.clinica} no la recibe todavía. Volverá a servir cuando vuelva la cobertura, hasta el {fechaCorta(r.vence_en)}.
      </p>
    )
  if (r.situacion !== 'vigente') return null
  return (
    <>
      <p>
        {cita.tipo_codigo === 'consulta_aliada' ? 'Tu consulta es' : 'Te atienden'} en {r.clinica}
        {r.direccion && `, ${r.direccion}`}. Muestra el código <strong className="numero">{r.codigo}</strong>.
      </p>
      {r.telefono && (
        <p>
          Teléfono de la clínica, <a href={`tel:${r.telefono}`}>{telefono(r.telefono)}</a>
        </p>
      )}
    </>
  )
}

function ReprogramarModal({ cita, onCerrar }: { cita: ServicioPortalRead; onCerrar: () => void }) {
  const reprogramar = useReprogramarPortal()
  // En el día de la cita, que en su mes se mueve siempre: hoy podría ser de uno gastado.
  const [dia, setDia] = useState(cita.programado_para ? diaISO(cita.programado_para) : hoyISO())
  const [inicio, setInicio] = useState('')
  // A un mes sin cupo la mueve el equipo, no la familia (unidad 13): se dice al elegir el día.
  const cambio = useAlReprogramarPortal(cita.id, dia)
  return (
    <Modal
      abierto
      onCambio={(v) => !v && onCerrar()}
      titulo="Cambiar la fecha"
      descripcion="Elige otro día y otra hora. Los cambios se hacen con unas horas de anticipación."
      pie={
        <button className="btn btn-primario" type="submit" form="reprogramar-portal" disabled={!inicio || reprogramar.isPending}>
          Cambiar la fecha
        </button>
      }
    >
      <form
        id="reprogramar-portal"
        className="formulario"
        onSubmit={(e) => {
          e.preventDefault()
          const motivo = String(new FormData(e.currentTarget).get('motivo')).trim()
          reprogramar.mutate({ id: cita.id, inicio, motivo }, { onSuccess: onCerrar, onError: () => void cambio.refetch() })
        }}
      >
        <SelectorCupo
          tipo={cita.tipo_codigo}
          dia={dia}
          onDia={setDia}
          valor={inicio}
          onCambio={setInicio}
          preguntando={cambio.isLoading}
          impide={cambio.data?.motivo ? { motivos: [cambio.data.motivo], desde: cambio.data.desde } : null}
        />
        <label className="campo ancho">
          <span>¿Por qué la cambias?</span>
          <input className="input" name="motivo" required minLength={3} />
        </label>
        {reprogramar.isError && !cambio.data?.motivo && (
          <p className="error ancho" role="alert">
            {mensajeError(reprogramar.error, 'No pudimos cambiar la fecha.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

function CancelarCitaModal({ cita, onCerrar }: { cita: ServicioPortalRead | null; onCerrar: () => void }) {
  const cancelar = useCancelarPortal()
  // La solicitud no tiene horario que liberar (unidad 8d-1, textos decididos con el usuario el 2026-12-15),
  // ni lo autorizado que no pudo quedar en su fecha (revisor de diseño de la 8d-3, 2026-12-17).
  const solicitud = cita?.estado === 'solicitado'
  const sinHorario = cita?.estado === 'autorizado'
  const accion = solicitud ? 'Cancelar la solicitud' : 'Cancelar la cita'
  // 409: cambió mientras la familia la miraba. Volver a enviar daría lo mismo, así que solo queda
  // cerrar y ver cómo quedó en la lista, que ya se volvió a pedir (IF-6, decidido con el usuario el 2026-12-17).
  const cambio = esConflicto(cancelar.error)
  const cerrar = () => {
    cancelar.reset()
    onCerrar()
  }
  return (
    <Modal
      abierto={cita !== null}
      onCambio={(v) => !v && cerrar()}
      titulo={accion}
      descripcion={
        solicitud
          ? 'TIMU deja de revisarla. Si la necesitas otra vez, pídela de nuevo.'
          : sinHorario
            ? 'El equipo de TIMU deja de buscarle fecha. Si la necesitas otra vez, agéndala de nuevo.'
            : 'La cita se cancela y su horario queda libre. Si la necesitas otra vez, agéndala de nuevo.'
      }
      pie={
        cambio ? (
          <button className="btn btn-secundario" type="button" onClick={cerrar}>
            Cerrar
          </button>
        ) : (
          <button className="btn btn-peligro" type="submit" form="cancelar-portal" disabled={cancelar.isPending}>
            {accion}
          </button>
        )
      }
    >
      <form
        id="cancelar-portal"
        className="formulario"
        onSubmit={(e) => {
          e.preventDefault()
          if (cambio) return
          const motivo = String(new FormData(e.currentTarget).get('motivo')).trim()
          if (cita) cancelar.mutate({ id: cita.id, motivo, estado: cita.estado }, { onSuccess: onCerrar })
        }}
      >
        <label className="campo ancho">
          <span>¿Por qué la cancelas?</span>
          <input className="input" name="motivo" required minLength={3} disabled={cambio} />
        </label>
        {cancelar.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(
              cancelar.error,
              solicitud ? 'No pudimos cancelar la solicitud. Inténtalo de nuevo en unos minutos.' : 'No pudimos cancelar la cita.',
            )}
          </p>
        )}
      </form>
    </Modal>
  )
}
