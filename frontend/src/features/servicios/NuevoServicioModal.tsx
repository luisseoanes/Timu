import { useId, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { useNavigate } from 'react-router-dom'

import { Modal } from '@/components/Modal'
import { useTiposServicio } from '@/features/catalogos'
import { SelectorFamilia } from '@/features/familias'
import { mensajeError } from '@/lib/errores'
import { hoyISO } from '@/lib/formato'
import type { FamiliaRead } from '@/types'

import { MEDIOS_DEL_EQUIPO, type MedioDelEquipo, useCrearServicio, useElegibilidad, useSolicitar } from './api'
import { SelectorFranja } from './SelectorFranja'

/**
 * Agendar un servicio: familia → mascota → tipo → día → franja con cupo. Antes de
 * guardar se muestra si el plan de la familia lo cubre (elegibilidad, 6.5). Sin fecha todavía,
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
  const [mascotaId, setMascotaId] = useState('')
  const [tipo, setTipo] = useState('')
  const [pideSinFecha, setSinFecha] = useState(false)
  const [canal, setCanal] = useState<MedioDelEquipo | ''>('')
  // Al pasar a «Sin fecha todavía» desde el aviso, el botón que se pulsó desaparece: el foco va al
  // siguiente dato que falta, el canal, en vez de volver al principio del diálogo (WCAG 2.4.3).
  const canalRef = useRef<HTMLSelectElement>(null)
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

  const elegibilidad = useElegibilidad(
    familia && tipo ? { familia_id: familia.id, tipo_codigo: tipo, mascota_id: mascotaId || undefined } : null,
  )
  const enSuLugar = elegibilidad.data?.en_su_lugar
  const mascotas = familia?.mascotas?.filter((m) => m.activa) ?? []
  const pideFamilia = tipos.data?.find((t) => t.codigo === tipo)?.autorizacion_familia ?? false
  const espera = pideFamilia && !autorizacion
  // La solicitud es de un peludo y dice por dónde llegó; con fecha, hace falta la franja.
  const listo = sinFecha ? Boolean(familia && mascotaId && tipo && canal) : Boolean(familia && tipo && inicio)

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
        { familia_id: familia.id, mascota_id: mascotaId, tipo_codigo: tipo, canal: canal as MedioDelEquipo, observaciones: nota },
        abrirServicio,
      )
      return
    }
    crear.mutate(
      {
        familia_id: familia.id,
        mascota_id: mascotaId || undefined,
        tipo_codigo: tipo,
        inicio,
        observaciones: nota,
        indicaciones: indicaciones.trim() || undefined,
        autorizacion_familia: pideFamilia && autorizacion ? { medio: autorizacion } : undefined,
      },
      abrirServicio,
    )
  }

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
              setMascotaId('')
              setInicio('')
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
            required={sinFecha}
          >
            {sinFecha ? <option value="" disabled>Elige la mascota</option> : <option value="">Toda la familia</option>}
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
                onClick={() => setSinFecha(o.valor)}
              >
                {o.label}
              </button>
            ))}
          </div>
        )}

        {elegibilidad.data && (
          // Sin fecha, lo no cubierto ya se puede registrar: deja de ser un error y pasa a alerta, como
          // en la ficha de la solicitud (el rojo solo dice error, peligro o una acción destructiva).
          <div
            className={`ancho ${elegibilidad.data.elegible ? 'aviso-ok' : sinFecha ? `aviso-alerta${enSuLugar ? ' aviso-con-accion' : ''}` : 'aviso-error aviso-con-accion'}`}
            role="status"
          >
            <p>
              {elegibilidad.data.elegible
                ? 'El plan de la familia cubre este servicio.'
                : `${enSuLugar ? '' : 'No está cubierto: '}${elegibilidad.data.motivos.join('. ')}`}
            </p>
            {/* Lo que no se puede agendar se registra igual, para que Atención lo revise (problema 14). */}
            {enSuLugar ? (
              // Donde la consulta en la clínica es en una aliada: esta no la podría programar nadie (6.5-10).
              <button className="btn btn-secundario" type="button" onClick={() => alCanal(() => setTipo(enSuLugar.codigo))}>
                Pasar a {enSuLugar.nombre}
              </button>
            ) : (
              !elegibilidad.data.elegible &&
              !sinFecha && (
                <button className="btn btn-secundario" type="button" onClick={() => alCanal(() => setSinFecha(true))}>
                  Registrarla como solicitud
                </button>
              )
            )}
          </div>
        )}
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
            <SelectorFranja ciudad={familia?.ciudad ?? null} tipo={tipo} dia={dia} onDia={setDia} inicio={inicio} onInicio={setInicio} />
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
