import { type RefObject, useRef, useState } from 'react'

import { Modal } from '@/components/Modal'
import { esErrorPasajero, mensajeError } from '@/lib/errores'
import { fechaCortaConDia, fechaEnPalabras, fechaHora, hora, hoyISO } from '@/lib/formato'

import { ConWhatsApp, Urgencias } from './Contacto'
import {
  useAgendarPortal,
  useDisponibilidadPortal,
  useElegibilidadPortal,
  useMiFamilia,
  useMiPlan,
  useOrientacionVirtual,
  usePreventivosPorAgendar,
  useSolicitarPortal,
} from './api'

// Agendar una cita y pedir orientación: se abren desde el inicio, la ficha de cada peludo y
// las citas.

const YA_PEDIDA = 'Ya le pediste a TIMU que revise esta cita. Verás la respuesta en «Tus citas».'

/** El día y sus horarios. Un día que el plan no cubre no enseña horarios que se van a rechazar: en su sitio
 * dice por qué, desde qué día sí y, si se puede, deja pedir ese (unidad 13). */
export function SelectorCupo({
  tipo,
  dia,
  onDia,
  valor,
  onCambio,
  preguntando = false,
  impide = null,
  campo,
}: {
  tipo: string
  dia: string
  onDia: (dia: string) => void
  valor: string
  onCambio: (inicio: string) => void
  /** Mientras no se sabe si ese día se puede, no se enseñan horarios. */
  preguntando?: boolean
  impide?: { motivos: string[]; desde: string | null; nota?: string } | null
  /** El campo del día, para quien le lleve el foco desde fuera. */
  campo?: RefObject<HTMLInputElement>
}) {
  const cupos = useDisponibilidadPortal(dia, tipo)
  const propio = useRef<HTMLInputElement>(null)
  const campoDia = campo ?? propio
  function elegir(nuevo: string) {
    onDia(nuevo)
    onCambio('')
  }
  return (
    <>
      <label className="campo">
        <span>Día</span>
        <input ref={campoDia} className="input" type="date" min={hoyISO()} value={dia} onChange={(e) => elegir(e.target.value)} />
      </label>
      {impide ? (
        <div className="portal-aviso portal-aviso-alerta ancho" role="status">
          <Motivos motivos={impide.motivos} />
          {impide.nota && (
            <p>
              <ConWhatsApp texto={impide.nota} />
            </p>
          )}
          {impide.desde && (
            <button
              className="btn btn-secundario"
              type="button"
              onClick={() => {
                elegir(impide.desde!)
                // El botón desaparece: el foco va al día, que acaba de cambiar (WCAG 2.4.3).
                campoDia.current?.focus()
              }}
            >
              Ver horarios desde el {fechaEnPalabras(impide.desde)}
            </button>
          )}
        </div>
      ) : (
        <div className="ancho">
          {!tipo ? (
            <p className="apagado">Elige el tipo de visita para ver los horarios.</p>
          ) : !dia ? (
            <p className="apagado">Elige el día para ver los horarios.</p>
          ) : cupos.isPending || preguntando ? (
            <p className="apagado">Buscando horarios…</p>
          ) : cupos.isError ? (
            <p className="error" role="alert">
              {mensajeError(cupos.error, 'No pudimos consultar la agenda.')}
            </p>
          ) : cupos.data.filter((c) => c.disponibles > 0).length === 0 ? (
            <p className="apagado">No hay horarios ese día. Prueba otra fecha.</p>
          ) : (
            <div className="cupos" role="group" aria-label="Horarios disponibles">
              {cupos.data
                .filter((c) => c.disponibles > 0)
                .map((c) => (
                  <button key={c.inicio} type="button" className="cupo" aria-pressed={valor === c.inicio} onClick={() => onCambio(c.inicio)}>
                    {hora(c.inicio)}
                  </button>
                ))}
            </div>
          )}
        </div>
      )}
    </>
  )
}

/** Por qué no se puede, con las palabras que da la API para la familia, una por causa. */
function Motivos({ motivos }: { motivos: string[] }) {
  if (motivos.length === 1)
    return (
      <p>
        <ConWhatsApp texto={motivos[0]!} />
      </p>
    )
  return (
    <ul>
      {motivos.map((m) => (
        <li key={m}>
          <ConWhatsApp texto={m} />
        </li>
      ))}
    </ul>
  )
}

