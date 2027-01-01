import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { Consulta } from '@/components/Consulta'
import { Insignia } from '@/components/Distintivo'
import { FotoEditable } from '@/components/FotoEditable'
import { Icono } from '@/components/Icono'
import { Pestanas } from '@/components/Pestanas'
import { useEspecies } from '@/features/catalogos'
import { mensajeError } from '@/lib/errores'
import { edad, fechaCompacta, fechaCorta, fechaEnPalabras, hoyISO, moneda, peso } from '@/lib/formato'
import type { MascotaRead } from '@/types'

import { AgendarModal } from './Agenda'
import {
  useCarnetPdfPortal,
  useCarnetPortal,
  useFotoMascotaPortal,
  useHistoriaPortal,
  useMiCuenta,
  useMiFamilia,
  useMiLinea,
  useMiPlan,
  useMisServicios,
  type BeneficioPortal,
  type PlanPortal,
} from './api'
import { AvisoSinActivar } from './AvisoAfiliacion'
import { ConWhatsApp } from './Contacto'
import { AccesoPeludo } from './InicioPortal'
import { delPeludo, recorrido, vencidasDe } from './linea'
import { LineaPortal } from './LineaPortal'
import { cupo, finDeLinea, motivoSinAgendar } from './plan'
import { nombreEspecie } from './especies'
import { afiliacionSinActivar, type SinActivar } from './sinActivar'

// --- Tus peludos ------------------------------------------------------------------------------

export function PortalMascotas() {
  const familia = useMiFamilia()
  const especies = useEspecies()
  const detalle = (m: MascotaRead) => {
    const especie = nombreEspecie(m.especie, especies.data)
    return [m.raza ? `${especie} · ${m.raza}` : especie, edad(m.fecha_nacimiento)].filter(Boolean).join(' · ')
  }
  const linea = useMiLinea()
  const plan = useMiPlan()
  // No se ofrece lo que el backend va a rechazar (R4-CIE-02): con el plan en pausa, el alta fallaba al
  // final del formulario. Sin plan (null) tampoco se puede agregar.
  const sinAlta = plan.data === null ? 'No tienes una afiliación vigente.' : (plan.data?.motivo_sin_alta ?? null)
  const debe = plan.data?.estado === 'congelada' || plan.data?.estado === 'en_mora'
  const sinActivar = afiliacionSinActivar(familia.data)
  return (
    <div className="pila">
      <header className="portal-cabecera">
        <h1>Tus peludos</h1>
        {plan.data && sinAlta === null && (
          <Link to="/portal/mascotas/nueva" className="btn btn-primario">
            <Icono nombre="mas" size={16} /> Agregar un peludo
          </Link>
        )}
      </header>
      {sinActivar ? (
        <AvisoSinActivar sinActivar={sinActivar} detalle="Podrás agregar peludos cuando nuestro equipo apruebe tu afiliación." />
      ) : (
        plan.isSuccess &&
        sinAlta !== null && (
          <p className="portal-aviso">
            <ConWhatsApp texto={sinAlta} /> {debe && <Link to="/portal/pagos">Ir a tus pagos</Link>}
          </p>
        )
      )}
      <Consulta
        consulta={familia}
        cargando="Cargando tus peludos…"
        error="No pudimos cargar tus peludos."
        vacio="Aún no tienes peludos en tu plan. Agrega el primero."
        estaVacio={(f) => !(f.mascotas ?? []).some((m) => m.activa)}
      >
        {(f) => (
          <ul className="portal-peludos-lista portal-peludos-lista-completa">
            {(f.mascotas ?? [])
              .filter((m) => m.activa)
              .map((m) => (
                <li key={m.id}>
                  <AccesoPeludo
                    mascota={m}
                    detalle={detalle(m)}
                    vencidos={linea.data && !sinActivar ? vencidasDe(linea.data.estaciones, m.id) : null}
                  />
                </li>
              ))}
          </ul>
        )}
      </Consulta>
    </div>
  )
}

// --- La ficha de un peludo --------------------------------------------------------------------

