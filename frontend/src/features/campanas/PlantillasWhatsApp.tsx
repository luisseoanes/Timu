import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { Consulta } from '@/components/Consulta'
import { Icono } from '@/components/Icono'
import { Modal } from '@/components/Modal'
import { mensajeError } from '@/lib/errores'
import { NOMBRE_LINEA } from '@/lib/whatsapp'
import type { PlantillaWhatsAppRead } from '@/types'

import {
  useConexionWhatsApp,
  useCrearPlantillaWhatsApp,
  useEnviarAMeta,
  useEstadoPlantilla,
  usePlantillasWhatsApp,
  useSincronizarPlantillas,
} from './api'

// Los valores son los del backend (core/enums.py): CategoriaPlantilla y EstadoAprobacionPlantilla.
const CATEGORIAS: Record<string, string> = { utility: 'Servicio', marketing: 'Promoción', authentication: 'Verificación' }
const APROBACION: Record<string, string> = {
  borrador: 'Borrador',
  enviada: 'Enviada a Meta',
  aprobada: 'Aprobada',
  rechazada: 'Rechazada',
  pausada: 'Pausada',
}

/** Las variables del texto ({{1}}, {{2}}…), sin repetir y en su orden: así las pide Meta. */
function variablesDe(cuerpo: string): string[] {
  const numeros = [...cuerpo.matchAll(/\{\{(\d+)\}\}/g)].map((m) => Number(m[1]))
  return [...new Set(numeros)].sort((a, b) => a - b).map(String)
}

/**
 * Qué pasa con el texto que ya hay al escribir otro (IP-34, unidad 9d). Meta guarda uno por plantilla:
 * desde que recibe el nuevo y hasta que lo aprueba, no sale ninguno. Solo habla del que está en uso si
 * hay uno de verdad saliendo.
 */
function queDeLaAnterior(editando: PlantillaWhatsAppRead, todas: PlantillaWhatsAppRead[], conectado: boolean): string {
  const suyas = todas.filter((p) => p.nombre === editando.nombre && p.idioma === editando.idioma)
  const enUso = suyas.find((p) => p.activa && p.estado_aprobacion === 'aprobada')
  if (!conectado) return enUso ? 'Sigue en uso el de ahora hasta que marques el nuevo como aprobado.' : 'Pasa a usarse cuando lo marques como aprobado.'
  const enRevision = enUso && suyas.some((p) => p.version > enUso.version && ['enviada', 'rechazada', 'pausada'].includes(p.estado_aprobacion))
  return enUso && !enRevision
    ? 'El que está en uso sigue saliendo hasta que envíes el nuevo a Meta. Desde entonces y hasta que lo apruebe, esta plantilla no sale.'
    : 'Esta plantilla no sale hasta que lo envíes a Meta y lo apruebe.'
}

