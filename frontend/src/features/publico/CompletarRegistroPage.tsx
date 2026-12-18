import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { Icono } from '@/components/Icono'
import { esErrorPasajero, mensajeError } from '@/lib/errores'
import { hoyISO, moneda } from '@/lib/formato'
import type { RegistroRead } from '@/types'

import {
  ESPECIES_REGISTRO,
  guardarToken,
  leerToken,
  olvidarToken,
  subirFotos,
  tituloDe,
  useCompletarRegistro,
  useConsultaRegistro,
  type FormularioRegistro,
} from './registro'
import { EstadoRegistro, PaginaRegistro, SinEnlace } from './ResultadoRegistroPage'

const MAX_CONTACTOS = 3
const nombreEspecie = (codigo: string) => ESPECIES_REGISTRO.find((e) => e.codigo === codigo)?.nombre ?? codigo

/**
 * Formulario posterior al pago (6.1): titular, contactos, contraseña y la ficha de cada
 * peludo. Se abre desde el resultado del pago o con el enlace enviado por correo y WhatsApp.
 */
export function CompletarRegistroPage() {
  const [params, setParams] = useSearchParams()
  const [token] = useState(() => {
    const delEnlace = params.get('token')
    if (delEnlace) guardarToken(delEnlace)
    return delEnlace ?? leerToken()
  })
  // El token no se queda en la barra de direcciones ni en el historial.
  useEffect(() => {
    if (params.has('token')) setParams({}, { replace: true })
  }, [params, setParams])
  const consulta = useConsultaRegistro(token)

  if (!token) {
    return (
      <PaginaRegistro titulo="Completa tu afiliación">
        <SinEnlace />
      </PaginaRegistro>
    )
  }
  if (consulta.isPending) {
    return (
      <PaginaRegistro titulo="Completa tu afiliación">
        <div className="esqueleto" role="status">
          <span className="sr-only">Cargando tu afiliación…</span>
          <span className="esqueleto-linea" aria-hidden="true" />
          <span className="esqueleto-linea" aria-hidden="true" />
          <span className="esqueleto-linea" aria-hidden="true" />
        </div>
      </PaginaRegistro>
    )
  }
  if (consulta.isError) {
    return (
      <PaginaRegistro titulo="Este enlace no sirve">
        <p className="aviso-error" role="alert">
          <Icono nombre="alerta" size={16} />{' '}
          {esErrorPasajero(consulta.error)
            ? mensajeError(consulta.error, 'El servidor no respondió. Intenta de nuevo en un momento.')
            : 'El enlace no es válido o ya se usó.'}
        </p>
        <SinEnlace />
      </PaginaRegistro>
    )
  }
  const registro = consulta.data
  if (registro.estado !== 'pagada') {
    return (
      <PaginaRegistro titulo={tituloDe(registro)} registro={registro}>
        <EstadoRegistro token={token} registro={registro} />
      </PaginaRegistro>
    )
  }
  return <Formulario token={token} registro={registro} />
}

type Contacto = FormularioRegistro['contactos'][number]