/**
 * La ficha de un peludo: quién es, su propia línea (sus preventivos y sus visitas) abierta en
 * «hoy», y su carnet, su historia y lo que le cubre el plan.
 */
export function PortalMascota() {
  const { mascotaId = '' } = useParams()
  const familia = useMiFamilia()
  const plan = useMiPlan()
  const cuenta = useMiCuenta()
  const linea = useMiLinea()
  const servicios = useMisServicios()
  const [agendando, setAgendando] = useState(false)
  const mascota = familia.data?.mascotas?.find((m) => m.id === mascotaId)
  const delPlan = plan.data?.mascotas.find((m) => m.mascota_id === mascotaId)
  const color = delPlan?.color ?? null
  const hoy = hoyISO()
  const sinAgendar = motivoSinAgendar(plan.data)

  return (
    <div className="pila">
      <section className="portal-panel portal-peludo-identidad" aria-label="Quién es">
        <header className="portal-peludo-cabeza">
          <Link to="/portal/mascotas" className="btn btn-plano btn-icono" aria-label="Volver a tus peludos">
            <Icono nombre="volver" size={18} />
          </Link>
          <div>
            <h1>{mascota?.nombre ?? '…'}</h1>
            {mascota && <DatosPeludo mascota={mascota} plan={delPlan?.plan} color={color} />}
          </div>
        </header>
        {mascota && <FotoPortal mascota={mascota} />}
      </section>

      <Consulta consulta={familia} cargando="Cargando…" error="No pudimos cargar a tu peludo.">
        {() =>
          mascota ? (
            <>
              <section className="portal-linea" aria-labelledby="peludo-linea-titulo">
                <h2 id="peludo-linea-titulo" className="sr-only">
                  Lo que le toca a {mascota.nombre}
                </h2>
                <Consulta
                  consulta={linea}
                  cargando="Cargando sus vacunas, desparasitaciones y visitas…"
                  error="No pudimos cargar sus vacunas, desparasitaciones y visitas."
                >
                  {(l) => (
                    <LineaPortal
                      elementos={recorrido(delPeludo(l.estaciones, mascota.id), hoy)}
                      hoy={hoy}
                      color={color}
                      cuenta={cuenta.data ?? null}
                      servicios={servicios.data ?? []}
                      sinAgendar={sinAgendar}
                      onAgendar={() => setAgendando(true)}
                      sinDomicilioEn={plan.data?.modo_atencion === 'sin_domicilio' ? (familia.data?.ciudad ?? null) : null}
                      etiqueta={`La línea de ${mascota.nombre}`}
                      fin={finDeLinea(plan.data, mascota.nombre)}
                      dePeludo
                    />
                  )}
                </Consulta>
              </section>
              <div className="portal-panel">
              <Pestanas
                etiqueta={`Secciones de ${mascota.nombre}`}
                pestanas={[
                  { valor: 'carnet', titulo: 'Carnet', contenido: <CarnetPortal mascotaId={mascota.id} /> },
                  { valor: 'historia', titulo: 'Historia clínica', contenido: <HistoriaPortal mascotaId={mascota.id} /> },
                  {
                    valor: 'plan',
                    titulo: 'Su plan',
                    contenido: (
                      <SuPlan mascotaId={mascota.id} nombre={mascota.nombre} sinActivar={afiliacionSinActivar(familia.data)} />
                    ),
                  },
                ]}
              />
              </div>
              <AgendarModal abierto={agendando} onCerrar={() => setAgendando(false)} mascotaId={mascota.id} />
            </>
          ) : (
            <p className="apagado">No encontramos a ese peludo entre los tuyos.</p>
          )
        }
      </Consulta>
    </div>
  )
}

function DatosPeludo({ mascota, plan, color }: { mascota: MascotaRead; plan?: string; color: string | null }) {
  const especies = useEspecies()
  const especie = nombreEspecie(mascota.especie, especies.data)
  const datos = [mascota.raza ? `${especie} · ${mascota.raza}` : especie, edad(mascota.fecha_nacimiento), mascota.peso_kg ? peso(mascota.peso_kg) : null]
  return (
    <p className="portal-peludo-datos">
      <span>{datos.filter(Boolean).join(' · ')}</span>
      {plan && (
        <span className="portal-plan-marca">
          <span className="marcador-plan" data-color={color ?? undefined} aria-hidden="true" />
          {plan}
        </span>
      )}
    </p>
  )
}