export function PlantillasWhatsApp() {
  const plantillas = usePlantillasWhatsApp()
  const crear = useCrearPlantillaWhatsApp()
  const estado = useEstadoPlantilla()
  // Unidad 63: con WhatsApp conectado a 360dialog, la plantilla se envía a Meta desde aquí y su
  // aprobación llega sola; sin conexión, la marca una persona.
  const conexion = useConexionWhatsApp().data
  const conectado = conexion?.conectado === true
  const enviar = useEnviarAMeta()
  const sincronizar = useSincronizarPlantillas()
  const [nueva, setNueva] = useState(false)
  // El Inicio del administrador pide registrar una plantilla que citan las reglas
  // (`?nueva=<código>&titulo=<nombre>`): la ventana se abre con esos dos campos ya puestos.
  const [params, setParams] = useSearchParams()
  const pedida = params.get('nueva')
  // Editar el texto es registrar la versión siguiente: Meta vuelve a revisarla.
  const [editando, setEditando] = useState<PlantillaWhatsAppRead | null>(null)
  const abierta = nueva || pedida !== null || editando !== null
  const fallo = estado.isError ? estado.error : enviar.isError ? enviar.error : sincronizar.isError ? sincronizar.error : null

  function cerrar() {
    crear.reset()
    setNueva(false)
    setEditando(null)
    if (pedida !== null) {
      const sin = new URLSearchParams(params)
      sin.delete('nueva')
      sin.delete('titulo')
      setParams(sin, { replace: true })
    }
  }

  return (
    <section className="tarjeta">
      <div className="tarjeta-cabeza">
        <h2>Plantillas de WhatsApp</h2>
        <div className="acciones">
          {conectado && (
            <button className="btn btn-plano" type="button" onClick={() => sincronizar.mutate()} disabled={sincronizar.isPending}>
              Sincronizar con Meta
            </button>
          )}
          <button className="btn btn-suave" type="button" onClick={() => setNueva(true)}>
            <Icono nombre="mas" size={16} /> Nueva plantilla
          </button>
        </div>
      </div>
      <p className="campana-nota campana-intro">
        {conectado && conexion
          ? `Meta aprueba cada plantilla antes de que se pueda usar. Envíala a revisión desde aquí: su decisión llega sola cada hora, o al sincronizar, y la versión aprobada más reciente pasa a ser la que se envía. Desde que envías un texto editado y hasta que lo aprueba, esa plantilla no sale. Cada número de TIMU es una cuenta de Meta distinta: las plantillas se registran y salen por el WhatsApp de ${NOMBRE_LINEA[conexion.linea_de_avisos]}.`
          : 'Meta aprueba cada plantilla antes de que se pueda usar. Registra aquí el estado que muestra el administrador de WhatsApp: al marcar como aprobada la versión más reciente, pasa a ser la que se usa. Sin un número conectado, los mensajes no salen.'}
      </p>
      {sincronizar.isSuccess && (
        <p className="aviso-ok" role="status">
          {sincronizar.data.actualizadas === 0
            ? 'Ninguna plantilla cambió de estado en Meta.'
            : `${sincronizar.data.actualizadas} ${sincronizar.data.actualizadas === 1 ? 'plantilla cambió' : 'plantillas cambiaron'} de estado.`}
        </p>
      )}
      {fallo && (
        <p className="error" role="alert">
          {mensajeError(fallo, 'No fue posible cambiar el estado.')}
        </p>
      )}
      <Consulta consulta={plantillas} cargando="Cargando…" error="No fue posible cargar las plantillas." vacio="No hay plantillas." estaVacio={(p) => p.length === 0}>
        {(p) => (
          <div className="scroll-x">
            <table className="tabla tabla-apilable bandeja-tabla">
              <thead>
                <tr>
                  <th>Plantilla</th>
                  <th>Texto</th>
                  <th>Aprobación de Meta</th>
                  <th>Activa</th>
                  <th>
                    <span className="sr-only">Acciones</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {p.map((pl, i) => {
                  // El texto se cambia, y se envía a Meta, sobre la versión más reciente (la lista
                  // viene de la más nueva a la más vieja).
                  const reciente = p.findIndex((otra) => otra.nombre === pl.nombre && otra.idioma === pl.idioma) === i
                  const nombre = pl.titulo ?? pl.nombre
                  return (
                    <tr key={pl.id}>
                      <td className="principal" data-etiqueta="Plantilla">
                        {pl.titulo ?? <span className="campana-plantilla">{pl.nombre}</span>}
                        <div className="bandeja-detalle">
                          {pl.titulo && <span className="campana-plantilla">{pl.nombre}</span>}
                          <span>{CATEGORIAS[pl.categoria] ?? pl.categoria}</span>
                          <span className="numero">versión {pl.version}</span>
                        </div>
                      </td>
                      <td data-etiqueta="Texto">
                        {/* Un solo bloque: al apilar, la celda es flexible y pondría la nota al lado. */}
                        <div>
                          <span className="plantilla-cuerpo">{pl.cuerpo}</span>
                          {pl.botones && pl.botones.length > 0 && (
                            <div className="bandeja-detalle">
                              {conectado ? 'Se envía a Meta con los botones' : 'En Meta va con los botones'} {pl.botones.map((b) => `«${b}»`).join(' y ')}
                            </div>
                          )}
                        </div>
                      </td>
                      <td data-etiqueta="Aprobación de Meta">
                        {conectado ? (
                          <>
                            {APROBACION[pl.estado_aprobacion] ?? pl.estado_aprobacion}
                            {pl.motivo_rechazo && <div className="bandeja-detalle">Motivo de Meta: {pl.motivo_rechazo}</div>}
                          </>
                        ) : (
                          <select
                            className="input"
                            value={pl.estado_aprobacion}
                            aria-label={`Aprobación de ${pl.nombre}`}
                            onChange={(e) => estado.mutate({ id: pl.id, estado_aprobacion: e.target.value })}
                          >
                            {Object.entries(APROBACION).map(([valor, label]) => (
                              <option key={valor} value={valor}>{label}</option>
                            ))}
                          </select>
                        )}
                      </td>
                      <td data-etiqueta="Activa">
                        <input
                          type="checkbox"
                          checked={pl.activa}
                          aria-label={`${pl.nombre} activa`}
                          onChange={(e) => estado.mutate({ id: pl.id, estado_aprobacion: pl.estado_aprobacion, activa: e.target.checked })}
                        />
                      </td>
                      <td className="tabla-acciones">
                        {reciente && conectado && (pl.estado_aprobacion === 'borrador' || pl.estado_aprobacion === 'rechazada') && (
                          <button
                            className="btn btn-plano btn-accion"
                            type="button"
                            onClick={() => enviar.mutate(pl.id)}
                            disabled={enviar.isPending}
                            aria-label={`Enviar a Meta ${nombre}`}
                          >
                            Enviar a Meta
                          </button>
                        )}
                        {reciente && (
                          <button className="btn btn-plano btn-accion" type="button" onClick={() => setEditando(pl)} aria-label={`Editar texto de ${nombre}`}>
                            Editar texto
                          </button>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Consulta>
      <Modal
        abierto={abierta}
        onCambio={(v) => {
          if (!v) cerrar()
        }}
        titulo={editando ? `Editar «${editando.titulo ?? editando.nombre}»` : 'Nueva plantilla de WhatsApp'}
        descripcion={
          editando
            ? `El texto nuevo queda como versión ${editando.version + 1}, en borrador. ${queDeLaAnterior(editando, plantillas.data ?? [], conectado)}`
            : undefined
        }
        pie={
          <button className="btn btn-primario" type="submit" form="nueva-plantilla-wa" disabled={crear.isPending}>
            Guardar
          </button>
        }
      >
        <FormularioPlantilla
          editando={editando}
          nombre={pedida}
          titulo={params.get('titulo')}
          error={crear.isError ? mensajeError(crear.error, 'No fue posible guardar la plantilla.') : null}
          onGuardar={(datos) => crear.mutate(datos, { onSuccess: cerrar })}
        />
      </Modal>
    </section>
  )
}

interface DatosPlantilla {
  nombre: string
  titulo?: string
  categoria: string
  cuerpo: string
  variables: string[]
  ejemplos: string[]
}

/** El formulario vive dentro de la ventana: se monta al abrirla, con el texto y los ejemplos de la
 * versión que se edita, y pide un ejemplo por cada variable que tenga el texto. */
function FormularioPlantilla({
  editando,
  nombre,
  titulo,
  error,
  onGuardar,
}: {
  editando: PlantillaWhatsAppRead | null
  nombre: string | null
  titulo: string | null
  error: string | null
  onGuardar: (datos: DatosPlantilla) => void
}) {
  const [cuerpo, setCuerpo] = useState(editando?.cuerpo ?? '')
  const variables = variablesDe(cuerpo)
  // El ejemplo de cada variable de la versión anterior se conserva.
  const anteriores = new Map((editando?.variables ?? []).map((v, i) => [v, editando?.ejemplos[i] ?? '']))

  return (
    <form
      id="nueva-plantilla-wa"
      className="formulario"
      onSubmit={(e) => {
        e.preventDefault()
        const fd = new FormData(e.currentTarget)
        onGuardar({
          nombre: String(fd.get('nombre')).trim(),
          titulo: String(fd.get('titulo')).trim() || undefined,
          categoria: String(fd.get('categoria')),
          cuerpo: cuerpo.trim(),
          variables,
          ejemplos: variables.map((v) => String(fd.get(`ejemplo-${v}`)).trim()),
        })
      }}
    >
      <label className="campo">
        <span>Nombre para el equipo</span>
        <input className="input" name="titulo" minLength={3} maxLength={120} placeholder="Aviso de mora" defaultValue={editando?.titulo ?? titulo ?? ''} />
      </label>
      <label className="campo">
        <span>Código en Meta</span>
        {/* Al editar, el código es el de la plantilla: cambiarlo sería otra plantilla. */}
        <input className="input" name="nombre" required pattern="[a-z0-9_]+" defaultValue={editando?.nombre ?? nombre ?? ''} readOnly={editando !== null} />
      </label>
      <label className="campo">
        <span>Categoría</span>
        <select className="input" name="categoria" defaultValue={editando?.categoria ?? 'utility'}>
          {Object.entries(CATEGORIAS).map(([valor, label]) => (
            <option key={valor} value={valor}>{label}</option>
          ))}
        </select>
      </label>
      <label className="campo ancho">
        <span>Texto (variables {'{{1}}'}, {'{{2}}'}…)</span>
        <textarea className="input" name="cuerpo" rows={4} required value={cuerpo} onChange={(e) => setCuerpo(e.target.value)} />
      </label>
      {variables.map((v) => (
        <label className="campo" key={v}>
          <span>{`Ejemplo de {{${v}}}`}</span>
          <input className="input" name={`ejemplo-${v}`} required maxLength={200} defaultValue={anteriores.get(v) ?? ''} />
        </label>
      ))}
      {variables.length > 0 && (
        <p className="campana-nota ancho">Meta revisa el texto con un ejemplo de cada variable, como lo leería la familia.</p>
      )}
      {error && (
        <p className="error ancho" role="alert">
          {error}
        </p>
      )}
    </form>
  )
}
