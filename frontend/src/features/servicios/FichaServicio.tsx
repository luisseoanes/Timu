import { useId, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { Consulta } from '@/components/Consulta'
import { Distintivo, Insignia } from '@/components/Distintivo'
import { Icono } from '@/components/Icono'
import { Modal } from '@/components/Modal'
import { EmitirRemision, useRemisiones } from '@/features/aliadas'
import { useAuth } from '@/features/auth'
import { useNombreTipoServicio, useTiposServicio } from '@/features/catalogos'
import { useFamilia } from '@/features/familias'
import { mensajeError } from '@/lib/errores'
import { estado as etiquetaEstado } from '@/lib/estados'
import { diaISO, fechaCorta, fechaCortaConDia, hora, hoyISO } from '@/lib/formato'
import { puede } from '@/lib/permisos'
import { useTraerALaVista } from '@/lib/useTraerALaVista'
import type { AvisoAlCancelarRead, EstadoServicio, PasoRead, PasoTipoRead, ServicioRead } from '@/types'

import {
  MEDIOS_DEL_EQUIPO,
  type MedioDelEquipo,
  TRANSICIONES,
  medioEnPalabras,
  paraElPlan,
  respondio,
  useAutorizacionFamilia,
  useAutorizar,
  useAvisoAlCancelar,
  useAvisoAlReprogramar,
  useCambiarEstadoServicio,
  useCompletarPaso,
  useConfirmar,
  useCrearPendiente,
  useElegibilidad,
  useIndicaciones,
  usePasos,
  useNoAutorizar,
  usePendientes,
  useProgramar,
  useRechazar,
  useReprogramar,
  useServicio,
} from './api'
import { AvisoDelPlan, PlanSinRespuesta } from './AvisoDelPlan'
import { SelectorFranja } from './SelectorFranja'

type ModalFicha = 'reprogramar' | 'cancelar' | 'programar' | 'rechazar' | 'remitir'

// Texto de cada botón de avance: dice la acción, no el estado de destino.
const ACCION: Partial<Record<EstadoServicio, string>> = {
  // Solo desde «Reprogramado». «Confirmar» es de la familia (unidad 9b).
  agendado: 'Volver a programar',
  pendiente_autorizacion: 'Enviar a autorización',
  en_ruta: 'Salir en ruta',
  en_atencion: 'Iniciar atención',
  completado: 'Completar servicio',
}

/** La ficha de un servicio, a la derecha del listado (o sola en el celular). */
export function FichaServicio({ id }: { id: string }) {
  const servicio = useServicio(id)
  const ref = useTraerALaVista<HTMLElement>()
  return (
    <section ref={ref} className="ficha-abierta servicio-ficha" aria-label="Servicio abierto">
      <Consulta consulta={servicio} cargando="Cargando el servicio…" error="No fue posible cargar el servicio.">
        {(s) => <Ficha servicio={s} />}
      </Consulta>
    </section>
  )
}

/** Lo que falta para cerrar la atención: los pasos obligatorios sin registrar. */
function pasosQueFaltan(definicion: PasoTipoRead[], hechos: PasoRead[]): PasoTipoRead[] {
  return definicion.filter((p) => p.obligatorio && !hechos.some((h) => h.paso_codigo === p.codigo))
}

function Ficha({ servicio: s }: { servicio: ServicioRead }) {
  const [params] = useSearchParams()
  const familia = useFamilia(s.familia_id)
  const tipos = useTiposServicio()
  const nombreTipo = useNombreTipoServicio()
  const pasos = usePasos(s.id)
  const [modal, setModal] = useState<ModalFicha | null>(null)
  const definicion = tipos.data?.find((t) => t.codigo === s.tipo_codigo)?.pasos ?? []
  const enAtencion = s.estado === 'en_atencion'
  const faltan = pasos.data ? pasosQueFaltan(definicion, pasos.data) : []
  // Sin saber aún qué pasos pide el tipo o cuáles hay hechos, completar se bloquea: el backend
  // lo rechazaría si faltara alguno.
  const pasosPorSaber = !tipos.data || (definicion.some((p) => p.obligatorio) && !pasos.data)
  // En atención, la ficha abre en el primer paso que falta: es lo que el médico vino a hacer.
  const [elegido, setAbierto] = useState<string | null | undefined>(undefined)
  const abierto = elegido === undefined ? (enAtencion ? (faltan[0]?.codigo ?? null) : null) : elegido
  const mascota = familia.data?.mascotas?.find((m) => m.id === s.mascota_id)
  const deAliada = s.tipo === 'aliada'
  const desdeRuta = params.get('origen') === 'ruta'
  const lista = new URLSearchParams(params)
  lista.delete('origen')
  const volver = `/panel/servicios${lista.toString() ? `?${lista}` : ''}`

  return (
    <>
      <header className="ficha-cabeza">
        <Link to={desdeRuta ? '/panel/rutas' : volver} className="btn btn-plano ficha-volver" aria-label={desdeRuta ? 'Volver a mi ruta' : 'Volver a servicios'}>
          <Icono nombre="volver" size={16} />
        </Link>
        <h2 className="consulta-titulo">{nombreTipo(s.tipo_codigo)}</h2>
        <p className="servicio-quien">
          {s.mascota_id ? (mascota ? `${mascota.nombre} (${mascota.especie})` : '…') : 'Toda la familia'}
          {' · '}
          {familia.data ? <Link to={`/panel/familias/${s.familia_id}`}>{familia.data.titular_nombre}</Link> : '…'}
        </p>
        <div className="ficha-datos">
          <Distintivo dominio="servicio" valor={s.estado} />
          {/* La cita de una remisión la da la aliada: esta fecha es la de emitirla (unidad 72b, parte 4). */}
          {s.programado_para && deAliada && <span>Remitida el {fechaCorta(diaISO(s.programado_para))}</span>}
          {s.programado_para && !deAliada && (
            <span className="numero">
              {/* Mientras espera autorización, la fecha es una propuesta: no toma cupo (unidad 7). */}
              {s.estado === 'pendiente_autorizacion' && 'Propuesta: '}
              {fechaCortaConDia(diaISO(s.programado_para))} · {hora(s.programado_para)}
              {s.estado === 'pendiente_autorizacion' && ' (sin cupo tomado)'}
            </span>
          )}
          {/* La solicitud no tiene fecha: dice cómo y cuándo se pidió (6.5-03, unidad 8b). */}
          {s.estado === 'solicitado' && (
            <span className="servicio-pedida">
              Pedida {medioEnPalabras(s.canal)} el {fechaCorta(diaISO(s.created_at))}
            </span>
          )}
          <span>{s.ciudad}</span>
        </div>
        {s.estado === 'solicitado' && s.motivos_solicitud && s.motivos_solicitud.length > 0 && (
          // El texto va en su párrafo para que el aviso aplique su medida (unos 60ch, DEU-73).
          <div className="aviso-alerta">
            <p>Cuando se pidió no estaba cubierta: {s.motivos_solicitud.join('. ')}</p>
          </div>
        )}
        <AccionesServicio
          servicio={s}
          faltan={faltan}
          pasosPorSaber={pasosPorSaber}
          verdeOcupado={abierto !== null}
          desdeRuta={desdeRuta}
          onModal={setModal}
        />
      </header>

      <AutorizacionesServicio servicio={s} />
      <CitaConLaFamilia servicio={s} />

      {(s.observaciones || s.motivo_estado) && (
        <div className="servicio-notas">
          {/* Con su nombre: justo encima están las indicaciones, que sí lee la familia (unidad 9b). */}
          {s.observaciones && (
            <p>
              <strong>Observaciones.</strong> <span>{s.observaciones}</span>
            </p>
          )}
          {s.motivo_estado && <p className="apagado">Motivo del último cambio: {s.motivo_estado}</p>}
        </div>
      )}

      {definicion.length > 0 && (
        <PasosAtencion
          servicio={s}
          definicion={definicion}
          pasos={pasos}
          abierto={abierto}
          onAbrir={setAbierto}
          onGuardado={(codigo) => {
            // Tras guardar, el siguiente que falta; si no queda ninguno, ninguno abierto.
            const siguiente = faltan.find((p) => p.codigo !== codigo)
            setAbierto(siguiente?.codigo ?? null)
          }}
        />
      )}
      <PendientesServicio servicio={s} />

      {/* Solo mientras está abierta: se abre siempre en el día de la cita, también después de moverla. */}
      {modal === 'reprogramar' && <ReprogramarModal servicio={s} onCerrar={() => setModal(null)} />}
      <ProgramarModal servicio={s} abierto={modal === 'programar'} onCerrar={() => setModal(null)} />
      <RechazarModal servicio={s} abierto={modal === 'rechazar'} onCerrar={() => setModal(null)} />
      <CancelarModal servicio={s} abierto={modal === 'cancelar'} onCerrar={() => setModal(null)} />
      {/* Se monta al abrir. Emitida, la ficha cambia por detrás y la ventana sigue, con su código. */}
      {modal === 'remitir' && s.mascota_id && (
        <EmitirRemision
          abierto
          onCerrar={() => setModal(null)}
          solicitud={{
            servicioId: s.id,
            mascotaId: s.mascota_id,
            mascota: mascota?.nombre ?? '…',
            titular: familia.data?.titular_nombre ?? '…',
            ciudad: s.ciudad,
            tipoCodigo: s.tipo_codigo,
            motivo: s.observaciones ?? '',
          }}
        />
      )}
    </>
  )
}

/**
 * Las acciones del servicio, en una fila: la de estado que toca en verde (salir en ruta si es a
 * domicilio, iniciar o completar la atención), las demás secundarias y cancelar al final, en
 * rojo plano. Completar se bloquea mientras falten pasos obligatorios, y dice cuáles. Con un paso
 * abierto, el verde es el de guardar ese paso: aquí no hay otro.
 */
function AccionesServicio({
  servicio,
  faltan,
  pasosPorSaber,
  verdeOcupado,
  desdeRuta,
  onModal,
}: {
  servicio: ServicioRead
  faltan: PasoTipoRead[]
  pasosPorSaber: boolean
  verdeOcupado: boolean
  desdeRuta: boolean
  onModal: (m: ModalFicha) => void
}) {
  const { usuario } = useAuth()
  const cambiar = useCambiarEstadoServicio(servicio.id)
  const estado = servicio.estado as EstadoServicio
  // Autorizado sin cupo en su fecha (unidad 7) o una solicitud (unidad 8b): lo que toca es
  // programarlo en una franja. La solicitud que TIMU no cubre se rechaza.
  // La de una clínica aliada no se programa: se emite su remisión, y desde ahí la sigue ella (6.22).
  const deAliada = servicio.tipo === 'aliada'
  const solicitud = estado === 'solicitado'
  const remitida = deAliada && !solicitud
  // A qué clínica y con qué código: solo lo lee quien trabaja las remisiones.
  const remision = useRemisiones({ servicio_id: servicio.id }, remitida && puede(usuario, 'remisiones')).data?.[0]
  const programar = !deAliada && (estado === 'autorizado' || solicitud) && puede(usuario, 'agendar')
  const remitir = deAliada && solicitud && puede(usuario, 'remisiones')
  const rechazar = solicitud && puede(usuario, 'agendar')
  const cerrado = TRANSICIONES[estado].length === 0
  const destinos = remitida ? [] : TRANSICIONES[estado]
  const adelante = destinos.filter((d) => d !== 'reprogramado' && d !== 'cancelado')
  // A domicilio se sale en ruta; en la clínica se empieza directamente.
  const programado = estado === 'agendado' || estado === 'confirmado'
  const principal = programado && !remitida && servicio.tipo !== 'domiciliario' ? 'en_atencion' : adelante[0]
  const otras = adelante.filter((d) => d !== principal && !(d === 'en_ruta' && servicio.tipo !== 'domiciliario'))
  const bloqueada = principal === 'completado' && (faltan.length > 0 || pasosPorSaber)

  return (
    <div className="ficha-acciones servicio-acciones">
      {programar && (
        <button className={`btn ${verdeOcupado ? 'btn-secundario' : 'btn-primario'}`} type="button" onClick={() => onModal('programar')}>
          Programar
        </button>
      )}
      {remitir && (
        <button className={`btn ${verdeOcupado ? 'btn-secundario' : 'btn-primario'}`} type="button" onClick={() => onModal('remitir')}>
          Emitir remisión
        </button>
      )}
      {principal && (
        <button
          className={`btn ${verdeOcupado || bloqueada ? 'btn-secundario' : 'btn-primario'}`}
          type="button"
          disabled={cambiar.isPending || bloqueada}
          onClick={() => cambiar.mutate({ estado: principal })}
        >
          {ACCION[principal] ?? etiquetaEstado('servicio', principal).label}
        </button>
      )}
      {otras.map((d) => (
        <button key={d} className="btn btn-secundario" type="button" disabled={cambiar.isPending} onClick={() => cambiar.mutate({ estado: d })}>
          {ACCION[d] ?? etiquetaEstado('servicio', d).label}
        </button>
      ))}
      {desdeRuta && (
        <Link className={`btn ${cerrado && !verdeOcupado ? 'btn-primario' : 'btn-secundario'}`} to="/panel/rutas">
          Volver a mi ruta
        </Link>
      )}
      {destinos.includes('reprogramado') && (
        <button className="btn btn-secundario" type="button" onClick={() => onModal('reprogramar')}>
          Reprogramar
        </button>
      )}
      {rechazar && (
        <button className="btn btn-plano btn-plano-peligro" type="button" onClick={() => onModal('rechazar')}>
          Rechazar
        </button>
      )}
      {destinos.includes('cancelado') && (
        <button className="btn btn-plano btn-plano-peligro" type="button" onClick={() => onModal('cancelar')}>
          {estado === 'solicitado' ? 'Cancelar solicitud' : 'Cancelar servicio'}
        </button>
      )}
      {bloqueada && faltan.length > 0 && (
        <p className="servicio-falta">
          <Icono nombre="alerta" size={14} />
          Para completar falta registrar: {faltan.map((p) => p.nombre).join(', ')}.
        </p>
      )}
      {cerrado && <p className="apagado">El servicio ya está cerrado.</p>}
      {cerrado && remision && (
        <p className="apagado">
          Se remitió a {remision.clinica} con el código <span className="numero">{remision.codigo}</span>.
        </p>
      )}
      {deAliada && solicitud && !remitir && puede(usuario, 'agendar') && <p className="apagado">La remisión la emite Atención al Afiliado.</p>}
      {remitida && !cerrado && (
        <p className="apagado">
          {remision ? (
            <>
              La atiende {remision.clinica} con el código <span className="numero">{remision.codigo}</span>, hasta el {fechaCorta(remision.vence_en)}.
            </>
          ) : (
            'La atiende la clínica aliada con su remisión.'
          )}{' '}
          Para cancelarla, la anula Atención al Afiliado.
          {puede(usuario, 'remisiones') && (
            <>
              {' '}
              <Link to="/panel/aliadas">Ver las remisiones</Link>
            </>
          )}
        </p>
      )}
      {cambiar.isError && (
        <p className="error" role="alert">
          {mensajeError(cambiar.error, 'No fue posible cambiar el estado.')}
        </p>
      )}
    </div>
  )
}

/** Los pasos del servicio como estaciones: registrado, obligatorio por registrar u opcional. */
function PasosAtencion({
  servicio,
  definicion,
  pasos,
  abierto,
  onAbrir,
  onGuardado,
}: {
  servicio: ServicioRead
  definicion: PasoTipoRead[]
  pasos: ReturnType<typeof usePasos>
  abierto: string | null
  onAbrir: (codigo: string | null) => void
  onGuardado: (codigo: string) => void
}) {
  const enAtencion = servicio.estado === 'en_atencion'
  const cerrado = servicio.estado === 'completado' || servicio.estado === 'cancelado'

  return (
    <section className="servicio-bloque" aria-labelledby="pasos-titulo">
      <h3 id="pasos-titulo" className="servicio-bloque-titulo">
        Pasos de la atención
      </h3>
      {!enAtencion && !cerrado && <p className="apagado">Se registran durante la atención: al iniciarla se abre el primero que falta.</p>}
      <Consulta consulta={pasos} cargando="Cargando pasos…" error="No fue posible cargar los pasos.">
        {(hechos) => (
          <ol className="servicio-pasos">
            {definicion.map((p) => {
              const hecho = hechos.find((h) => h.paso_codigo === p.codigo)
              const estado = hecho ? 'hecho' : p.obligatorio ? 'falta' : 'opcional'
              return (
                <li key={p.codigo} className="servicio-paso" data-estado={estado}>
                  <span className="servicio-paso-punto" aria-hidden="true">
                    {hecho && <Icono nombre="check" size={12} />}
                  </span>
                  <Paso
                    servicioId={servicio.id}
                    paso={p}
                    datos={hecho?.datos}
                    editable={enAtencion}
                    abierto={abierto === p.codigo}
                    onAbrir={(v) => onAbrir(v ? p.codigo : null)}
                    onGuardado={() => onGuardado(p.codigo)}
                  />
                </li>
              )
            })}
          </ol>
        )}
      </Consulta>
    </section>
  )
}

/** Un campo del paso como lo lee una persona: «valoracion_clinica» → «Valoracion clinica». */
function rotuloCampo(campo: string): string {
  return campo.charAt(0).toUpperCase() + campo.slice(1).replace(/_/g, ' ')
}

function Paso({
  servicioId,
  paso,
  datos,
  editable,
  abierto,
  onAbrir,
  onGuardado,
}: {
  servicioId: string
  paso: PasoTipoRead
  datos?: Record<string, unknown>
  editable: boolean
  abierto: boolean
  onAbrir: (abierto: boolean) => void
  onGuardado: () => void
}) {
  const completar = useCompletarPaso(servicioId)
  const campos = paso.campos ?? []
  // Lo que el paso acepta sin exigir (el peso de una desparasitación): su nombre lo da la API.
  const opcionales = paso.opcionales ?? []
  const rotulo = (campo: string) => opcionales.find((o) => o.campo === campo)?.nombre ?? rotuloCampo(campo)

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const d = new FormData(e.currentTarget)
    const valores = Object.fromEntries(
      [...campos, ...opcionales.map((o) => o.campo)].map((c) => [c, String(d.get(c) ?? '').trim()]),
    )
    completar.mutate({ paso: paso.codigo, datos: valores }, { onSuccess: onGuardado })
  }

  return (
    <div className="servicio-paso-cuerpo">
      <div className="servicio-paso-cabeza">
        <strong>{paso.nombre}</strong>
        <span className="servicio-paso-estado">{datos ? 'Registrado' : paso.obligatorio ? 'Obligatorio' : 'Opcional'}</span>
        {editable && !abierto && (
          <button className="btn btn-secundario" type="button" onClick={() => onAbrir(true)} aria-label={`${datos ? 'Editar' : 'Registrar'} ${paso.nombre}`}>
            {datos ? 'Editar' : 'Registrar'}
          </button>
        )}
      </div>
      {datos && !abierto && Object.keys(datos).length > 0 && (
        <dl className="servicio-paso-datos">
          {Object.entries(datos).map(([k, v]) => (
            <div key={k}>
              <dt>{rotulo(k)}</dt>
              <dd>{String(v)}</dd>
            </div>
          ))}
        </dl>
      )}
      {abierto && (
        <form className="formulario servicio-paso-formulario" onSubmit={guardar} aria-label={`Paso ${paso.nombre}`}>
          {campos.length === 0 && opcionales.length === 0 && (
            <p className="apagado ancho">Este paso no pide datos: guárdalo para marcarlo hecho.</p>
          )}
          {campos.map((c) => (
            <label key={c} className="campo ancho">
              <span>{rotuloCampo(c)}</span>
              <textarea className="input" name={c} rows={3} required defaultValue={datos ? String(datos[c] ?? '') : ''} />
            </label>
          ))}
          {opcionales.map((o) => (
            <label key={o.campo} className="campo">
              <span>
                {o.nombre} <span className="campo-opcional">(opcional)</span>
              </span>
              <input
                className="input"
                name={o.campo}
                inputMode={o.numerico ? 'decimal' : undefined}
                defaultValue={datos ? String(datos[o.campo] ?? '').replace('.', ',') : ''}
              />
            </label>
          ))}
          {completar.isError && (
            <p className="error ancho" role="alert">
              {mensajeError(completar.error, 'No fue posible guardar el paso.')}
            </p>
          )}
          <div className="acciones ancho">
            <button className="btn btn-primario" type="submit" disabled={completar.isPending}>
              Guardar paso
            </button>
            <button className="btn btn-plano" type="button" onClick={() => onAbrir(false)}>
              Cancelar
            </button>
          </div>
        </form>
      )}
    </div>
  )
}