function FotoPortal({ mascota }: { mascota: MascotaRead }) {
  const { subir, quitar } = useFotoMascotaPortal(mascota.id)
  const fallo = subir.error ?? quitar.error
  return (
    <FotoEditable
      url={mascota.foto_url}
      alt={`Foto de ${mascota.nombre}`}
      marcador={<Icono nombre="huella" size={24} />}
      editable={mascota.activa}
      ocupada={subir.isPending || quitar.isPending}
      error={fallo ? mensajeError(fallo, 'No pudimos guardar la foto.') : null}
      onSubir={(foto) => {
        quitar.reset()
        subir.mutate(foto)
      }}
      onQuitar={() => {
        subir.reset()
        quitar.mutate()
      }}
    />
  )
}

function CarnetPortal({ mascotaId }: { mascotaId: string }) {
  const carnet = useCarnetPortal(mascotaId)
  const pdf = useCarnetPdfPortal()
  return (
    <section className="bloque" aria-labelledby="carnet-titulo">
      <div className="tarjeta-cabeza">
        <h3 id="carnet-titulo">Carnet de vacunación</h3>
        <button className="btn btn-secundario" type="button" disabled={pdf.isPending} onClick={() => pdf.mutate(mascotaId)}>
          <Icono nombre="descargar" size={16} /> {pdf.isPending ? 'Generando…' : 'Descargar PDF'}
        </button>
      </div>
      {pdf.isSuccess && (
        <p className="aviso-ok" role="status">
          Listo: <a href={pdf.data.url} target="_blank" rel="noreferrer">abrir el carnet</a>. Código de verificación{' '}
          <strong className="numero">{pdf.data.codigo}</strong>.
        </p>
      )}
      {pdf.isError && (
        <p className="error" role="alert">
          {mensajeError(pdf.error, 'No pudimos generar el PDF.')}
        </p>
      )}
      <Consulta
        consulta={carnet}
        cargando="Cargando el carnet…"
        error="No pudimos cargar el carnet."
        vacio="Aún no tiene vacunas ni desparasitaciones en su calendario. Cuando el equipo programe una, aparece aquí con su fecha."
        estaVacio={(c) => c.aplicados.length + c.vencidos.length + c.proximos.length === 0}
      >
        {(c) => (
          <ul className="carnet-lista">
            {c.vencidos.map((v) => (
              <li key={v.id}>
                <span>
                  <strong>{v.nombre}</strong>
                  <span className="apagado">
                    Dosis {v.dosis} · tocaba el {fechaCorta(v.fecha_programada)}
                  </span>
                </span>
                <Insignia tono="peligro">Vencida</Insignia>
              </li>
            ))}
            {c.proximos.map((p) => (
              <li key={p.id}>
                <span>
                  <strong>{p.nombre}</strong>
                  <span className="apagado">
                    Dosis {p.dosis} · el {fechaCompacta(p.fecha_programada)}
                  </span>
                </span>
                <Insignia tono="info">Programada</Insignia>
              </li>
            ))}
            {c.aplicados.map((a) => (
              <li key={a.id}>
                <span>
                  <strong>{a.nombre}</strong>
                  <span className="apagado">
                    Dosis {a.dosis} · aplicada el {a.fecha_aplicacion ? fechaCompacta(a.fecha_aplicacion) : '—'}
                    {a.aplicado_por ? ` por ${a.aplicado_por}` : ''}
                    {a.peso_kg ? ` · pesaba ${peso(a.peso_kg)}` : ''}
                  </span>
                </span>
                <Insignia tono="ok">Aplicada</Insignia>
              </li>
            ))}
          </ul>
        )}
      </Consulta>
    </section>
  )
}

