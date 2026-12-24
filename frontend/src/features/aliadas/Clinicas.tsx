import * as Menu from '@radix-ui/react-dropdown-menu'
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { Consulta } from '@/components/Consulta'
import { Insignia } from '@/components/Distintivo'
import { Icono } from '@/components/Icono'
import { useAuth } from '@/features/auth'
import { mensajeError } from '@/lib/errores'
import { horasSinPartir, telefonoNacional } from '@/lib/formato'
import { puede } from '@/lib/permisos'
import { useTraerALaVista } from '@/lib/useTraerALaVista'
import type { ClinicaRead } from '@/types'

import { dondeAtiende } from './aliado'
import { useActualizarClinica, useClinicas } from './api'
import { EnLaPortada } from './ClinicaEnPortada'
import { Convenios, EditorConvenio } from './Convenios'
import { EditorAliado } from './EditorAliado'
import { EliminarAliado } from './EliminarAliado'

/** Aliados y convenios en listado con ficha (R2-PAN-10), como Familias: el aliado abierto vive en la
 * URL (`?clinica=`), con sus datos y sus convenios. No todos son clínicas. */
export function Clinicas() {
  const [params, setParams] = useSearchParams()
  const abierta = params.get('clinica')
  const [eliminado, setEliminado] = useState<ClinicaRead | null>(null)
  // Al abrir otro aliado, el aviso ya pasó.
  if (eliminado && abierta && abierta !== eliminado.id) setEliminado(null)

  function alEliminar(aliado: ClinicaRead) {
    setEliminado(aliado)
    const siguiente = new URLSearchParams(params)
    siguiente.delete('clinica')
    // Sin dejar atrás una ficha que ya no existe.
    setParams(siguiente, { replace: true })
  }

  return (
    <div className="con-ficha" data-abierta={abierta ? 'true' : undefined}>
      <ClinicasLista seleccionada={abierta} eliminado={abierta ? undefined : eliminado?.nombre} />
      {abierta ? (
        <FichaClinica key={abierta} id={abierta} onEliminado={alEliminar} />
      ) : (
        <section className="ficha-abierta ficha-vacia" aria-label="Aliado abierto">
          <p>Abre un aliado para ver sus datos y sus convenios.</p>
        </section>
      )}
    </div>
  )
}

/** Recibe el foco: lo tenía la ventana de una ficha que ya no está, y sin él vuelve al principio de la página. */
function AvisoEliminado({ nombre }: { nombre: string }) {
  const aviso = useRef<HTMLParagraphElement>(null)
  useEffect(() => aviso.current?.focus(), [])
  return (
    <p className="aviso-ok aliado-eliminado" role="status" tabIndex={-1} ref={aviso}>
      <span>Se eliminó {nombre}.</span>
    </p>
  )
}

function ClinicasLista({ seleccionada, eliminado }: { seleccionada: string | null; eliminado?: string }) {
  const { usuario } = useAuth()
  const [params, setParams] = useSearchParams()
  const esAdmin = puede(usuario, 'redAliadas')
  // Administración ve también los inactivos, para volver a activarlos.
  const clinicas = useClinicas(esAdmin)
  const [nueva, setNueva] = useState(false)
  const enlace = (id: string) => {
    const siguiente = new URLSearchParams(params)
    siguiente.set('clinica', id)
    return `?${siguiente}`
  }

  return (
    <section className="listado" aria-labelledby="clinicas-titulo">
      <div className="listado-cabeza">
        <h2 id="clinicas-titulo">
          Aliados {clinicas.data && <span className="apagado numero">{clinicas.data.length}</span>}
        </h2>
        {esAdmin && (
          // Verde solo sin un aliado abierto: con la ficha a la vista, el verde es de ella.
          <button className={`btn ${seleccionada ? 'btn-suave' : 'btn-primario'}`} type="button" onClick={() => setNueva(true)}>
            <Icono nombre="mas" size={16} /> Nuevo aliado
          </button>
        )}
      </div>
      {eliminado && <AvisoEliminado nombre={eliminado} />}
      <Consulta
        consulta={clinicas}
        cargando="Cargando los aliados…"
        error="No fue posible cargar los aliados."
        vacio={esAdmin ? 'Aún no hay aliados. Registra el primero con «Nuevo aliado».' : 'No hay aliados activos.'}
        estaVacio={(d) => d.length === 0}
      >
        {(d) => (
          <ul className="listado-filas" aria-label="Aliados">
            {d.map((c) => (
              <li key={c.id} className="listado-fila" data-seleccionada={c.id === seleccionada}>
                <span className="listado-fila-cabeza">
                  {/* El enlace es solo el nombre; ::after lo extiende a toda la fila. */}
                  <Link className="listado-fila-enlace" to={enlace(c.id)} aria-current={c.id === seleccionada ? 'page' : undefined}>
                    {c.nombre}
                  </Link>
                  {!c.activa && <Insignia tono="neutro">Inactivo</Insignia>}
                </span>
                <span className="servicio-fila-datos">
                  <span>{c.ciudad}</span>
                  <span>{c.tipo_nombre}</span>
                </span>
              </li>
            ))}
          </ul>
        )}
      </Consulta>
      {nueva && (
        <EditorAliado
          onCerrar={() => setNueva(false)}
          // Se abre su ficha: lo siguiente es registrar sus convenios.
          onCreado={(id) => {
            const siguiente = new URLSearchParams(params)
            siguiente.set('clinica', id)
            setParams(siguiente)
          }}
        />
      )}
    </section>
  )
}