/** Lo que la atención deja para después: la lista y, al pedirlo, el formulario para añadir uno. */
function PendientesServicio({ servicio }: { servicio: ServicioRead }) {
  const pendientes = usePendientes({ servicio_id: servicio.id })
  const crear = useCrearPendiente(servicio.id)
  const [agregando, setAgregando] = useState(false)
  const [descripcion, setDescripcion] = useState('')
  const [requiere, setRequiere] = useState(true)

  return (
    <section className="servicio-bloque" aria-labelledby="pendientes-titulo">
      <div className="servicio-bloque-cabeza">
        <h3 id="pendientes-titulo" className="servicio-bloque-titulo">
          Pendientes derivados
        </h3>
        {!agregando && (
          <button className="btn btn-secundario" type="button" onClick={() => setAgregando(true)}>
            <Icono nombre="mas" size={16} />
            Agregar pendiente
          </button>
        )}
      </div>
      <Consulta
        consulta={pendientes}
        cargando="Cargando pendientes…"
        error="No fue posible cargar los pendientes."
        vacio="Esta atención no dejó pendientes. Si queda algo para después (un control, un examen), agrégalo aquí."
        estaVacio={(d) => d.length === 0}
      >
        {(d) => (
          <ul className="servicio-pendientes">
            {d.map((p) => (
              <li key={p.id}>
                <span>{p.descripcion}</span>
                <Distintivo dominio="pendiente" valor={p.estado} />
              </li>
            ))}
          </ul>
        )}
      </Consulta>
      {agregando && (
        <form
          className="formulario"
          aria-label="Nuevo pendiente"
          onSubmit={(e) => {
            e.preventDefault()
            crear.mutate(
              { descripcion: descripcion.trim(), requiere_autorizacion: requiere },
              {
                onSuccess: () => {
                  setDescripcion('')
                  setAgregando(false)
                },
              },
            )
          }}
        >
          <label className="campo ancho">
            <span>Qué queda pendiente</span>
            <input
              className="input"
              value={descripcion}
              onChange={(e) => setDescripcion(e.target.value)}
              placeholder="Ej.: control en 15 días, examen de sangre"
              required
              minLength={3}
            />
          </label>
          <label className="acciones ancho">
            <input type="checkbox" checked={requiere} onChange={(e) => setRequiere(e.target.checked)} />
            Requiere autorización de la familia
          </label>
          {crear.isError && (
            <p className="error ancho" role="alert">
              {mensajeError(crear.error, 'No fue posible crear el pendiente.')}
            </p>
          )}
          <div className="acciones ancho">
            <button className="btn btn-secundario" type="submit" disabled={crear.isPending}>
              Guardar pendiente
            </button>
            <button className="btn btn-plano" type="button" onClick={() => setAgregando(false)}>
              Cancelar
            </button>
          </div>
        </form>
      )}
    </section>
  )
}

