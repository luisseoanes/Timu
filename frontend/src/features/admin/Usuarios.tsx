import { useState } from 'react'

import { Consulta } from '@/components/Consulta'
import { Insignia } from '@/components/Distintivo'
import { Icono } from '@/components/Icono'
import { Modal } from '@/components/Modal'
import { Paginacion } from '@/components/Paginacion'
import { useAuth, useCanales } from '@/features/auth'
import { useNombresDeAliadas } from '@/features/aliadas'
import { mensajeError } from '@/lib/errores'
import { telefono } from '@/lib/formato'
import { NOMBRE_ROL, PERFILES_EQUIPO, PERFILES_SOLOS, perfilesDe } from '@/lib/permisos'
import type { CanalesPublicos, RecuentosUsuarios, Rol, UsuarioRead } from '@/types'

import { useActualizarUsuario, useCrearUsuario, useRecuentosUsuarios, useUsuarios } from './api'

// El administrador gestiona a todo el equipo (Sección 12). En la fila solo se pasa entre perfiles
// del equipo: una cuenta de clínica aliada necesita su clínica (auth/service.py la exige), y eso
// se elige al crearla.
const ROLES_INTERNOS: readonly Rol[] = PERFILES_EQUIPO
const ROLES_EQUIPO: readonly Rol[] = [...PERFILES_EQUIPO, 'aliada']

/** Los perfiles de una persona y cuál es el principal (12-09: tres personas de TIMU llevan
 * Administración y además otra función, respuesta 51). */
interface Eleccion {
  perfiles: Rol[]
  principal: Rol
}

/** Marcar o desmarcar un perfil. El administrador y la clínica aliada van solos: marcarlos deja
 * solo ese, y marcar otro los quita. El principal es siempre uno de los marcados. */
function alternar({ perfiles, principal }: Eleccion, rol: Rol): Eleccion {
  if (perfiles.includes(rol)) {
    const quedan = perfiles.filter((r) => r !== rol)
    return { perfiles: quedan, principal: principal === rol ? quedan[0] : principal }
  }
  const solo = PERFILES_SOLOS.includes(rol)
  const quedan = solo ? [] : perfiles.filter((r) => !PERFILES_SOLOS.includes(r))
  return { perfiles: [...quedan, rol], principal: solo || quedan.length === 0 ? rol : principal }
}

/** Una casilla por perfil y, en los marcados, cuál es el principal. */
function ElegirPerfiles({ nombre, opciones, valor, onCambio }: { nombre: string; opciones: readonly Rol[]; valor: Eleccion; onCambio: (v: Eleccion) => void }) {
  return (
    <fieldset className="perfiles-elegir ancho">
      <legend className="subtitulo">Perfiles</legend>
      <p className="apagado">Tiene los permisos de todos los que marques. El principal es el que abre su Inicio.</p>
      <ul>
        {opciones.map((r) => {
          const marcado = valor.perfiles.includes(r)
          return (
            <li key={r}>
              <label className="perfiles-elegir-perfil">
                <input
                  type="checkbox"
                  checked={marcado}
                  // Sin ningún perfil la persona no entraría a nada: el último no se desmarca.
                  disabled={marcado && valor.perfiles.length === 1}
                  onChange={() => onCambio(alternar(valor, r))}
                />
                <span>{NOMBRE_ROL[r]}</span>
              </label>
              {marcado && valor.perfiles.length > 1 && (
                <label className="perfiles-elegir-principal">
                  <input
                    type="radio"
                    name={`principal-${nombre}`}
                    checked={valor.principal === r}
                    aria-label={`${NOMBRE_ROL[r]} como perfil principal`}
                    onChange={() => onCambio({ ...valor, principal: r })}
                  />
                  <span aria-hidden="true">Principal</span>
                </label>
              )}
            </li>
          )
        })}
      </ul>
    </fieldset>
  )
}

/** El principal y, detrás, los demás perfiles de la persona. */
function NombrePerfiles({ usuario }: { usuario: UsuarioRead }) {
  const otros = perfilesDe(usuario).filter((r) => r !== usuario.rol)
  return (
    <span className="usuarios-perfiles">
      {NOMBRE_ROL[usuario.rol]}
      {otros.length > 0 && <span className="apagado"> · también {otros.map((r) => NOMBRE_ROL[r]).join(' y ')}</span>}
    </span>
  )
}

type Vista = keyof RecuentosUsuarios

