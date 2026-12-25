import { useId, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { useNavigate } from 'react-router-dom'

import { Modal } from '@/components/Modal'
import { useTiposServicio } from '@/features/catalogos'
import { SelectorFamilia } from '@/features/familias'
import { mensajeError } from '@/lib/errores'
import { hoyISO } from '@/lib/formato'
import type { FamiliaRead } from '@/types'

import { MEDIOS_DEL_EQUIPO, type MedioDelEquipo, paraElPlan, respondio, useCrearServicio, useElegibilidad, useSolicitar } from './api'
import { AvisoDelPlan, PlanSinRespuesta } from './AvisoDelPlan'
import { SelectorFranja } from './SelectorFranja'

/** El peludo de una familia que solo tiene uno: cada peludo tiene su plan y su cupo, así que con varios hay
 * que decir cuál. */
function laUnica(familia: FamiliaRead | null): string {
  const activas = familia?.mascotas?.filter((m) => m.activa) ?? []
  return activas.length === 1 ? activas[0]!.id : ''
}

/**
 * Agendar un servicio: familia → mascota → tipo → día → franja con cupo. Bajo el día se dice si el plan
 * del peludo lo cubre en esa fecha y, si no, desde cuándo (elegibilidad, 6.5, unidad 13). Sin fecha todavía,
 * queda como solicitud con el canal por el que llegó (6.5-03, unidad 8b): también lo que el plan
 * no cubre, para que Atención la revise. Lo de una clínica aliada va siempre así: se resuelve con su
 * remisión (unidad 72b, parte 4).
 */
export function NuevoServicioModal({
  abierto,
  onCambio,
  familiaInicial = null,
}: {
  abierto: boolean
  onCambio: (v: boolean) => void
  familiaInicial?: FamiliaRead | null
}) {
  const navegar = useNavigate()
  const [familia, setFamilia] = useState<FamiliaRead | null>(familiaInicial)
  const [mascotaId, setMascotaId] = useState(laUnica(familiaInicial))
  const [tipo, setTipo] = useState('')
  const [pideSinFecha, setSinFecha] = useState(false)
  // El día sin cupo desde el que se registró como solicitud: la lleva, y el porqué sigue siendo el suyo.
  const [pedidaPara, setPedidaPara] = useState('')
  const [canal, setCanal] = useState<MedioDelEquipo | ''>('')
  // Al pasar a «Sin fecha todavía» desde el aviso, el botón que se pulsó desaparece: el foco va al
  // siguiente dato que falta, el canal, en vez de volver al principio del diálogo (WCAG 2.4.3).
  const canalRef = useRef<HTMLSelectElement>(null)
  const campoDia = useRef<HTMLInputElement>(null)
  const [dia, setDia] = useState(hoyISO())
  const [inicio, setInicio] = useState('')
  const [observaciones, setObservaciones] = useState('')
  const [indicaciones, setIndicaciones] = useState('')
  const id = useId()
  // La autorización de la familia (unidad 7): vacío es «Todavía no».
  const [autorizacion, setAutorizacion] = useState<MedioDelEquipo | ''>('')
  const tipos = useTiposServicio()
  const deAliada = tipos.data?.find((t) => t.codigo === tipo)?.modalidad === 'aliada'
  const sinFecha = deAliada || pideSinFecha
  const crear = useCrearServicio()
  const solicitar = useSolicitar()
  const guardando = crear.isPending || solicitar.isPending
  const fallo = sinFecha ? solicitar : crear

  const para = sinFecha ? paraElPlan(pedidaPara) : paraElPlan(dia, inicio)
  const elegibilidad = useElegibilidad(
    familia && mascotaId && tipo && (sinFecha || para) ? { familia_id: familia.id, tipo_codigo: tipo, mascota_id: mascotaId, para } : null,
  )
  const plan = elegibilidad.data
  const enSuLugar = plan?.en_su_lugar
  const noPuede = plan?.elegible === false
  const mascotas = familia?.mascotas?.filter((m) => m.activa) ?? []
  const pideFamilia = tipos.data?.find((t) => t.codigo === tipo)?.autorizacion_familia ?? false
  const espera = pideFamilia && !autorizacion
  // La solicitud dice por dónde llegó; con fecha, hace falta la franja y que el plan lo cubra ese día.
  const listo = Boolean(familia && mascotaId && tipo) && (sinFecha ? Boolean(canal) : Boolean(inicio) && respondio(elegibilidad) && !noPuede)

  function cerrar(v: boolean) {
    if (!v) {
      crear.reset()
      solicitar.reset()
      setInicio('')
    }
    onCambio(v)
  }

  /** El botón que se pulsó desaparece: flushSync pinta el modo sin fecha antes de mover el foco al canal,
   * que aún no existía. */
  function alCanal(cambio: () => void) {
    flushSync(cambio)
    canalRef.current?.focus()
  }

  function guardar(e: React.FormEvent) {
    e.preventDefault()
    if (!familia || !listo) return
    const nota = observaciones.trim() || undefined
    const abrirServicio = { onSuccess: (s: { id: string }) => navegar(`/panel/servicios/${s.id}`) }
    if (sinFecha) {
      solicitar.mutate(
        { familia_id: familia.id, mascota_id: mascotaId, tipo_codigo: tipo, canal: canal as MedioDelEquipo, observaciones: nota, fecha: pedidaPara || undefined },
        abrirServicio,
      )
      return
    }
    crear.mutate(
      {
        familia_id: familia.id,
        mascota_id: mascotaId,
        tipo_codigo: tipo,
        inicio,
        observaciones: nota,
        indicaciones: indicaciones.trim() || undefined,
        autorizacion_familia: pideFamilia && autorizacion ? { medio: autorizacion } : undefined,
      },
      // Si no se pudo, puede que el cupo se gastara con la ventana abierta: se vuelve a preguntar.
      { ...abrirServicio, onError: () => void elegibilidad.refetch() },
    )
  }

  function irAlDia(nuevo: string) {
    setDia(nuevo)
    setInicio('')
    campoDia.current?.focus()
  }

  // Lo que no se puede ese día no es un error si hay otro, o si ya se va a registrar como solicitud, que
  // Atención revisa (problema 14): el rojo solo dice error, peligro o una acción destructiva.
  const avisoDelPlan = elegibilidad.isError ? (
    <PlanSinRespuesta
      error={elegibilidad.error}
      onReintentar={() => {
        void elegibilidad.refetch()
        ;(sinFecha ? canalRef : campoDia).current?.focus()
      }}
    />
  ) : plan ? (
    <AvisoDelPlan
      tono={plan.elegible ? 'ok' : sinFecha || plan.desde ? 'alerta' : 'error'}
      texto={plan.aviso}
      dia={dia}
      desde={sinFecha ? null : plan.desde}
      onDesde={irAlDia}
    >
      {enSuLugar ? (
        // Donde la consulta en la clínica es en una aliada: esta no la podría programar nadie (6.5-10).
        <button className="btn btn-secundario" type="button" onClick={() => alCanal(() => setTipo(enSuLugar.codigo))}>
          Pasar a {enSuLugar.nombre}
        </button>
      ) : (
        noPuede &&
        !sinFecha &&
        // Desde otra hora de ese mismo día sí se puede: no hay nada que revisar.
        plan.desde !== dia && (
          <button
            className="btn btn-secundario"
            type="button"
            onClick={() =>
              alCanal(() => {
                setSinFecha(true)
                setPedidaPara(dia)
              })
            }
          >
            Registrarla como solicitud
          </button>
        )
      )}
    </AvisoDelPlan>
  ) : null

  return (
    <Modal
      abierto={abierto}
      onCambio={cerrar}
      titulo="Agendar servicio"
      descripcion={
        sinFecha
          ? `Elige la familia, la mascota y el servicio. Queda como solicitud para ${deAliada ? 'remitirla' : 'programarla'} después.`
          : 'Elige la familia, la mascota y una franja con cupo en su ciudad.'
      }
      pie={
        <button className="btn btn-primario" type="submit" form="nuevo-servicio" disabled={!listo || guardando}>
          {guardando
            ? 'Guardando…'
            : sinFecha
              ? 'Registrar solicitud'
              : espera
                ? 'Dejar esperando autorización'
                : 'Agendar'}
        </button>
      }
    >
      <form id="nuevo-servicio" className="formulario" onSubmit={guardar}>
        <div className="ancho">
          <SelectorFamilia
            enfocar
            valor={familia}
            onCambio={(f) => {
              setFamilia(f)
              setMascotaId(laUnica(f))
              setInicio('')
              setPedidaPara('')
            }}
          />
        </div>
        <label className="campo">
          <span>Mascota</span>
          <select
            className="input"
            value={mascotaId}
            onChange={(e) => setMascotaId(e.target.value)}
            disabled={!familia}
            required
          >
            <option value="" disabled>Elige la mascota</option>
            {mascotas.map((m) => (
              <option key={m.id} value={m.id}>{m.nombre}</option>
            ))}
          </select>
        </label>
        <label className="campo">
          <span>Tipo de servicio</span>
          <select
            className="input"
            value={tipo}
            onChange={(e) => {
              setTipo(e.target.value)
              setInicio('')
              setAutorizacion('')
            }}
            required
          >
            <option value="" disabled>
              {tipos.isPending ? 'Cargando…' : 'Selecciona el tipo'}
            </option>
            {tipos.data
              ?.filter((t) => t.activo)
              .map((t) => (
                <option key={t.codigo} value={t.codigo}>
                  {/* De una aliada no se dice la duración: no ocupa la agenda de TIMU. */}
                  {t.modalidad === 'aliada' ? t.nombre : `${t.nombre} · ${t.duracion_min} min`}
                </option>
              ))}
          </select>
        </label>

        {deAliada ? (
          <p className="campo-ayuda ancho">La cita la da la clínica aliada, así que queda como solicitud y se remite desde su ficha.</p>
        ) : (
          <div className="segmento ancho" role="group" aria-label="¿Ya tiene fecha?">
            {[
              { valor: false, label: 'Con fecha' },
              { valor: true, label: 'Sin fecha todavía' },
            ].map((o) => (
              <button
                key={o.label}
                type="button"
                className="segmento-opcion"
                data-state={sinFecha === o.valor ? 'active' : 'inactive'}
                aria-pressed={sinFecha === o.valor}
                onClick={() => {
                  setSinFecha(o.valor)
                  setPedidaPara('')
                }}
              >
                {o.label}
              </button>
            ))}
          </div>
        )}

        {sinFecha && avisoDelPlan}
        {/* La zona céntrica (unidad 70): no impide agendar, pero quien agenda lo comprueba. */}
        {elegibilidad.data?.avisos.map((aviso) => (
          <p key={aviso} className="ancho aviso-alerta">
            {aviso}
          </p>
        ))}

        {sinFecha ? (
          <label className="campo">
            <span>¿Por dónde lo pidió?</span>
            <select ref={canalRef} className="input" value={canal} onChange={(e) => setCanal(e.target.value as MedioDelEquipo | '')} required>
              <option value="" disabled>
                Elige el canal
              </option>
              {MEDIOS_DEL_EQUIPO.map(([codigo, nombre]) => (
                <option key={codigo} value={codigo}>
                  {nombre}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <>
            <SelectorFranja
              ciudad={familia?.ciudad ?? null}
              tipo={tipo}
              dia={dia}
              onDia={setDia}
              inicio={inicio}
              onInicio={setInicio}
              aviso={avisoDelPlan}
              sinFranjas={noPuede && !inicio}
              campoDia={campoDia}
            />
            {pideFamilia && (
              <label className="campo ancho">
                <span>Autorización de la familia</span>
                <select className="input" value={autorizacion} onChange={(e) => setAutorizacion(e.target.value as MedioDelEquipo | '')}>
                  <option value="">Todavía no (queda esperando)</option>
                  {MEDIOS_DEL_EQUIPO.map(([codigo, nombre]) => (
                    <option key={codigo} value={codigo}>
                      {nombre}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </>
        )}

        <label className="campo ancho">
          <span>Observaciones (opcional)</span>
          <textarea className="input" rows={2} value={observaciones} onChange={(e) => setObservaciones(e.target.value)} />
        </label>
        {!sinFecha && (
          <div className="campo ancho">
            <label htmlFor={`${id}-indicaciones`}>Indicaciones para la familia (opcional)</label>
            <textarea id={`${id}-indicaciones`} className="input" rows={2} maxLength={300} value={indicaciones} onChange={(e) => setIndicaciones(e.target.value)} aria-describedby={`${id}-indicaciones-ayuda`} />
            <small id={`${id}-indicaciones-ayuda`} className="campo-ayuda">
              Salen en su cita del portal, si la familia tiene acceso.
            </small>
          </div>
        )}

        {fallo.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(fallo.error, sinFecha ? 'No fue posible registrar la solicitud.' : 'No fue posible agendar el servicio.')}
          </p>
        )}
      </form>
    </Modal>
  )
}