function FichaClinica({ id, onEliminado }: { id: string; onEliminado: (aliado: ClinicaRead) => void }) {
  const { usuario } = useAuth()
  const clinicas = useClinicas(puede(usuario, 'redAliadas'))
  const c = clinicas.data?.find((x) => x.id === id)
  const seccion = useTraerALaVista<HTMLElement>()
  return (
    <section className="ficha-abierta aliado-ficha" aria-label="Aliado abierto" ref={seccion}>
      <Consulta consulta={clinicas} cargando="Cargando el aliado…" error="No fue posible cargar el aliado.">
        {() => (c ? <Ficha clinica={c} onEliminado={() => onEliminado(c)} /> : <p className="apagado">Este aliado ya no existe o no lo puedes ver.</p>)}
      </Consulta>
    </section>
  )
}

function Ficha({ clinica: c, onEliminado }: { clinica: ClinicaRead; onEliminado: () => void }) {
  const { usuario } = useAuth()
  const [params] = useSearchParams()
  const esAdmin = puede(usuario, 'redAliadas')
  const actualizar = useActualizarClinica()
  const [nuevo, setNuevo] = useState(false)
  const [editando, setEditando] = useState(false)
  const [eliminando, setEliminando] = useState(false)
  const volver = new URLSearchParams(params)
  volver.delete('clinica')

  return (
    <>
      <header className="ficha-cabeza">
        <Link to={`?${volver}`} className="btn btn-plano ficha-volver" aria-label="Volver a los aliados">
          <Icono nombre="volver" size={16} />
        </Link>
        <h2 className="aliada-titulo">{c.nombre}</h2>
        <div className="ficha-datos aliada-quien">
          {!c.activa && <Insignia tono="neutro">Inactivo</Insignia>}
          <span>{c.tipo_nombre}</span>
          <span>{c.ciudad}</span>
        </div>
        {esAdmin && (
          <div className="ficha-acciones aliado-acciones">
            {/* A una peluquería no se le remite: un convenio no le serviría. */}
            {c.recibe_remisiones && (
              <button className="btn btn-primario" type="button" onClick={() => setNuevo(true)} disabled={!c.activa}>
                <Icono nombre="mas" size={16} /> Nuevo convenio
              </button>
            )}
            <button className="btn btn-secundario" type="button" onClick={() => setEditando(true)}>
              <Icono nombre="editar" size={16} /> Editar
            </button>
            <Menu.Root modal={false}>
              <Menu.Trigger className="btn btn-secundario btn-icono" aria-label={`Más acciones con ${c.nombre}`}>
                <Icono nombre="puntos" size={18} />
              </Menu.Trigger>
              <Menu.Portal>
                <Menu.Content className="menu" align="end" sideOffset={6}>
                  {/* Desactivar es reversible: el aliado deja de recibir remisiones, sus convenios se conservan. */}
                  <Menu.Item className="menu-item" onSelect={() => actualizar.mutate({ id: c.id, activa: !c.activa })}>
                    {c.activa ? 'Desactivar' : 'Activar'}
                  </Menu.Item>
                  <Menu.Separator className="menu-separador" />
                  <Menu.Item className="menu-item menu-item-peligro" onSelect={() => setEliminando(true)}>
                    Eliminar
                  </Menu.Item>
                </Menu.Content>
              </Menu.Portal>
            </Menu.Root>
          </div>
        )}
        {!c.activa && <p className="aliada-nota">Inactivo, no recibe remisiones nuevas ni sale en la portada.</p>}
        {actualizar.isError && (
          <p className="error" role="alert">
            {mensajeError(actualizar.error, 'No fue posible actualizar el aliado.')}
          </p>
        )}
      </header>

      <dl className="ficha">
        <div>
          <dt>Atiende</dt>
          <dd>{dondeAtiende(c)}</dd>
        </div>
        <div>
          <dt>NIT</dt>
          <dd className="numero">{c.nit ?? '—'}</dd>
        </div>
        <div className="ancho">
          <dt>Dirección</dt>
          <dd>{[c.direccion, c.barrio, c.como_llegar].filter(Boolean).join(', ') || '—'}</dd>
        </div>
        <div className="ancho">
          <dt>{c.telefonos.length > 1 ? 'Teléfonos' : 'Teléfono'}</dt>
          {c.telefonos.length === 0 && <dd>—</dd>}
          {c.telefonos.map((t) => (
            <dd key={t.numero}>
              <span className="numero sin-cortes">{telefonoNacional(t.numero)}</span>
              {(t.whatsapp || t.nota) && <span className="aliado-telefono-nota">{[t.whatsapp && 'WhatsApp', t.nota].filter(Boolean).join(', ')}</span>}
            </dd>
          ))}
        </div>
        <div className="ancho">
          <dt>Correo</dt>
          <dd className="aliado-correo">{c.email ?? '—'}</dd>
        </div>
        <div className="ancho">
          <dt>Horario</dt>
          <dd>{c.horario ? horasSinPartir(c.horario) : '—'}</dd>
        </div>
        <div className="ancho">
          <dt>Servicios que presta</dt>
          <dd>{c.servicios ?? '—'}</dd>
        </div>
      </dl>

      <EnLaPortada clinica={c} />

      <Convenios aliado={c} gestiona={esAdmin} />

      {nuevo && <EditorConvenio aliado={c} onCerrar={() => setNuevo(false)} />}
      {editando && <EditorAliado aliado={c} onCerrar={() => setEditando(false)} />}
      {eliminando && <EliminarAliado aliado={c} onCerrar={() => setEliminando(false)} onEliminado={onEliminado} />}
    </>
  )
}