// Los grupos los define el backend (auth/router.py): el equipo, la clínica aliada, la familia al
// portal, y quien ya no entra, de cualquier perfil.
const VISTAS: { valor: Vista; label: string; vacio: string }[] = [
  { valor: 'equipo', label: 'Equipo', vacio: 'No hay nadie activo en el equipo.' },
  { valor: 'aliadas', label: 'Clínicas aliadas', vacio: 'Ninguna clínica aliada tiene acceso todavía. Créalo con «Nuevo usuario».' },
  { valor: 'familias', label: 'Familias', vacio: 'Ninguna familia tiene acceso al portal todavía.' },
  { valor: 'inactivos', label: 'Inactivos', vacio: 'No se ha desactivado a nadie.' },
]

const POR_PAGINA = 25

/** Usuarios como bandeja (R2-PAN-10): el equipo, las clínicas aliadas, las familias del portal y
 * quien ya no entra, con su recuento; cada fila con su perfil y lo que se puede hacer. */
export function Usuarios() {
  const { usuario: yo } = useAuth()
  const [vista, setVista] = useState<Vista>('equipo')
  const [q, setQ] = useState('')
  const [offset, setOffset] = useState(0)
  const recuentos = useRecuentosUsuarios(q || undefined)
  const usuarios = useUsuarios({ grupo: vista, q: q || undefined, limit: POR_PAGINA, offset })
  const actualizar = useActualizarUsuario()
  const [nuevo, setNuevo] = useState(false)
  const [desactivando, setDesactivando] = useState<UsuarioRead | null>(null)
  const [cambiando, setCambiando] = useState<UsuarioRead | null>(null)

  return (
    <section className="tarjeta">
      <div className="tarjeta-cabeza">
        <h2>Usuarios</h2>
        <button className="btn btn-primario" type="button" onClick={() => setNuevo(true)}>
          <Icono nombre="mas" size={16} /> Nuevo usuario
        </button>
      </div>
      <p className="admin-nota">Cambiar el perfil o desactivar a alguien cierra todas sus sesiones al instante.</p>
      <div className="filtros bandeja-filtros">
        <div className="segmento bandeja-vistas" role="group" aria-label="Vista de los usuarios">
          {VISTAS.map((v) => (
            <button
              key={v.valor}
              type="button"
              className="segmento-opcion"
              data-state={vista === v.valor ? 'active' : 'inactive'}
              aria-pressed={vista === v.valor}
              onClick={() => {
                setVista(v.valor)
                setOffset(0)
              }}
            >
              {v.label}
              {recuentos.data && (
                <>
                  {' '}
                  <span className="segmento-recuento numero">{recuentos.data[v.valor]}</span>
                </>
              )}
            </button>
          ))}
        </div>
        <label className="buscador bandeja-filtro">
          <Icono nombre="buscar" size={18} />
          <input
            type="search"
            placeholder="Nombre, correo o celular"
            value={q}
            onChange={(e) => {
              setQ(e.target.value)
              setOffset(0)
            }}
            aria-label="Buscar usuarios"
          />
        </label>
      </div>
      {actualizar.isError && (
        <p className="error" role="alert">
          {mensajeError(actualizar.error, 'No fue posible actualizar el usuario.')}
        </p>
      )}
      <Consulta
        consulta={usuarios}
        cargando="Cargando los usuarios…"
        error="No fue posible cargar los usuarios."
        vacio={q ? 'Nadie de esta vista coincide con la búsqueda.' : VISTAS.find((v) => v.valor === vista)!.vacio}
        estaVacio={(d) => d.items.length === 0}
      >
        {(d) => (
          <>
            <div className="scroll-x">
              <table className="tabla tabla-apilable bandeja-tabla usuarios-tabla">
                <thead>
                  <tr>
                    <th>Nombre</th>
                    <th>Perfil</th>
                    <th><span className="sr-only">Acciones</span></th>
                  </tr>
                </thead>
                <tbody>
                  {d.items.map((u) => {
                    const soyYo = u.id === yo?.id
                    return (
                      <tr key={u.id}>
                        <td className="principal" data-etiqueta="Nombre">
                          <span className="bandeja-titulo">
                            {u.nombre}
                            {soyYo && <Insignia tono="neutro">Tú</Insignia>}
                          </span>
                          <div className="bandeja-detalle">
                            {u.email && <span>{u.email}</span>}
                            {u.telefono && <span className="numero">{telefono(u.telefono)}</span>}
                          </div>
                        </td>
                        <td data-etiqueta="Perfil">
                          {/* El perfil propio no se cambia (quedaría sin administración), ni el de una familia o
                              una clínica aliada. Cambiarlo cierra sus sesiones: se confirma en la ventana. */}
                          {/* Un solo valor para su etiqueta: en el celular, el botón baja bajo los perfiles. */}
                          <div className="usuarios-perfil">
                            <NombrePerfiles usuario={u} />
                            {ROLES_INTERNOS.includes(u.rol) && !soyYo && u.activo && (
                              <button className="btn btn-plano usuarios-cambiar" type="button" onClick={() => setCambiando(u)} aria-label={`Cambiar perfiles de ${u.nombre}`}>
                                Cambiar perfiles
                              </button>
                            )}
                          </div>
                        </td>
                        <td className="tabla-acciones">
                          {!soyYo &&
                            (u.activo ? (
                              <button className="btn btn-plano btn-plano-peligro" type="button" onClick={() => setDesactivando(u)} aria-label={`Desactivar a ${u.nombre}`}>
                                Desactivar
                              </button>
                            ) : (
                              <button
                                className="btn btn-suave"
                                type="button"
                                disabled={actualizar.isPending}
                                onClick={() => actualizar.mutate({ id: u.id, activo: true })}
                                aria-label={`Activar a ${u.nombre}`}
                              >
                                Activar
                              </button>
                            ))}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            <Paginacion total={d.total} limit={d.limit} offset={d.offset} onCambio={setOffset} />
          </>
        )}
      </Consulta>
      <NuevoUsuario abierto={nuevo} onCerrar={() => setNuevo(false)} />
      <Desactivar usuario={desactivando} onCerrar={() => setDesactivando(null)} />
      {cambiando && <CambiarPerfiles usuario={cambiando} onCerrar={() => setCambiando(null)} />}
    </section>
  )
}

function CambiarPerfiles({ usuario, onCerrar }: { usuario: UsuarioRead; onCerrar: () => void }) {
  const actualizar = useActualizarUsuario()
  const [eleccion, setEleccion] = useState<Eleccion>({ perfiles: [...perfilesDe(usuario)], principal: usuario.rol })
  const antes = perfilesDe(usuario)
  const igual =
    eleccion.principal === usuario.rol && eleccion.perfiles.length === antes.length && eleccion.perfiles.every((r) => antes.includes(r))
  return (
    <Modal
      abierto
      onCambio={(v) => !v && onCerrar()}
      titulo={`Perfiles de ${usuario.nombre}`}
      descripcion="Sus sesiones se cierran al guardar."
      pie={
        <>
          <button className="btn btn-secundario" type="button" onClick={onCerrar}>
            Dejar como está
          </button>
          <button
            className="btn btn-primario"
            type="button"
            disabled={igual || actualizar.isPending}
            onClick={() => actualizar.mutate({ id: usuario.id, rol: eleccion.principal, perfiles: eleccion.perfiles }, { onSuccess: onCerrar })}
          >
            {actualizar.isPending ? 'Guardando…' : 'Guardar'}
          </button>
        </>
      }
    >
      <div className="formulario">
        <ElegirPerfiles nombre={usuario.id} opciones={ROLES_INTERNOS} valor={eleccion} onCambio={setEleccion} />
      </div>
      {actualizar.isError && (
        <p className="error" role="alert">
          {mensajeError(actualizar.error, 'No fue posible cambiar el perfil.')}
        </p>
      )}
    </Modal>
  )
}

function Desactivar({ usuario, onCerrar }: { usuario: UsuarioRead | null; onCerrar: () => void }) {
  const actualizar = useActualizarUsuario()
  function cerrar() {
    actualizar.reset()
    onCerrar()
  }
  return (
    <Modal
      abierto={usuario !== null}
      onCambio={(v) => !v && cerrar()}
      titulo={`Desactivar a ${usuario?.nombre ?? ''}`}
      descripcion="Sus sesiones se cierran al instante y ya no puede entrar. Se puede volver a activar desde «Inactivos»."
      pie={
        <>
          <button className="btn btn-secundario" type="button" onClick={cerrar}>
            Mantener el acceso
          </button>
          <button
            className="btn btn-peligro"
            type="button"
            disabled={actualizar.isPending}
            onClick={() => usuario && actualizar.mutate({ id: usuario.id, activo: false }, { onSuccess: cerrar })}
          >
            {actualizar.isPending ? 'Desactivando…' : 'Desactivar'}
          </button>
        </>
      }
    >
      {actualizar.isError && (
        <p className="error" role="alert">
          {mensajeError(actualizar.error, 'No fue posible desactivar el usuario.')}
        </p>
      )}
    </Modal>
  )
}

/** Si «¿Olvidaste tu contraseña?» le enviaría el enlace (unidad 8d-3, IP-31): sale por el canal
 * que elige la persona, si su cuenta lo tiene y si ese canal sale hoy. */
function descripcionRecuperacion(canales: CanalesPublicos | undefined): string {
  const inicio = 'Comparte la contraseña inicial por un canal seguro'
  // Mientras se pregunta, o si no se pudo saber, no se promete la recuperación (revisor de diseño).
  if (!canales) return `${inicio}.`
  if (canales.correo && canales.recuperar_clave) {
    return `${inicio}; la persona puede cambiarla con «¿Olvidaste tu contraseña?».`
  }
  if (!canales.correo && !canales.recuperar_clave) {
    return `${inicio}. Hoy «¿Olvidaste tu contraseña?» no le enviaría el enlace por ningún canal.`
  }
  return canales.correo
    ? `${inicio}. Si la cuenta no tiene correo, «¿Olvidaste tu contraseña?» no le enviará el enlace hasta que se apruebe la plantilla «Recuperar la contraseña».`
    : `${inicio}. Si la cuenta no tiene celular, «¿Olvidaste tu contraseña?» no le enviará el enlace hasta que se configure el correo de la plataforma.`
}

function NuevoUsuario({ abierto, onCerrar }: { abierto: boolean; onCerrar: () => void }) {
  const crear = useCrearUsuario()
  const [eleccion, setEleccion] = useState<Eleccion>({ perfiles: ['administracion'], principal: 'administracion' })
  const rol = eleccion.principal
  const clinicas = useNombresDeAliadas(rol === 'aliada')
  const canales = useCanales().data

  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => {
        if (!v) {
          crear.reset()
          onCerrar()
        }
      }}
      titulo="Nuevo usuario"
      descripcion={descripcionRecuperacion(canales)}
      pie={
        <button className="btn btn-primario" type="submit" form="nuevo-usuario" disabled={crear.isPending}>
          Crear usuario
        </button>
      }
    >
      <form
        id="nuevo-usuario"
        className="formulario"
        onSubmit={(e) => {
          e.preventDefault()
          const d = new FormData(e.currentTarget)
          const t = (c: string) => String(d.get(c) ?? '').trim() || undefined
          crear.mutate(
            {
              nombre: t('nombre') ?? '',
              email: t('email'),
              telefono: t('telefono'),
              rol,
              perfiles: eleccion.perfiles,
              password: String(d.get('password')),
              clinica_aliada_id: rol === 'aliada' ? t('clinica') : undefined,
            },
            { onSuccess: onCerrar },
          )
        }}
      >
        <label className="campo ancho">
          <span>Nombre</span>
          <input className="input" name="nombre" required />
        </label>
        <label className="campo">
          <span>Correo</span>
          <input className="input" name="email" type="email" />
        </label>
        <label className="campo">
          <span>Celular</span>
          <input className="input" name="telefono" inputMode="tel" />
        </label>
        <label className="campo">
          <span>Contraseña inicial</span>
          <input className="input" name="password" type="password" minLength={8} required autoComplete="new-password" />
        </label>
        <ElegirPerfiles nombre="nuevo" opciones={ROLES_EQUIPO} valor={eleccion} onCambio={setEleccion} />
        {rol === 'aliada' && (
          <label className="campo ancho">
            <span>Clínica aliada</span>
            <select className="input" name="clinica" required defaultValue="">
              <option value="" disabled>
                {clinicas.isPending ? 'Cargando…' : clinicas.isError ? 'No se pudo cargar' : clinicas.data.length === 0 ? 'No hay clínicas activas' : 'Selecciona la clínica'}
              </option>
              {clinicas.data?.map((c) => (
                <option key={c.id} value={c.id}>{c.nombre}</option>
              ))}
            </select>
          </label>
        )}
        {crear.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(crear.error, 'No fue posible crear el usuario.')}
          </p>
        )}
      </form>
    </Modal>
  )
}