function Formulario({ token, registro }: { token: string; registro: RegistroRead }) {
  const completar = useCompletarRegistro()
  const [contactos, setContactos] = useState<Contacto[]>([])
  const [claveDistinta, setClaveDistinta] = useState(false)
  const [fotos, setFotos] = useState<Map<number, File>>(new Map())
  const [final, setFinal] = useState<{ mensaje: string; fotosFallaron?: boolean } | null>(null)

  async function terminar(nombres: Map<number, string>, mensaje: string) {
    olvidarToken()
    const porNombre = new Map<string, File>()
    fotos.forEach((foto, posicion) => porNombre.set((nombres.get(posicion) ?? '').toLowerCase(), foto))
    try {
      await subirFotos(porNombre)
    } catch {
      setFinal({ mensaje, fotosFallaron: true })
      return
    }
    window.location.assign('/portal')
  }

  function enviar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const d = new FormData(e.currentTarget)
    const texto = (c: string) => String(d.get(c) ?? '').trim()
    if (texto('clave') !== texto('clave_repetida')) {
      setClaveDistinta(true)
      return
    }
    setClaveDistinta(false)
    const peludos = registro.peludos.map((p) => ({
      posicion: p.posicion,
      nombre: texto(`nombre_${p.posicion}`),
      raza: texto(`raza_${p.posicion}`) || undefined,
      sexo: (texto(`sexo_${p.posicion}`) || undefined) as 'macho' | 'hembra' | undefined,
      fecha_nacimiento: texto(`fecha_${p.posicion}`),
      peso_kg: Number(texto(`peso_${p.posicion}`)),
    }))
    completar.mutate(
      {
        token,
        titular: {
          titular_nombre: texto('titular_nombre'),
          tipo_documento: texto('tipo_documento'),
          documento: texto('documento'),
          telefono: texto('telefono'),
          email: texto('email'),
          barrio: texto('barrio'),
          direccion: texto('direccion'),
          complemento: texto('complemento') || undefined,
        },
        contactos: contactos.map((c) => ({ ...c, relacion: c.relacion?.trim() || undefined })),
        clave: texto('clave'),
        peludos,
      },
      {
        onSuccess: (r) => {
          // Respuesta 52 de TIMU (unidad 66): la afiliación queda por aprobar con el portal ya
          // abierto, que dice que está en revisión; las fotos se suben igual.
          if (r.estado === 'completada' || r.estado === 'por_aprobar') {
            void terminar(new Map(peludos.map((p) => [p.posicion, p.nombre])), r.mensaje)
          } else {
            olvidarToken()
            setFinal({ mensaje: r.mensaje })
          }
        },
      },
    )
  }

  if (final) {
    return (
      <PaginaRegistro titulo="Recibimos tus datos" registro={registro}>
        <p className="aviso-ok" role="status">
          <Icono nombre="check" size={16} /> {final.mensaje}
        </p>
        {final.fotosFallaron && (
          <>
            <p className="registro-nota">No pudimos subir las fotos de tus peludos: puedes subirlas desde el portal.</p>
            <a href="/portal" className="btn btn-primario btn-bloque btn-grande">
              Ir a mi portal
            </a>
          </>
        )}
      </PaginaRegistro>
    )
  }

  const enviando = completar.isPending || completar.isSuccess
  return (
    <PaginaRegistro
      titulo="Completa tu afiliación"
      // Con los datos se abre el portal, pero la afiliación queda por aprobar y Comercial puede rechazarla.
      // A la familia no se le nombra el perfil (IF-35, unidad 8d-3, decidido con el usuario el 2026-12-16 y el 2026-12-17).
      texto={`Recibimos tu pago de ${moneda(registro.valor_inicial)}. Con estos datos el equipo de TIMU revisa tu afiliación, y tu plan empieza el día que la apruebe.`}
      registro={registro}
    >
      <form className="registro-formulario" onSubmit={enviar}>
        <fieldset className="registro-bloque formulario">
          <legend className="ancho">Titular</legend>
          <label className="campo ancho">
            <span>Nombre completo</span>
            <input
              className="input"
              name="titular_nombre"
              required
              minLength={2}
              maxLength={160}
              autoComplete="name"
              defaultValue={registro.contacto_nombre ?? ''}
            />
          </label>
          <label className="campo">
            <span>Tipo de documento</span>
            <select className="input" name="tipo_documento" defaultValue="CC">
              <option value="CC">Cédula de ciudadanía</option>
              <option value="CE">Cédula de extranjería</option>
              <option value="PA">Pasaporte</option>
              <option value="PPT">Permiso de protección temporal</option>
            </select>
          </label>
          <label className="campo">
            <span>Número de documento</span>
            <input className="input" name="documento" required inputMode="numeric" />
          </label>
          <label className="campo">
            <span>Celular (WhatsApp)</span>
            <input
              className="input"
              name="telefono"
              required
              inputMode="tel"
              autoComplete="tel"
              defaultValue={registro.contacto_telefono ?? ''}
            />
          </label>
          <label className="campo">
            <span>Correo</span>
            <input
              className="input"
              name="email"
              type="email"
              required
              autoComplete="email"
              defaultValue={registro.contacto_email ?? ''}
            />
          </label>
          <label className="campo">
            <span>Ciudad</span>
            <input className="input" value={registro.ciudad} readOnly aria-readonly="true" />
          </label>
          <label className="campo">
            <span>Barrio</span>
            <input className="input" name="barrio" required minLength={2} maxLength={120} />
          </label>
          <label className="campo">
            <span>Dirección</span>
            <input
              className="input"
              name="direccion"
              required
              minLength={3}
              maxLength={255}
              autoComplete="street-address"
            />
          </label>
          <label className="campo">
            <span>Complemento (opcional)</span>
            <input className="input" name="complemento" maxLength={255} placeholder="Torre, apartamento, indicaciones" />
          </label>
        </fieldset>

        <fieldset className="registro-bloque formulario">
          <legend className="ancho">Otros contactos (opcional)</legend>
          <p className="registro-nota ancho">Personas a quienes podemos llamar si no te encontramos. No reciben mensajes.</p>
          {contactos.map((c, i) => (
            <div key={i} className="ancho formulario">
              <label className="campo">
                <span>Nombre del contacto {i + 1}</span>
                <input
                  className="input"
                  value={c.nombre}
                  required
                  minLength={2}
                  maxLength={160}
                  onChange={(e) => setContactos(contactos.map((x, j) => (j === i ? { ...x, nombre: e.target.value } : x)))}
                />
              </label>
              <label className="campo">
                <span>Celular del contacto {i + 1}</span>
                <input
                  className="input"
                  value={c.telefono}
                  required
                  inputMode="tel"
                  onChange={(e) =>
                    setContactos(contactos.map((x, j) => (j === i ? { ...x, telefono: e.target.value } : x)))
                  }
                />
              </label>
              <label className="campo">
                <span>Relación (opcional)</span>
                <input
                  className="input"
                  value={c.relacion ?? ''}
                  maxLength={60}
                  placeholder="Pareja, hijo, vecina…"
                  onChange={(e) =>
                    setContactos(contactos.map((x, j) => (j === i ? { ...x, relacion: e.target.value } : x)))
                  }
                />
              </label>
              <button
                className="btn btn-plano"
                type="button"
                onClick={() => setContactos(contactos.filter((_, j) => j !== i))}
              >
                Quitar contacto {i + 1}
              </button>
            </div>
          ))}
          {contactos.length < MAX_CONTACTOS && (
            <button
              className="btn btn-suave ancho"
              type="button"
              onClick={() => setContactos([...contactos, { nombre: '', telefono: '' }])}
            >
              <Icono nombre="mas" size={16} /> Agregar contacto
            </button>
          )}
        </fieldset>

        {registro.peludos.map((p) => (
          <fieldset key={p.posicion} className="registro-bloque formulario">
            <legend className="ancho">
              {p.nombre} <span className="registro-bloque-detalle">· {nombreEspecie(p.especie)}</span>
            </legend>
            <label className="campo">
              <span>Nombre</span>
              <input
                className="input"
                name={`nombre_${p.posicion}`}
                required
                maxLength={120}
                defaultValue={p.nombre}
              />
            </label>
            <label className="campo">
              <span>Raza (opcional)</span>
              <input className="input" name={`raza_${p.posicion}`} maxLength={80} placeholder="Criollo, mestizo…" />
            </label>
            <label className="campo">
              <span>Sexo (opcional)</span>
              <select className="input" name={`sexo_${p.posicion}`} defaultValue="">
                <option value="">Sin dato</option>
                <option value="hembra">Hembra</option>
                <option value="macho">Macho</option>
              </select>
            </label>
            <label className="campo">
              <span>Fecha de nacimiento (aproximada)</span>
              <input className="input" name={`fecha_${p.posicion}`} type="date" required max={hoyISO()} />
            </label>
            <label className="campo">
              <span>Peso en kg</span>
              <input
                className="input"
                name={`peso_${p.posicion}`}
                type="number"
                required
                min={0.1}
                max={149}
                step={0.1}
                inputMode="decimal"
              />
            </label>
            {/* El control del navegador dice «Choose File» en su idioma: un botón propio con la palabra nuestra. */}
            <div className="campo">
              <span className="registro-foto-etiqueta" id={`foto-${p.posicion}`}>
                Foto (opcional)
              </span>
              <label className="btn btn-secundario registro-foto">
                <Icono nombre="subir" size={16} /> {fotos.get(p.posicion) ? 'Cambiar foto' : 'Elegir foto'}
                <input
                  className="sr-only"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  aria-labelledby={`foto-${p.posicion}`}
                  onChange={(e) => {
                    const foto = e.target.files?.[0]
                    setFotos((previas) => {
                      const nuevas = new Map(previas)
                      if (foto) nuevas.set(p.posicion, foto)
                      else nuevas.delete(p.posicion)
                      return nuevas
                    })
                  }}
                />
              </label>
              {fotos.get(p.posicion) && <span className="campo-ayuda">{fotos.get(p.posicion)!.name}</span>}
            </div>
          </fieldset>
        ))}

        <fieldset className="registro-bloque formulario">
          <legend className="ancho">Tu acceso al portal</legend>
          <label className="campo">
            <span>Contraseña</span>
            <input className="input" name="clave" type="password" required minLength={8} maxLength={128} autoComplete="new-password" />
          </label>
          <label className="campo">
            <span>Repite la contraseña</span>
            <input
              className="input"
              name="clave_repetida"
              type="password"
              required
              minLength={8}
              maxLength={128}
              autoComplete="new-password"
            />
          </label>
          {claveDistinta && (
            <p className="aviso-error ancho" role="alert">
              Las contraseñas no coinciden.
            </p>
          )}
        </fieldset>

        {completar.isError && (
          <p className="aviso-error" role="alert">
            <Icono nombre="alerta" size={16} /> {mensajeError(completar.error, 'No pudimos completar la afiliación.')}
          </p>
        )}
        <button className="btn btn-primario btn-bloque btn-grande" type="submit" disabled={enviando}>
          {enviando ? 'Enviando tus datos…' : 'Enviar mis datos'}
        </button>
      </form>
    </PaginaRegistro>
  )
}
