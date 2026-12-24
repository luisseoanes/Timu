import { useEffect, useId, useMemo, useRef, useState } from 'react'

import { Icono } from '@/components/Icono'
import { Modal } from '@/components/Modal'
import { useCiudades } from '@/features/catalogos'
import { camposConError, codigoError, mensajeError } from '@/lib/errores'
import type { ClinicaRead, TipoAliada } from '@/types'

import { borradorDe, cambios, datosDe, type Borrador } from './aliado'
import { useActualizarClinica, useCrearClinica, useQuitarLogo, useSubirLogo } from './api'
import { HorarioAliado } from './HorarioAliado'
import { TIPOS_ALIADA } from './portada'

/** Igual que el backend (`logo_aliada`, archivos/service.py). */
const FORMATOS_LOGO = 'image/jpeg,image/png,image/webp'
const MAX_LOGO = 2 * 1024 * 1024
/** Por debajo se ve borroso en cuanto se muestra grande (decidido con el usuario el 2026-12-23). */
const LOGO_NITIDO = 400

/**
 * Crear o editar un aliado, con todo lo que se dice de él (decidido con el usuario el 2026-12-21 y el
 * 2026-12-23): una sola ventana que se recorre hacia abajo, sin pestañas que escondan un error.
 */
export function EditorAliado({ aliado, onCerrar, onCreado }: { aliado?: ClinicaRead; onCerrar: () => void; onCreado?: (id: string) => void }) {
  const id = useId()
  const [inicial] = useState(() => borradorDe(aliado))
  const [b, setB] = useState<Borrador>(inicial)
  // Lo que se hará con el logo al guardar: nada, subir el elegido o quitar el que hay.
  const [logo, setLogo] = useState<File | 'quitar' | null>(null)
  const [saliendo, setSaliendo] = useState(false)
  const [sinTipo, setSinTipo] = useState(false)
  // Lo último que guardó la API: si los datos entraron y el logo no, volver a guardar no crea otro
  // aliado, y salir no dice que se pierde lo que ya está guardado.
  const [guardado, setGuardado] = useState<{ id?: string; borrador: Borrador }>({ id: aliado?.id, borrador: inicial })
  const tipos = useRef<HTMLFieldSetElement>(null)
  const ciudades = useCiudades()
  const crear = useCrearClinica()
  const actualizar = useActualizarClinica()
  const subirLogo = useSubirLogo()
  const quitarLogo = useQuitarLogo()
  const pasos = [crear, actualizar, subirLogo, quitarLogo]
  const error = pasos.find((p) => p.isError)?.error
  const guardando = pasos.some((p) => p.isPending)
  const datosPorGuardar = JSON.stringify(b) !== JSON.stringify(guardado.borrador)
  const creado = !aliado && guardado.id !== undefined
  const yaGuardoDatos = creado || guardado.borrador !== inicial
  const falloElLogo = subirLogo.isError || quitarLogo.isError
  const { dice, malo } = loQueFallo(error)
  // El campo que la API no aceptó recibe el foco: el error está en el pie y el campo, varias pantallas arriba.
  useEffect(() => {
    if (malo) document.getElementById(`${id}-${malo}`)?.focus()
  }, [error, malo, id])
  const pon = (c: Partial<Borrador>) => setB((antes) => ({ ...antes, ...c }))
  const nombresCiudad = [...new Set([...(aliado ? [aliado.ciudad] : []), ...(ciudades.data?.map((c) => c.nombre) ?? [])])].sort((x, y) => x.localeCompare(y, 'es'))

  function marcarTipo(tipo: TipoAliada, marcado: boolean) {
    setSinTipo(false)
    // «Otro» va solo: es para lo que no es ninguno de los demás.
    const otros = tipo === 'otro' ? [] : b.tipos.filter((t) => t !== 'otro' && t !== tipo)
    pon({ tipos: marcado ? [...otros, tipo] : b.tipos.filter((t) => t !== tipo) })
  }

  async function guardar() {
    if (b.tipos.length === 0) {
      setSinTipo(true)
      tipos.current?.querySelector('input')?.focus()
      return
    }
    pasos.forEach((p) => p.reset())
    try {
      const datos = datosDe(b)
      let suyo = guardado.id
      if (suyo) {
        const nuevos = cambios(datosDe(guardado.borrador), datos)
        if (Object.keys(nuevos).length) {
          await actualizar.mutateAsync({ id: suyo, ...nuevos })
          setGuardado({ id: suyo, borrador: b })
        }
      } else {
        suyo = (await crear.mutateAsync(datos)).id
        setGuardado({ id: suyo, borrador: b })
      }
      if (logo instanceof File) await subirLogo.mutateAsync({ id: suyo, logo })
      else if (logo === 'quitar') await quitarLogo.mutateAsync(suyo)
      salir(suyo)
    } catch {
      // El error de cada paso lo dice el pie.
    }
  }

  /** Uno recién creado abre su ficha, también si se sale sin su logo. */
  function salir(suyo = guardado.id) {
    if (!aliado && suyo) onCreado?.(suyo)
    onCerrar()
  }

  const loQueSePierde = !yaGuardoDatos
    ? aliado
      ? `Lo que cambiaste de ${aliado.nombre} se pierde.`
      : 'Lo que escribiste del aliado se pierde.'
    : datosPorGuardar
      ? 'Lo que cambiaste desde que guardaste se pierde.'
      : 'Los datos ya están guardados. Solo se pierde el cambio del logo.'

  const texto = (campo: 'nombre' | 'nit' | 'barrio' | 'direccion' | 'como_llegar' | 'email', titulo: string, op: { ancho?: boolean; max?: number; min?: number; tipo?: string; ejemplo?: string; obligatorio?: boolean } = {}) => (
    <div className={op.ancho ? 'campo ancho' : 'campo'}>
      <label htmlFor={`${id}-${campo}`}>{titulo}</label>
      <input
        id={`${id}-${campo}`}
        className="input"
        type={op.tipo ?? 'text'}
        required={op.obligatorio}
        minLength={op.min}
        maxLength={op.max ?? 255}
        placeholder={op.ejemplo}
        aria-invalid={malo === campo || undefined}
        aria-describedby={malo === campo ? `${id}-error` : undefined}
        value={b[campo]}
        onChange={(e) => pon({ [campo]: e.target.value })}
      />
    </div>
  )

  return (
    <>
      <Modal
        abierto
        onCambio={(v) => {
          if (v || guardando) return
          if (logo !== null || datosPorGuardar) setSaliendo(true)
          else salir()
        }}
        titulo={aliado ? `Editar ${aliado.nombre}` : 'Nuevo aliado'}
        descripcion="El NIT, el correo y los servicios que presta solo los ve el equipo. Únicamente son obligatorios el nombre, el tipo y la ciudad."
        pie={
          <>
            {error && (
              <p className="error aliado-error" id={`${id}-error`} role="alert">
                {falloElLogo && yaGuardoDatos && 'Los datos se guardaron, pero el logo no cambió. '}
                {dice}
              </p>
            )}
            <button className="btn btn-primario" type="submit" form={`${id}-form`} disabled={guardando}>
              {guardando ? 'Guardando…' : 'Guardar'}
            </button>
          </>
        }
      >
        <form
          id={`${id}-form`}
          className="aliado-editor"
          onSubmit={(e) => {
            e.preventDefault()
            void guardar()
          }}
        >
          <fieldset className="formulario">
            <legend className="ancho subtitulo">Qué es</legend>
            {texto('nombre', 'Nombre', { ancho: true, max: 160, min: 3, obligatorio: true })}
            <fieldset className="ancho aliado-tipos" ref={tipos} aria-describedby={sinTipo ? `${id}-sin-tipo` : undefined}>
              <legend>Tipo, uno o varios</legend>
              {TIPOS_ALIADA.map((t) => (
                <label key={t.valor} className="acciones">
                  <input type="checkbox" checked={b.tipos.includes(t.valor)} onChange={(e) => marcarTipo(t.valor, e.target.checked)} />
                  <span>{t.valor === 'otro' ? 'Otro' : t.nombre}</span>
                </label>
              ))}
              {sinTipo && (
                <p className="error" id={`${id}-sin-tipo`} role="alert">
                  Marca al menos un tipo.
                </p>
              )}
            </fieldset>
            {texto('nit', 'NIT', { max: 20 })}
            <div className="campo ancho">
              <label htmlFor={`${id}-servicios`}>Servicios que presta</label>
              <textarea id={`${id}-servicios`} className="input" rows={2} maxLength={2000} value={b.servicios} onChange={(e) => pon({ servicios: e.target.value })} />
            </div>
          </fieldset>

          <fieldset className="formulario">
            <legend className="ancho subtitulo">Dónde atiende</legend>
            <label className="acciones">
              <input type="checkbox" checked={b.tiene_sede} onChange={(e) => pon({ tiene_sede: e.target.checked })} />
              <span>Tiene sede</span>
            </label>
            <label className="acciones">
              <input type="checkbox" checked={b.a_domicilio} onChange={(e) => pon({ a_domicilio: e.target.checked })} />
              <span>Va a domicilio</span>
            </label>
            <div className="campo">
              <label htmlFor={`${id}-ciudad`}>Ciudad</label>
              <select id={`${id}-ciudad`} className="input" required value={b.ciudad} onChange={(e) => pon({ ciudad: e.target.value })}>
                <option value="" disabled>
                  {ciudades.isPending ? 'Cargando…' : 'Elige la ciudad'}
                </option>
                {nombresCiudad.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            {texto('barrio', 'Barrio', { max: 120 })}
            {texto('direccion', 'Dirección', { ancho: true, ejemplo: 'Ej.: Calle 39a sur # 46-24' })}
            {texto('como_llegar', 'Cómo llegar', { ancho: true, ejemplo: 'Ej.: Detrás de la Universidad Adventista' })}
          </fieldset>

          <fieldset className="formulario">
            <legend className="ancho subtitulo">Contacto</legend>
            <Telefonos
              id={id}
              malo={malo}
              telefonos={b.telefonos}
              onCambio={(telefonos) => {
                // La API señaló un puesto de la lista: si cambian de sitio, el error ya no es de ese.
                const movidos = telefonos.length !== b.telefonos.length || telefonos.some((t, i) => t !== b.telefonos[i] && b.telefonos.includes(t))
                if (movidos && malo?.startsWith('telefonos.')) pasos.forEach((p) => p.reset())
                pon({ telefonos })
              }}
            />
            {texto('email', 'Correo', { ancho: true, tipo: 'email' })}
          </fieldset>

          <fieldset className="formulario">
            <legend className="ancho subtitulo">Horario</legend>
            <HorarioAliado horario={b.horario} onCambio={(horario) => pon({ horario })} />
          </fieldset>

          <fieldset className="formulario">
            <legend className="ancho subtitulo">En la portada</legend>
            <label className="acciones ancho">
              <input type="checkbox" checked={b.en_portada} onChange={(e) => pon({ en_portada: e.target.checked })} />
              <span>Mostrarlo en la portada</span>
            </label>
            <div className="campo">
              <label htmlFor={`${id}-orden`}>Lugar en la red</label>
              <input
                id={`${id}-orden`}
                className="input"
                type="number"
                min={0}
                max={1000}
                aria-describedby={`${id}-orden-ayuda`}
                value={b.orden_portada}
                onChange={(e) => pon({ orden_portada: e.target.value })}
              />
              <span className="campo-ayuda" id={`${id}-orden-ayuda`}>
                De menor a mayor, de norte a sur del valle.
              </span>
            </div>
            <div className="campo ancho">
              <label htmlFor={`${id}-presentacion`}>Presentación</label>
              <textarea id={`${id}-presentacion`} className="input" rows={3} maxLength={2000} value={b.presentacion} onChange={(e) => pon({ presentacion: e.target.value })} />
            </div>
            <Logo actual={aliado?.logo_url ?? null} logo={logo} onCambio={setLogo} />
          </fieldset>
        </form>
      </Modal>
      <Modal
        abierto={saliendo}
        onCambio={setSaliendo}
        titulo="Salir sin guardar"
        descripcion={loQueSePierde}
        pie={
          <>
            <button className="btn btn-secundario" type="button" onClick={() => setSaliendo(false)}>
              Seguir editando
            </button>
            <button className="btn btn-peligro" type="button" onClick={() => salir()}>
              Salir sin guardar
            </button>
          </>
        }
      />
    </>
  )
}

/** Lo que dice el pie y el campo que se marca (`nit`, `email`, `telefonos.1`). */
function loQueFallo(error: unknown): { dice: string; malo: string | null } {
  if (!error) return { dice: '', malo: null }
  const campos = camposConError(error)
  if (campos.length === 0) return { dice: mensajeError(error, 'No fue posible guardar el aliado.'), malo: codigoError(error) === 'nit_repetido' ? 'nit' : null }
  const frases = campos.map(({ campo, mensaje }) => {
    const n = /^telefonos\.(\d+)/.exec(campo)?.[1]
    // Con varios teléfonos, cuál.
    return n === undefined ? mensaje : `Teléfono ${Number(n) + 1}. ${mensaje}`
  })
  const primero = campos[0]!.campo
  return { dice: frases.join('. '), malo: /^telefonos\.\d+/.exec(primero)?.[0] ?? primero }
}

type Telefono = Borrador['telefonos'][number]

function Telefonos({ id, malo, telefonos, onCambio }: { id: string; malo: string | null; telefonos: Telefono[]; onCambio: (t: Telefono[]) => void }) {
  const caja = useRef<HTMLDivElement>(null)
  // Al agregar uno, a escribirlo; al quitarlo, el botón pulsado ya no está.
  const antes = useRef(telefonos.length)
  useEffect(() => {
    if (telefonos.length > antes.current) caja.current?.querySelector<HTMLInputElement>('li:last-child input')?.focus()
    else if (telefonos.length < antes.current) caja.current?.querySelector<HTMLButtonElement>('.btn-secundario')?.focus()
    antes.current = telefonos.length
  }, [telefonos.length])
  return (
    <div className="ancho pila" ref={caja}>
      {telefonos.length > 0 && (
        <ul className="aliado-telefonos" aria-label="Teléfonos">
          {telefonos.map((t, i) => {
            const cambiar = (c: Partial<Telefono>) => onCambio(telefonos.map((x, j) => (j === i ? { ...x, ...c } : x)))
            return (
              <li key={i} className="aliado-telefono">
                <div className="campo">
                  <label htmlFor={`${id}-telefonos.${i}`}>Teléfono {i + 1}</label>
                  <input
                    id={`${id}-telefonos.${i}`}
                    className="input"
                    type="tel"
                    required
                    maxLength={20}
                    placeholder="Ej.: 604 281 2058"
                    aria-invalid={malo === `telefonos.${i}` || undefined}
                    aria-describedby={malo === `telefonos.${i}` ? `${id}-error` : undefined}
                    value={t.numero}
                    onChange={(e) => cambiar({ numero: e.target.value })}
                  />
                </div>
                <div className="campo">
                  <label htmlFor={`${id}-telefonos.${i}-nota`}>Nota</label>
                  <input id={`${id}-telefonos.${i}-nota`} className="input" maxLength={60} placeholder="Ej.: Urgencias" value={t.nota} onChange={(e) => cambiar({ nota: e.target.value })} />
                </div>
                <button className="btn btn-plano btn-icono" type="button" aria-label={`Quitar el teléfono ${i + 1}`} onClick={() => onCambio(telefonos.filter((_, j) => j !== i))}>
                  <Icono nombre="cerrar" size={18} />
                </button>
                <div className="aliado-telefono-opciones">
                  <label className="acciones">
                    <input type="checkbox" checked={t.whatsapp} onChange={(e) => cambiar({ whatsapp: e.target.checked })} />
                    <span>Tiene WhatsApp</span>
                  </label>
                  {i > 0 && (
                    <button className="btn btn-plano btn-accion" type="button" onClick={() => onCambio([t, ...telefonos.filter((_, j) => j !== i)])}>
                      Poner de primero
                    </button>
                  )}
                </div>
              </li>
            )
          })}
        </ul>
      )}
      <div className="acciones">
        {telefonos.length < 8 && (
          <button className="btn btn-secundario" type="button" onClick={() => onCambio([...telefonos, { numero: '', whatsapp: false, nota: '' }])}>
            <Icono nombre="mas" size={16} /> {telefonos.length ? 'Otro teléfono' : 'Agregar teléfono'}
          </button>
        )}
        {telefonos.length > 1 && <span className="campo-ayuda aliado-primero">El primero es el que sale en la portada y en la cita de la familia.</span>}
      </div>
    </div>
  )
}

function Logo({ actual, logo, onCambio }: { actual: string | null; logo: File | 'quitar' | null; onCambio: (l: File | 'quitar' | null) => void }) {
  const id = useId()
  const [pesado, setPesado] = useState(false)
  const [medida, setMedida] = useState<{ de: string; ancho: number; alto: number } | null>(null)
  const elegido = useMemo(() => (logo instanceof File ? URL.createObjectURL(logo) : null), [logo])
  useEffect(() => () => void (elegido && URL.revokeObjectURL(elegido)), [elegido])
  const url = elegido ?? (logo === 'quitar' ? null : actual)
  const pequeno = medida && medida.de === url && Math.max(medida.ancho, medida.alto) < LOGO_NITIDO ? medida : null
  return (
    <div className="campo ancho">
      <span className="registro-foto-etiqueta" id={`${id}-logo`}>
        Logo (JPG, PNG o WEBP de hasta 2 MB)
      </span>
      <div className="aliado-logo-editar">
        {url && (
          <img
            className="aliada-logo"
            src={url}
            alt="El logo que se va a mostrar"
            onLoad={(e) => setMedida({ de: url, ancho: e.currentTarget.naturalWidth, alto: e.currentTarget.naturalHeight })}
          />
        )}
        <div className="acciones">
          <label className="btn btn-secundario registro-foto">
            <Icono nombre="subir" size={16} /> {url ? 'Cambiar logo' : 'Elegir logo'}
            <input
              className="sr-only"
              type="file"
              accept={FORMATOS_LOGO}
              aria-labelledby={`${id}-logo`}
              onChange={(e) => {
                const f = e.target.files?.[0]
                e.target.value = ''
                if (!f) return
                setPesado(f.size > MAX_LOGO)
                if (f.size <= MAX_LOGO) onCambio(f)
              }}
            />
          </label>
          {url && (
            <button className="btn btn-plano" type="button" onClick={() => onCambio(actual ? 'quitar' : null)}>
              Quitar logo
            </button>
          )}
        </div>
      </div>
      {pesado && (
        <p className="error" role="alert">
          Ese logo pesa más de 2 MB. Elige uno más liviano.
        </p>
      )}
      {logo !== null && <span className="campo-ayuda">{logo === 'quitar' ? 'El logo se quita al guardar.' : `${logo.name} se sube al guardar.`}</span>}
      {pequeno && (
        <p className="aviso-alerta" role="status">
          <Icono nombre="alerta" size={16} />
          <span>
            Este logo es pequeño ({pequeno.ancho} × {pequeno.alto} píxeles) y se verá borroso si se muestra grande. Puedes guardarlo así o pedir uno de {LOGO_NITIDO} píxeles o más.
          </span>
        </p>
      )}
    </div>
  )
}