/**
 * 6.5-11 Las autorizaciones que pide el servicio (unidad 7, composición decidida con el usuario
 * el 2026-12-11): una fila por cada una, con quién, cuándo y por qué medio, o los botones para
 * registrarla mientras el servicio la espera. La de la familia la registra quien agenda; la del
 * profesional, el médico.
 */
function AutorizacionesServicio({ servicio: s }: { servicio: ServicioRead }) {
  const { usuario } = useAuth()
  const [modal, setModal] = useState<'familia-si' | 'familia-no' | 'profesional-no' | null>(null)
  const autorizar = useAutorizar(s.id)
  if (!s.requiere_autorizacion && !s.pide_autorizacion_familia) return null
  // Emitir la remisión es la autorización, y la da Atención, no un profesional (unidad 72b, parte 4).
  if (s.tipo === 'aliada') return null
  const espera = s.estado === 'pendiente_autorizacion'
  // Lo agendado antes de la unidad 7 puede seguir esperando la del profesional sin estar «por
  // autorizar»: el médico la da mientras el servicio no esté cerrado.
  const abierto = !['completado', 'cancelado', 'no_autorizado'].includes(s.estado)
  const agenda = puede(usuario, 'agendar')
  const clinico = puede(usuario, 'clinico')
  const cerrar = () => setModal(null)

  return (
    <section className="servicio-bloque" aria-labelledby="autorizaciones-titulo">
      <h3 id="autorizaciones-titulo" className="servicio-bloque-titulo">
        Autorizaciones
      </h3>
      <ul className="servicio-pendientes servicio-autorizaciones">
        <li>
          <span>Familia</span>
          <span className="servicio-autorizacion">
            {!s.pide_autorizacion_familia ? (
              <span className="apagado">No la pide este tipo</span>
            ) : s.familia_autorizo_en ? (
              <Insignia tono="ok">
                Autorizó el {fechaCorta(diaISO(s.familia_autorizo_en))}, {medioEnPalabras(s.familia_autorizo_medio)}
              </Insignia>
            ) : espera ? (
              <>
                <Insignia tono="alerta" icono="llave">
                  Falta
                </Insignia>
                {agenda && (
                  <>
                    <button className="btn btn-suave" type="button" aria-label="Registrar la autorización de la familia" onClick={() => setModal('familia-si')}>
                      Registrar
                    </button>
                    <button className="btn btn-plano" type="button" aria-label="La familia no lo autorizó" onClick={() => setModal('familia-no')}>
                      No autorizó
                    </button>
                  </>
                )}
              </>
            ) : (
              <span className="apagado">Sin registrar</span>
            )}
          </span>
        </li>
        <li>
          <span>Profesional</span>
          <span className="servicio-autorizacion">
            {!s.requiere_autorizacion ? (
              <span className="apagado">No la pide este tipo</span>
            ) : s.autorizado ? (
              <Insignia tono="ok">{s.autorizado_en ? `Autorizó el ${fechaCorta(diaISO(s.autorizado_en))}` : 'Autorizó'}</Insignia>
            ) : abierto ? (
              <>
                <Insignia tono="alerta" icono="llave">
                  Falta
                </Insignia>
                {clinico && (
                  <button className="btn btn-suave" type="button" aria-label="Autorizar como profesional" disabled={autorizar.isPending} onClick={() => autorizar.mutate()}>
                    Autorizar
                  </button>
                )}
                {clinico && espera && (
                  <button className="btn btn-plano" type="button" aria-label="No autorizar como profesional" onClick={() => setModal('profesional-no')}>
                    No autorizar
                  </button>
                )}
              </>
            ) : (
              <span className="apagado">Sin registrar</span>
            )}
          </span>
        </li>
      </ul>
      {autorizar.isError && (
        <p className="error" role="alert">
          {mensajeError(autorizar.error, 'No fue posible autorizar.')}
        </p>
      )}
      <RespuestaFamiliaModal servicio={s} aprobado={modal === 'familia-si'} abierto={modal === 'familia-si' || modal === 'familia-no'} onCerrar={cerrar} />
      <NoAutorizarModal servicio={s} abierto={modal === 'profesional-no'} onCerrar={cerrar} />
    </section>
  )
}