/** Agendar una cita: lo que la familia puede agendar sola lo dice el plan (`tipos_agendables`),
 * en casa o en la clínica. Desde la ficha de un peludo llega con él elegido. Si su plan no lo
 * permite, dice por qué y, si se puede, ofrece pedir que TIMU lo revise en lugar de elegir horario
 * (unidad 8c, problema de diseño 14). Si solo es cosa de la fecha, el calendario se abre en el primer día en
 * que sí, y ese porqué va con el día que no (unidad 13, decidido con el usuario el 2026-12-25). La consulta en una clínica aliada no tiene horarios de TIMU: se pide, y
 * el equipo la gestiona (unidad 72b). */
export function AgendarModal({ abierto, onCerrar, mascotaId }: { abierto: boolean; onCerrar: () => void; mascotaId?: string }) {
  const familia = useMiFamilia()
  const plan = useMiPlan()
  const agendar = useAgendarPortal()
  const [tipo, setTipo] = useState('')
  const [inicio, setInicio] = useState('')
  const [mascota, setMascota] = useState(mascotaId ?? '')
  const [preventivo, setPreventivo] = useState('')
  const tipos = plan.data?.tipos_agendables ?? []
  const elegido = tipos.find((t) => t.codigo === tipo)
  const activas = familia.data?.mascotas?.filter((m) => m.activa) ?? []
  const mascotaElegida = mascota || activas[0]?.id || ''
  // Una visita preventiva es la de un preventivo concreto (DEU-3): al completarse, lo aplica.
  const esPreventivo = elegido?.modalidad === 'preventivo'
  const porAgendar = usePreventivosPorAgendar(abierto && esPreventivo)
  const deEsta = porAgendar.data?.filter((p) => p.mascota_id === mascotaElegida && p.tipo_servicio_codigo === tipo) ?? []
  const nombreMascota = activas.find((m) => m.id === mascotaElegida)?.nombre ?? 'Tu peludo'
  const hoy = hoyISO()
  const elegibilidad = useElegibilidadPortal(mascotaElegida, tipo, hoy, abierto)
  // Con otra fecha tampoco se puede: no hay calendario que enseñar.
  const noPuede = elegibilidad.data?.elegible === false && !elegibilidad.data.desde ? elegibilidad.data : null
  const enAliada = elegido?.modalidad === 'aliada'
  // Mientras la familia no elija un día, el primero en que se puede.
  const [diaElegido, setDiaElegido] = useState<string | null>(null)
  const desde = elegibilidad.data?.desde ?? null
  // En carencia el porqué ya dice el día: la frase de los horarios no lo repite.
  const porQue = elegibilidad.data?.motivos.join(' ') ?? ''
  const dia = diaElegido ?? desde ?? hoy
  const delDia = useElegibilidadPortal(mascotaElegida, tipo, dia, abierto && elegibilidad.isSuccess && !noPuede && !enAliada && dia >= hoy)
  const eseDiaNo = !noPuede && !enAliada && delDia.data?.elegible === false ? delDia.data : null
  const campoDia = useRef<HTMLInputElement>(null)
  const yaPedida = elegibilidad.data?.ya_pedida ?? false
  const solicitar = useSolicitarPortal()
  const pedida = solicitar.isSuccess

  function cerrar() {
    agendar.reset()
    solicitar.reset()
    setTipo('')
    setInicio('')
    setDiaElegido(null)
    setPreventivo('')
    onCerrar()
  }

  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => !v && cerrar()}
      titulo="Agendar una cita"
      descripcion="Algunos servicios requieren autorización de TIMU antes de la atención."
      pie={
        agendar.isSuccess || pedida ? null : noPuede || eseDiaNo ? (
          (noPuede ?? eseDiaNo)!.puede_pedir && (
            <button className="btn btn-primario" type="submit" form="agendar-portal" disabled={solicitar.isPending}>
              Pedir que TIMU lo revise
            </button>
          )
        ) : enAliada ? (
          !yaPedida &&
          !elegibilidad.isError && (
            <button className="btn btn-primario" type="submit" form="agendar-portal" disabled={!elegibilidad.data || solicitar.isPending}>
              Pedir la consulta
            </button>
          )
        ) : (
          <button
            className="btn btn-primario"
            type="submit"
            form="agendar-portal"
            disabled={!inicio || (esPreventivo && !preventivo) || agendar.isPending}
          >
            Agendar
          </button>
        )
      }
    >
      {agendar.isSuccess ? (
        <p className="aviso-ok" role="status">
          ¡Listo! Tu cita quedó para el {fechaHora(agendar.data.programado_para)}.
        </p>
      ) : pedida ? (
        // Solo lo que pasa: la respuesta se ve en «Tus citas» (problema de diseño 16).
        <p className="aviso-ok" role="status">
          Listo. Le pedimos a TIMU que {enAliada && !noPuede ? 'gestione tu consulta' : 'revise tu solicitud'}. Verás la respuesta en «Tus citas».
        </p>
      ) : (
        <form
          id="agendar-portal"
          className="formulario"
          onSubmit={(e) => {
            e.preventDefault()
            const d = new FormData(e.currentTarget)
            const observaciones = String(d.get('observaciones') ?? '').trim() || undefined
            if (noPuede || enAliada || eseDiaNo) {
              solicitar.mutate({ mascota_id: mascotaElegida, tipo_codigo: tipo, observaciones, fecha: eseDiaNo ? dia : undefined })
              return
            }
            agendar.mutate(
              { mascota_id: mascotaElegida, tipo_codigo: tipo, inicio, observaciones, preventivo_id: esPreventivo ? preventivo : undefined },
              // Si no se pudo, puede que el cupo se gastara con la ventana abierta: el porqué va en su sitio.
              { onError: () => void delDia.refetch() },
            )
          }}
        >
          {/* Sin domicilio (unidad 70): por qué no hay visitas en casa, antes de elegir. */}
          {plan.data?.modo_atencion === 'sin_domicilio' && plan.data.atencion_en_casa && (
            <p className="portal-aviso portal-aviso-info ancho">{plan.data.atencion_en_casa}</p>
          )}
          <label className="campo">
            <span>Mascota</span>
            <select
              className="input"
              name="mascota_id"
              required
              value={mascotaElegida}
              onChange={(e) => {
                setMascota(e.target.value)
                // Cada peludo tiene su cupo: el día en que se abre puede ser otro.
                setInicio('')
                setPreventivo('')
              }}
            >
              {activas.map((m) => (
                <option key={m.id} value={m.id}>{m.nombre}</option>
              ))}
            </select>
          </label>
          <label className="campo">
            <span>Qué necesitas</span>
            <select className="input" value={tipo} onChange={(e) => { setTipo(e.target.value); setInicio(''); setPreventivo('') }} required>
              <option value="" disabled>Elige</option>
              {tipos.map((t) => (
                <option key={t.codigo} value={t.codigo}>
                  {t.nombre}
                  {t.modalidad === 'clinico' ? ' · en la clínica' : t.modalidad === 'aliada' ? '' : ' · en casa'}
                </option>
              ))}
            </select>
          </label>
          {elegido?.modalidad === 'clinico' && (
            <p className="campo-ayuda ancho">Es en la clínica TIMU, no en tu casa.</p>
          )}
          {/* La zona céntrica (unidad 70): la familia sabe dónde vive; si está fuera, escribe antes. */}
          {elegido && !enAliada && elegido.modalidad !== 'clinico' && plan.data?.modo_atencion === 'zona_centrica' && plan.data.atencion_en_casa && (
            <p className="portal-aviso portal-aviso-alerta ancho">{plan.data.atencion_en_casa}</p>
          )}
          {esPreventivo &&
            (porAgendar.isPending ? (
              <p className="campo-ayuda ancho">Buscando sus preventivos…</p>
            ) : deEsta.length === 0 ? (
              <p className="campo-ayuda ancho">{nombreMascota} no tiene preventivos de este tipo por agendar.</p>
            ) : (
              <label className="campo ancho">
                <span>Cuál</span>
                <select className="input" value={preventivo} onChange={(e) => setPreventivo(e.target.value)} required>
                  <option value="" disabled>Elige</option>
                  {deEsta.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.nombre} · {p.vencido ? `tocaba el ${fechaCortaConDia(p.fecha_programada)}` : `toca el ${fechaCortaConDia(p.fecha_programada)}`}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          {noPuede ? (
            // En lugar de las franjas, el porqué con sus palabras (lo dice la API, una por causa).
            // Llega tras preguntar y cambia el pie: se anuncia.
            <div className="portal-aviso portal-aviso-alerta ancho" role="status">
              <Motivos motivos={noPuede.motivos} />
              {(yaPedida || noPuede.si_antes) && (
                <p>
                  <ConWhatsApp texto={yaPedida ? YA_PEDIDA : noPuede.si_antes!} />
                </p>
              )}
            </div>
          ) : enAliada && elegibilidad.isError ? (
            // Sin calendario que lo diga: el error, con su salida.
            <div className="ancho pila">
              <p className="error" role="alert">
                {mensajeError(elegibilidad.error, 'No pudimos comprobar si puedes pedirla.')}
              </p>
              {/* Ante un rechazo firme, repetir da lo mismo: el mensaje dice por qué. */}
              {esErrorPasajero(elegibilidad.error) && (
                <div>
                  <button className="btn btn-secundario" type="button" onClick={() => void elegibilidad.refetch()}>
                    Reintentar
                  </button>
                </div>
              )}
            </div>
          ) : enAliada ? (
            // En lugar del calendario: la cita la da la aliada (texto del backend, unidad 72b).
            <p className="portal-aviso portal-aviso-info ancho" role={yaPedida ? 'status' : undefined}>
              {yaPedida ? YA_PEDIDA : plan.data?.consulta_en_aliada}
            </p>
          ) : tipo && elegibilidad.isPending ? (
            <p className="apagado ancho">Buscando horarios…</p>
          ) : (
            <>
              {desde && dia >= desde && !eseDiaNo && (
                <div className="portal-aviso portal-aviso-info ancho" role="status">
                  <p>
                    {porQue} Estos horarios son desde {porQue.includes(`el ${fechaEnPalabras(desde)}`) ? 'ese día' : `el ${fechaEnPalabras(desde)}`}.
                  </p>
                  {(elegibilidad.data?.puede_pedir || elegibilidad.data?.si_antes) && (
                    <button
                      className="btn btn-secundario"
                      type="button"
                      onClick={() => {
                        setDiaElegido(hoy)
                        setInicio('')
                        campoDia.current?.focus()
                      }}
                    >
                      La necesito antes
                    </button>
                  )}
                </div>
              )}
              <SelectorCupo
                campo={campoDia}
                tipo={tipo}
                dia={dia}
                onDia={setDiaElegido}
                valor={inicio}
                onCambio={setInicio}
                preguntando={delDia.isLoading}
                impide={eseDiaNo && { motivos: eseDiaNo.motivos, desde: eseDiaNo.desde, nota: eseDiaNo.ya_pedida ? YA_PEDIDA : (eseDiaNo.si_antes ?? undefined) }}
              />
            </>
          )}
          {(enAliada || noPuede || eseDiaNo ? !elegibilidad.isError && (eseDiaNo ?? elegibilidad.data)?.puede_pedir !== false : true) && (
            <label className="campo ancho">
              <span>¿Algo que debamos saber? (opcional)</span>
              <textarea className="input" name="observaciones" rows={2} />
            </label>
          )}
          {agendar.isError && !eseDiaNo && (
            <p className="error ancho" role="alert">
              {mensajeError(agendar.error, 'No pudimos agendar la cita.')}
            </p>
          )}
          {solicitar.isError && (
            <p className="error ancho" role="alert">
              {mensajeError(solicitar.error, 'No pudimos enviar tu solicitud.')}
            </p>
          )}
        </form>
      )}
    </Modal>
  )
}

export function OrientacionModal({ abierto, onCerrar }: { abierto: boolean; onCerrar: () => void }) {
  const familia = useMiFamilia()
  const pedir = useOrientacionVirtual()
  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => {
        if (!v) {
          pedir.reset()
          onCerrar()
        }
      }}
      titulo="Orientación virtual"
      descripcion="Un médico veterinario te responde por WhatsApp."
      pie={
        !pedir.isSuccess && (
          <button className="btn btn-primario" type="submit" form="orientacion" disabled={pedir.isPending}>
            Enviar consulta
          </button>
        )
      }
    >
      <Urgencias />
      {pedir.isSuccess ? (
        <p className="aviso-ok" role="status">
          Recibimos tu consulta. Te escribimos pronto por WhatsApp.
        </p>
      ) : (
        <form
          id="orientacion"
          className="formulario"
          onSubmit={(e) => {
            e.preventDefault()
            const d = new FormData(e.currentTarget)
            pedir.mutate({ mascota_id: String(d.get('mascota_id')), motivo: String(d.get('motivo')).trim() })
          }}
        >
          <label className="campo ancho">
            <span>¿Sobre quién es la consulta?</span>
            <select className="input" name="mascota_id" required>
              {familia.data?.mascotas
                ?.filter((m) => m.activa)
                .map((m) => (
                  <option key={m.id} value={m.id}>{m.nombre}</option>
                ))}
            </select>
          </label>
          <label className="campo ancho">
            <span>Cuéntanos qué pasa</span>
            <textarea className="input" name="motivo" rows={4} required minLength={5} />
          </label>
          {pedir.isError && (
            <p className="error ancho" role="alert">
              {mensajeError(pedir.error, 'No pudimos enviar tu consulta.')}
            </p>
          )}
        </form>
      )}
    </Modal>
  )
}