function HistoriaPortal({ mascotaId }: { mascotaId: string }) {
  const historia = useHistoriaPortal(mascotaId)
  return (
    <section className="bloque" aria-label="Historia clínica">
      <Consulta
        consulta={historia}
        cargando="Cargando la historia…"
        error="No pudimos cargar la historia."
        vacio="Aún no tiene consultas registradas. Después de cada consulta, aquí queda lo que registró el médico."
        estaVacio={(d) => d.length === 0}
      >
        {(d) => (
          <ol className="historial">
            {d.map((e) => (
              <li key={e.id}>
                <span className="historial-fecha numero">{fechaCompacta(e.fecha)}</span>
                <div>
                  <strong>{e.motivo}</strong>
                  {e.diagnostico && <p>Diagnóstico: {e.diagnostico}</p>}
                  {e.tratamiento && <p className="apagado">Tratamiento: {e.tratamiento}</p>}
                </div>
              </li>
            ))}
          </ol>
        )}
      </Consulta>
    </section>
  )
}

/**
 * «Su plan». Mientras carga o si falla no se sabe si está en uno, y no se niega. Pregunta él mismo por
 * el plan: la ficha solo escucha sus datos, así que no se entera de un fallo y le pasaría uno a medias.
 */
function SuPlan({ mascotaId, nombre, sinActivar }: { mascotaId: string; nombre: string; sinActivar: SinActivar | null }) {
  const consulta = useMiPlan()
  const suyo = (plan: PlanPortal | null) => (
    <PlanPeludo
      nombre={nombre}
      plan={plan?.mascotas.find((m) => m.mascota_id === mascotaId)}
      aviso={plan?.aviso_pausa ?? null}
      sinActivar={sinActivar}
    />
  )
  // Al abrir la pestaña se vuelve a pedir: si esa recarga falla, el plan que ya se tenía sigue valiendo.
  if (consulta.data !== undefined) return suyo(consulta.data)
  return (
    <Consulta consulta={consulta} cargando="Cargando su plan…" error="No pudimos cargar su plan.">
      {suyo}
    </Consulta>
  )
}

/** Lo que le cubre el plan a este peludo, con su cupo dicho de frente (nada de «ilimitado»). */
function PlanPeludo({
  nombre,
  plan,
  aviso,
  sinActivar,
}: {
  nombre: string
  plan?: { plan: string; valor_mensual: string; afiliado_desde?: string; beneficios: BeneficioPortal[] }
  /** Con cuotas vencidas, qué sigue y qué no: los beneficios no se marcan como disponibles. */
  aviso: string | null
  /** Unidad 66: la afiliación en línea por aprobar o rechazada. */
  sinActivar: SinActivar | null
}) {
  if (!plan && sinActivar)
    return <AvisoSinActivar sinActivar={sinActivar} detalle="Su plan queda activo cuando nuestro equipo apruebe tu afiliación." />
  if (!plan) return <p className="apagado">{nombre} no está en un plan vigente.</p>
  const enCarencia = plan.beneficios.some((b) => b.empieza)
  return (
    <section className="bloque" aria-labelledby="plan-peludo-titulo">
      <h3 id="plan-peludo-titulo">
        {plan.plan} · <span className="numero">{moneda(plan.valor_mensual)}</span> al mes
      </h3>
      {aviso && <p className="portal-aviso">{aviso}</p>}
      {/* Un contrato puede registrarse antes de que empiece: entonces aún no ha entrado. */}
      {enCarencia && plan.afiliado_desde && plan.afiliado_desde <= hoyISO() && (
        <p className="apagado">
          {nombre} entró al plan el {fechaEnPalabras(plan.afiliado_desde)}. Lo que lleva fecha empieza ese día.
        </p>
      )}
      <ul className="beneficios">
        {/* En carencia sigue en su sitio, con su fecha y sin el visto (composición A, 2026-12-25). */}
        {plan.beneficios.map((b) => (
          <li key={b.beneficio_codigo} className={b.empieza ? 'beneficio-en-espera' : undefined}>
            {!aviso && <Icono nombre={b.empieza ? 'calendario' : 'check'} size={14} />} {b.nombre}: {cupo(b)}
            {b.cobertura_pct < 100 && ` · cubre el ${b.cobertura_pct} %`}
          </li>
        ))}
      </ul>
    </section>
  )
}