/** Lo que el backend deja cambiar de las indicaciones: la cita que aún no empieza (`SIN_EMPEZAR`). */
const SIN_EMPEZAR: readonly EstadoServicio[] = ['solicitado', 'pendiente_autorizacion', 'autorizado', 'agendado', 'confirmado', 'reprogramado']

/**
 * 6.5-13 Lo que se habla con la familia de esta cita (unidad 9b): si la confirmó, con cuándo y por
 * dónde, y las indicaciones que ella lee en el portal. Las dos filas de «Autorizaciones», una por
 * cosa. De una remisión, solo las indicaciones, ya emitida: la cita la da la aliada.
 */
function CitaConLaFamilia({ servicio: s }: { servicio: ServicioRead }) {
  const { usuario } = useAuth()
  const [modal, setModal] = useState<'confirmar' | 'indicaciones' | null>(null)
  const estado = s.estado as EstadoServicio
  const abierta = SIN_EMPEZAR.includes(estado)
  const programada = estado === 'agendado'
  // Lo que el backend no confirma: la cita cuya hora ya pasó.
  const aTiempo = s.programado_para !== null && new Date(s.programado_para) > new Date()
  const deAliada = s.tipo === 'aliada'
  if ((deAliada && estado === 'solicitado') || !(abierta || s.confirmado_en || s.indicaciones)) return null
  const agenda = puede(usuario, 'agendar')
  const cerrar = () => setModal(null)

  return (
    <section className="servicio-bloque" aria-labelledby="cita-familia-titulo">
      <h3 id="cita-familia-titulo" className="servicio-bloque-titulo">
        La cita con la familia
      </h3>
      <ul className="servicio-pendientes servicio-autorizaciones">
        {!deAliada && (programada || s.confirmado_en) && (
          <li>
            <span>Confirmación</span>
            <span className="servicio-autorizacion">
              {s.confirmado_en ? (
                <Insignia tono="ok">
                  Confirmó el {fechaCorta(diaISO(s.confirmado_en))}, {medioEnPalabras(s.confirmado_medio)}
                </Insignia>
              ) : (
                <>
                  <span className="apagado">Sin confirmar</span>
                  {agenda && aTiempo && (
                    <button className="btn btn-suave" type="button" aria-label="Registrar que la familia confirmó" onClick={() => setModal('confirmar')}>
                      Registrar
                    </button>
                  )}
                </>
              )}
            </span>
          </li>
        )}
        <li>
          <span>Indicaciones</span>
          <span className="servicio-autorizacion">
            <span className={s.indicaciones ? 'servicio-indicaciones' : 'apagado'}>{s.indicaciones ?? 'Ninguna'}</span>
            {agenda && abierta && (
              <button className="btn btn-plano" type="button" aria-label={`${s.indicaciones ? 'Cambiar' : 'Escribir'} las indicaciones para la familia`} onClick={() => setModal('indicaciones')}>
                {s.indicaciones ? 'Cambiar' : 'Escribir'}
              </button>
            )}
          </span>
        </li>
      </ul>
      <ConfirmacionModal servicio={s} abierto={modal === 'confirmar'} onCerrar={cerrar} />
      {/* Se monta al abrir: el campo arranca con las indicaciones de ahora, no con las de antes. */}
      {modal === 'indicaciones' && <IndicacionesModal servicio={s} onCerrar={cerrar} />}
    </section>
  )
}

/** La familia confirmó, y por dónde lo dijo. */
function ConfirmacionModal({ servicio, abierto, onCerrar }: { servicio: ServicioRead; abierto: boolean; onCerrar: () => void }) {
  const confirmar = useConfirmar(servicio.id)

  function cerrar() {
    confirmar.reset()
    onCerrar()
  }

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const medio = String(new FormData(e.currentTarget).get('medio')) as MedioDelEquipo
    confirmar.mutate({ medio, programado_para: servicio.programado_para }, { onSuccess: cerrar })
  }

  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => {
        if (!v) cerrar()
      }}
      titulo="La familia confirmó la cita"
      descripcion={`La cita${servicio.programado_para ? ` del ${fechaCortaConDia(diaISO(servicio.programado_para))} a las ${hora(servicio.programado_para)}` : ''} queda Confirmada. Si después cambia de fecha, hay que confirmarla otra vez.`}
      pie={
        <button className="btn btn-primario" type="submit" form="confirmar-cita" disabled={confirmar.isPending}>
          Registrar confirmación
        </button>
      }
    >
      <form id="confirmar-cita" className="formulario" onSubmit={guardar}>
        <label className="campo">
          <span>Por dónde respondió</span>
          <select className="input" name="medio" required defaultValue="whatsapp">
            {MEDIOS_DEL_EQUIPO.map(([codigo, nombre]) => (
              <option key={codigo} value={codigo}>
                {nombre}
              </option>
            ))}
          </select>
        </label>
        {confirmar.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(confirmar.error, 'No fue posible registrar la confirmación.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

/** Lo que la familia debe saber de su cita. No son las observaciones, que son del equipo. */
function IndicacionesModal({ servicio, onCerrar }: { servicio: ServicioRead; onCerrar: () => void }) {
  const id = useId()
  const poner = useIndicaciones(servicio.id)
  const [texto, setTexto] = useState(servicio.indicaciones ?? '')

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    poner.mutate({ indicaciones: texto.trim() || null }, { onSuccess: onCerrar })
  }

  return (
    <Modal
      abierto
      onCambio={(v) => {
        if (!v) onCerrar()
      }}
      titulo="Indicaciones para la familia"
      descripcion="Salen en su cita del portal, si la familia tiene acceso. Las notas para el equipo van en las observaciones."
      pie={
        <button className="btn btn-primario" type="submit" form="indicaciones-cita" disabled={poner.isPending}>
          Guardar indicaciones
        </button>
      }
    >
      <form id="indicaciones-cita" className="formulario" onSubmit={guardar}>
        {/* La ayuda, fuera de la etiqueta: dentro se leería como parte del nombre del campo. */}
        <div className="campo ancho">
          <label htmlFor={`${id}-texto`}>Indicaciones</label>
          <textarea id={`${id}-texto`} className="input" rows={3} maxLength={300} value={texto} onChange={(e) => setTexto(e.target.value)} aria-describedby={`${id}-ayuda`} />
          <small id={`${id}-ayuda`} className="campo-ayuda">
            Hasta 300 caracteres. Vacías, la cita queda sin indicaciones.
          </small>
        </div>
        {poner.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(poner.error, 'No fue posible guardar las indicaciones.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

/** La respuesta de la familia: por dónde la dio y, si dijo que no, por qué. */
function RespuestaFamiliaModal({
  servicio,
  aprobado,
  abierto,
  onCerrar,
}: {
  servicio: ServicioRead
  aprobado: boolean
  abierto: boolean
  onCerrar: () => void
}) {
  const responder = useAutorizacionFamilia(servicio.id)
  const [motivo, setMotivo] = useState('')

  // Al guardar también se vacía: Radix no avisa cuando el modal se cierra desde fuera, y sin esto
  // la siguiente vez abriría con lo de antes y el botón encendido.
  function cerrar() {
    responder.reset()
    setMotivo('')
    onCerrar()
  }

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const d = new FormData(e.currentTarget)
    responder.mutate(
      { aprobado, medio: String(d.get('medio')) as MedioDelEquipo, motivo: aprobado ? undefined : motivo.trim() },
      { onSuccess: cerrar },
    )
  }

  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => {
        if (!v) cerrar()
      }}
      titulo={aprobado ? 'La familia lo autorizó' : 'La familia no lo autorizó'}
      descripcion={
        aprobado
          ? 'Queda registrado con quién y cuándo. Si era la última autorización, se programa en su fecha propuesta si aún cabe.'
          : 'El servicio queda No autorizado, con el motivo que escribas.'
      }
      pie={
        <button className={`btn ${aprobado ? 'btn-primario' : 'btn-peligro'}`} type="submit" form="respuesta-familia" disabled={(!aprobado && !motivoValido(motivo)) || responder.isPending}>
          {aprobado ? 'Registrar autorización' : 'Registrar que no lo autorizó'}
        </button>
      }
    >
      <form id="respuesta-familia" className="formulario" onSubmit={guardar}>
        <label className="campo">
          <span>Por dónde respondió</span>
          <select className="input" name="medio" required defaultValue="whatsapp">
            {MEDIOS_DEL_EQUIPO.map(([codigo, nombre]) => (
              <option key={codigo} value={codigo}>
                {nombre}
              </option>
            ))}
          </select>
        </label>
        {!aprobado && <CampoMotivo etiqueta="Por qué no lo autorizó" valor={motivo} onCambio={setMotivo} />}
        {responder.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(responder.error, 'No fue posible registrar la respuesta de la familia.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

/** El no del profesional, con su motivo. */
function NoAutorizarModal({ servicio, abierto, onCerrar }: { servicio: ServicioRead; abierto: boolean; onCerrar: () => void }) {
  const negar = useNoAutorizar(servicio.id)
  const [motivo, setMotivo] = useState('')

  function cerrar() {
    negar.reset()
    setMotivo('')
    onCerrar()
  }

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    negar.mutate({ motivo: motivo.trim() }, { onSuccess: cerrar })
  }

  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => {
        if (!v) cerrar()
      }}
      titulo="No autorizar el servicio"
      descripcion="El servicio queda No autorizado, con el motivo que escribas."
      pie={
        <button className="btn btn-peligro" type="submit" form="no-autorizar" disabled={!motivoValido(motivo) || negar.isPending}>
          No autorizar
        </button>
      }
    >
      <form id="no-autorizar" className="formulario" onSubmit={guardar}>
        <CampoMotivo etiqueta="Motivo" valor={motivo} onCambio={setMotivo} />
        {negar.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(negar.error, 'No fue posible registrar que no se autoriza.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

/**
 * Programar en una franja con cupo una solicitud (unidad 8b) o lo autorizado cuya fecha propuesta
 * ya no se podía (unidad 7). Si el tipo pide la autorización de la familia y no la tiene, pregunta
 * si ya la dio y por dónde, como al agendar.
 */
function ProgramarModal({ servicio, abierto, onCerrar }: { servicio: ServicioRead; abierto: boolean; onCerrar: () => void }) {
  const programar = useProgramar(servicio.id)
  const [dia, setDia] = useState(hoyISO())
  const [inicio, setInicio] = useState('')
  const [autorizacion, setAutorizacion] = useState<MedioDelEquipo | ''>('')
  const pideFamilia = servicio.pide_autorizacion_familia && !servicio.familia_autorizo_en
  const solicitud = servicio.estado === 'solicitado'
  const campoDia = useRef<HTMLInputElement>(null)
  // El plan tiene que cubrirla el día en que se programa, no el día en que se pidió (unidad 13).
  const para = paraElPlan(dia, inicio)
  const elegibilidad = useElegibilidad(
    abierto && para ? { familia_id: servicio.familia_id, mascota_id: servicio.mascota_id ?? undefined, tipo_codigo: servicio.tipo_codigo, para } : null,
  )
  const plan = elegibilidad.data
  const noPuede = plan?.elegible === false

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!inicio) return
    programar.mutate(
      { inicio, autorizacion_familia: pideFamilia && autorizacion ? { medio: autorizacion } : undefined },
      { onSuccess: onCerrar, onError: () => void elegibilidad.refetch() },
    )
  }

  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => {
        if (!v) {
          programar.reset()
          setInicio('')
          onCerrar()
        }
      }}
      titulo="Programar servicio"
      descripcion={
        solicitud
          ? 'Elige una franja con cupo. Al guardarla se cierra la tarea de la solicitud.'
          : 'Su fecha propuesta ya no se podía. Acuerda otra con la familia: al guardarla queda programado y se cierra su tarea.'
      }
      pie={
        <button
          className="btn btn-primario"
          type="submit"
          form="programar"
          disabled={!inicio || !respondio(elegibilidad) || noPuede || programar.isPending}
        >
          Programar
        </button>
      }
    >
      <form id="programar" className="formulario" onSubmit={guardar}>
        <SelectorFranja
          ciudad={servicio.ciudad}
          tipo={servicio.tipo_codigo}
          dia={dia}
          onDia={setDia}
          inicio={inicio}
          onInicio={setInicio}
          sinFranjas={noPuede && !inicio}
          campoDia={campoDia}
          aviso={
            elegibilidad.isError ? (
              <PlanSinRespuesta
                error={elegibilidad.error}
                onReintentar={() => {
                  void elegibilidad.refetch()
                  campoDia.current?.focus()
                }}
              />
            ) : plan ? (
              <AvisoDelPlan
                tono={plan.elegible ? 'ok' : plan.desde ? 'alerta' : 'error'}
                texto={plan.aviso}
                dia={dia}
                desde={plan.desde}
                onDesde={(nuevo) => {
                  setDia(nuevo)
                  setInicio('')
                  campoDia.current?.focus()
                }}
              />
            ) : null
          }
        />
        {solicitud && pideFamilia && (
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
        {programar.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(programar.error, 'No fue posible programar.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

/** La solicitud que TIMU no cubre: queda No autorizado con su motivo y se cierra su tarea. */
function RechazarModal({ servicio, abierto, onCerrar }: { servicio: ServicioRead; abierto: boolean; onCerrar: () => void }) {
  const rechazar = useRechazar(servicio.id)
  const [motivo, setMotivo] = useState('')

  function cerrar() {
    rechazar.reset()
    setMotivo('')
    onCerrar()
  }

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    rechazar.mutate({ motivo: motivo.trim() }, { onSuccess: cerrar })
  }

  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => {
        if (!v) cerrar()
      }}
      titulo="Rechazar la solicitud"
      descripcion="Queda como No autorizado y se cierra su tarea. Di por qué."
      pie={
        <button className="btn btn-peligro" type="submit" form="rechazar-solicitud" disabled={!motivoValido(motivo) || rechazar.isPending}>
          Rechazar
        </button>
      }
    >
      <form id="rechazar-solicitud" className="formulario" onSubmit={guardar}>
        <CampoMotivo etiqueta="Motivo" valor={motivo} onCambio={setMotivo} />
        {rechazar.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(rechazar.error, 'No fue posible rechazar la solicitud.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

/**
 * Mover una cita a otra franja. Una cita gasta el cupo del mes en que cae: antes de moverla se dice cuál gasta y
 * cuál libera, y a un mes gastado se mueve diciéndolo, porque si TIMU cambia la visita la familia no pierde su
 * consulta (unidad 13, decidido con el usuario el 2026-12-25). Sin cobertura ese día, no se mueve.
 */
function ReprogramarModal({ servicio, onCerrar }: { servicio: ServicioRead; onCerrar: () => void }) {
  const reprogramar = useReprogramar(servicio.id)
  // Se abre en el día de la cita: hoy sería ya otro cupo, sin haber elegido nada.
  const suDia = servicio.programado_para ? diaISO(servicio.programado_para) : ''
  const [dia, setDia] = useState(suDia > hoyISO() ? suDia : hoyISO())
  const [inicio, setInicio] = useState('')
  const [motivo, setMotivo] = useState('')
  const campoDia = useRef<HTMLInputElement>(null)
  const mover = useAvisoAlReprogramar(servicio.id, paraElPlan(dia, inicio))
  const sinCupo = mover.data?.sin_cupo ?? false
  const noPuede = mover.data?.puede === false && !sinCupo

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    reprogramar.mutate(
      { inicio, motivo: motivo.trim(), aunque_sin_cupo: sinCupo || undefined },
      // Si no se pudo, puede que el cupo se gastara con la ventana abierta: el aviso lo dice y deja seguir.
      { onSuccess: onCerrar, onError: () => void mover.refetch() },
    )
  }

  return (
    <Modal
      abierto
      onCambio={(v) => !v && onCerrar()}
      titulo="Reprogramar servicio"
      descripcion="Acuerda la nueva fecha con la familia antes de guardarla."
      pie={
        <button
          className="btn btn-primario"
          type="submit"
          form="reprogramar"
          disabled={!inicio || !motivoValido(motivo) || !respondio(mover) || noPuede || reprogramar.isPending}
        >
          {sinCupo ? 'Reprogramar sin cupo' : 'Reprogramar'}
        </button>
      }
    >
      <form id="reprogramar" className="formulario" onSubmit={guardar}>
        <SelectorFranja
          ciudad={servicio.ciudad}
          tipo={servicio.tipo_codigo}
          dia={dia}
          onDia={setDia}
          inicio={inicio}
          onInicio={setInicio}
          sinFranjas={noPuede && !inicio}
          campoDia={campoDia}
          aviso={
            mover.isError ? (
              <PlanSinRespuesta
                error={mover.error}
                onReintentar={() => {
                  void mover.refetch()
                  campoDia.current?.focus()
                }}
              />
            ) : mover.data?.aviso ? (
              <AvisoDelPlan
                tono={mover.data.puede ? 'info' : sinCupo || mover.data.desde ? 'alerta' : 'error'}
                texto={mover.data.aviso}
                dia={dia}
                desde={sinCupo ? null : mover.data.desde}
                onDesde={(nuevo) => {
                  setDia(nuevo)
                  setInicio('')
                  campoDia.current?.focus()
                }}
              />
            ) : null
          }
        />
        <CampoMotivo etiqueta="Motivo" valor={motivo} onCambio={setMotivo} />
        {reprogramar.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(reprogramar.error, 'No fue posible reprogramar.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

function CancelarModal({ servicio, abierto, onCerrar }: { servicio: ServicioRead; abierto: boolean; onCerrar: () => void }) {
  const cambiar = useCambiarEstadoServicio(servicio.id)
  const solicitud = servicio.estado === 'solicitado'
  // También en una solicitud: no tiene fecha y el aviso de la casilla no aplica, pero una regla de
  // Administración puede escribirle a la familia (IP-32, unidad 9d).
  const aviso = useAvisoAlCancelar(servicio.id, abierto)
  const preguntando = aviso.isPending
  const [motivo, setMotivo] = useState('')
  // Marcada por defecto: quitarla es para lo que la familia no debe recibir (un duplicado del equipo).
  const [avisar, setAvisar] = useState(true)
  const idAviso = useId()
  const aplica = aviso.data?.aplica === true
  const puede = aplica && aviso.data?.puede === true
  const reglas = aviso.data?.reglas ?? []
  const queda = solicitud ? 'La solicitud queda cancelada y se cierra su tarea.' : 'El cupo se libera.'

  function cerrar() {
    cambiar.reset()
    setMotivo('')
    setAvisar(true)
    onCerrar()
  }

  function guardar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    cambiar.mutate({ estado: 'cancelado', motivo: motivo.trim(), avisar_familia: puede && avisar }, { onSuccess: cerrar })
  }

  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => {
        if (!v) cerrar()
      }}
      // El aviso sale solo si la API dice que puede (plantilla aprobada y número conectado). Si no
      // aplica, el texto no promete nada (problema de diseño 16); si aplica y no puede, la casilla
      // gris dice por qué (unidad 8b-2, decidido con el usuario el 2026-12-15).
      titulo={solicitud ? 'Cancelar la solicitud' : 'Cancelar servicio'}
      // Mientras pregunta, o si no pudo, solo lo que es verdad en cualquier caso.
      descripcion={
        reglas.length > 0
          ? `${queda} ${leEscriben(reglas)}`
          : aplica || !aviso.data
            ? queda
            : `${queda} La plataforma no le avisa a la familia, avísale tú si hace falta.`
      }
      pie={
        <button className="btn btn-peligro" type="submit" form="cancelar-servicio" disabled={!motivoValido(motivo) || preguntando || cambiar.isPending}>
          Confirmar cancelación
        </button>
      }
    >
      <form id="cancelar-servicio" className="formulario" onSubmit={guardar}>
        <CampoMotivo etiqueta="Motivo de la cancelación" valor={motivo} onCambio={setMotivo} filas={3} />
        {aplica && (
          <div className="campo ancho">
            <label className="acciones">
              <input
                type="checkbox"
                checked={puede && avisar}
                disabled={!puede}
                aria-describedby={`${idAviso}-ayuda`}
                onChange={(e) => setAvisar(e.target.checked)}
              />
              <span>Avisar a la familia por WhatsApp</span>
            </label>
            <small id={`${idAviso}-ayuda`} className="campo-ayuda">
              {!puede
                ? POR_QUE_NO_SALE[aviso.data?.por_que ?? 'sin_numero']
                : avisar
                  ? 'Se le envía el aviso de la cita cancelada, sin el motivo.'
                  : reglas.length > 0
                    ? 'Este aviso no sale. El de la regla sale igual.'
                    : 'No se le avisa. Avísale tú si hace falta.'}
            </small>
          </div>
        )}
        {cambiar.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(cambiar.error, 'No fue posible cancelar.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

/** Las reglas de Administración que le escriben a la familia al cancelar: salen sin la casilla. */
const leEscriben = (reglas: string[]) =>
  reglas.length === 1 ? `La regla «${reglas[0]}» le escribe a la familia.` : `Las reglas ${reglas.map((r) => `«${r}»`).join(' y ')} le escriben a la familia.`

const POR_QUE_NO_SALE: Record<NonNullable<AvisoAlCancelarRead['por_que']>, string> = {
  sin_numero: 'No sale porque no hay un número de WhatsApp conectado. Avísale tú si hace falta.',
  sin_plantilla: 'No sale porque su plantilla aún no está aprobada. Avísale tú si hace falta.',
}

const MINIMO_MOTIVO = 3

const motivoValido = (motivo: string) => motivo.trim().length >= MINIMO_MOTIVO

/**
 * El motivo de un cambio de estado, igual en los cinco modales de la ficha (decidido con el usuario
 * el 2026-12-15): la pista dice cuánto pide y el botón se apaga hasta cumplirlo, nunca el globo del
 * navegador.
 */
function CampoMotivo({
  etiqueta,
  valor,
  onCambio,
  filas = 2,
}: {
  etiqueta: string
  valor: string
  onCambio: (v: string) => void
  filas?: number
}) {
  const id = useId()
  return (
    <div className="campo ancho">
      <label htmlFor={`${id}-motivo`}>{etiqueta}</label>
      <textarea
        id={`${id}-motivo`}
        className="input"
        name="motivo"
        rows={filas}
        maxLength={255}
        aria-required="true"
        aria-describedby={`${id}-ayuda`}
        value={valor}
        onChange={(e) => onCambio(e.target.value)}
      />
      <small id={`${id}-ayuda`} className="campo-ayuda">
        Al menos {MINIMO_MOTIVO} caracteres.
      </small>
    </div>
  )
}
