import { useState } from 'react'
import { Link } from 'react-router-dom'

import { Consulta } from '@/components/Consulta'
import { Insignia } from '@/components/Distintivo'
import { Icono } from '@/components/Icono'
import { useAuth } from '@/features/auth'
import { colorDeLinea } from '@/features/familias'
import { hoyISO } from '@/lib/formato'
import type { EstacionRead, MascotaRead } from '@/types'

import { AgendarModal, OrientacionModal } from './Agenda'
import { AvisoSinActivar } from './AvisoAfiliacion'
import { useMiCuenta, useMiFamilia, useMiLinea, useMiPlan, useMisServicios } from './api'
import { conProximoCobro, recorrido, vencidasDe } from './linea'
import { ConWhatsApp } from './Contacto'
import { LineaPortal } from './LineaPortal'
import { MarcasPlan } from './MarcasPlan'
import { estadoDelPlan, finDeLinea, frase, motivoSinAgendar } from './plan'
import { afiliacionSinActivar } from './sinActivar'

/**
 * R3-POR-01 El inicio del portal: la línea de la familia abierta en «hoy» (contrato de la
 * superficie, «Hoy, estás aquí»). Arriba, el plan con su estado dicho en una frase y los
 * peludos; debajo, lo vencido con su acción, la marca de hoy y lo que viene.
 */
export function PortalInicio() {
  const { usuario } = useAuth()
  const plan = useMiPlan()
  const cuenta = useMiCuenta()
  const linea = useMiLinea()
  const familia = useMiFamilia()
  const servicios = useMisServicios()
  const [agendando, setAgendando] = useState(false)
  const [orientacion, setOrientacion] = useState(false)
  const hoy = hoyISO()
  const estaciones = linea.data?.estaciones ?? []
  const sinAgendar = motivoSinAgendar(plan.data)
  // Sin cobertura no hay orientación virtual (unidad 64a): no se ofrece lo que el backend rechaza.
  const sinOrientacion = plan.data?.motivo_sin_orientacion ?? null
  const orden = (familia.data?.mascotas ?? []).map((m) => m.id)
  const sinActivar = afiliacionSinActivar(familia.data)

  return (
    <div className="portal-inicio" data-sin-plan={sinActivar ? 'true' : undefined}>
      <h1 className="portal-inicio-hola">Hola, {usuario?.nombre?.split(' ')[0]}</h1>

      {sinActivar ? (
        <div className="portal-plan">
          <AvisoSinActivar sinActivar={sinActivar} detalle={sinActivar.texto} />
        </div>
      ) : (
        <section className="portal-plan" aria-labelledby="portal-plan-titulo">
          <h2 id="portal-plan-titulo" className="sr-only">
            Tu plan
          </h2>
          <Consulta consulta={plan} cargando="Cargando tu plan…" error="No pudimos cargar tu plan.">
            {(p) => (
              <>
                <div className="portal-plan-nombre">
                  {p && <MarcasPlan plan={p} />}
                  {p && <Insignia tono={estadoDelPlan(p.estado, p.cobertura_vuelve).tono}>{estadoDelPlan(p.estado, p.cobertura_vuelve).label}</Insignia>}
                </div>
                <p className="portal-plan-frase">
                  <ConWhatsApp texto={frase(p, linea.data ? vencidas(estaciones, 'cuota') : null)} />
                </p>
                {/* Qué sigue disponible con cuotas vencidas, de frente (R4-CIE-02); lo dice el backend. */}
                {p?.aviso_pausa && <p className="portal-aviso">{p.aviso_pausa}</p>}
                {/* Cómo es la atención en casa en su municipio (unidad 70): de frente, junto a su plan. */}
                {p?.atencion_en_casa && <p className="portal-aviso">{p.atencion_en_casa}</p>}
              </>
            )}
          </Consulta>
          {(sinAgendar === null || sinOrientacion === null) && (
            <div className="acciones">
              {sinAgendar === null && (
                <button className="btn btn-secundario" type="button" onClick={() => setAgendando(true)}>
                  <Icono nombre="calendario" size={18} /> Agendar una cita
                </button>
              )}
              {sinOrientacion === null && (
                <button className="btn btn-secundario" type="button" onClick={() => setOrientacion(true)}>
                  <Icono nombre="mensaje" size={18} /> Hablar con un veterinario
                </button>
              )}
            </div>
          )}
        </section>
      )}

      <section className="portal-peludos" aria-labelledby="portal-peludos-titulo">
        <h2 id="portal-peludos-titulo" className="sr-only">
          Tus peludos
        </h2>
        <Consulta consulta={familia} cargando="Cargando tus peludos…" error="No pudimos cargar tus peludos.">
          {(f) => (
            <ul className="portal-peludos-lista">
              {(f.mascotas ?? [])
                .filter((m) => m.activa)
                .map((m) => (
                  <li key={m.id}>
                    {/* Sin plan no se afirma que esté al día. */}
                    <AccesoPeludo mascota={m} vencidos={linea.data && !sinActivar ? vencidasDe(estaciones, m.id) : null} />
                  </li>
                ))}
            </ul>
          )}
        </Consulta>
      </section>

      {!sinActivar && (
        <section className="portal-linea" aria-labelledby="portal-linea-titulo">
          <h2 id="portal-linea-titulo" className="sr-only">
            Lo que toca
          </h2>
          <Consulta
            consulta={linea}
            cargando="Cargando tus cuotas, vacunas, desparasitaciones y visitas…"
            error="No pudimos cargar tus cuotas, vacunas, desparasitaciones y visitas."
            vacio="Nada pendiente. Cuando tengas una cuota, una vacuna o una visita, la verás aquí."
            estaVacio={(l) => l.estaciones.length === 0 && !cuenta.data?.proximo_cobro}
          >
            {(l) => (
              <LineaPortal
                elementos={recorrido(conProximoCobro(l.estaciones, cuenta.data?.proximo_cobro, hoy), hoy, orden)}
                hoy={hoy}
                color={colorDeLinea(l.planes)}
                planes={l.planes}
                fin={finDeLinea(plan.data)}
                cuenta={cuenta.data ?? null}
                servicios={servicios.data ?? []}
                sinAgendar={sinAgendar}
                onAgendar={() => setAgendando(true)}
                sinDomicilioEn={plan.data?.modo_atencion === 'sin_domicilio' ? (familia.data?.ciudad ?? null) : null}
                etiqueta="Tu línea: lo vencido, hoy y lo que viene"
              />
            )}
          </Consulta>
        </section>
      )}

      <AgendarModal abierto={agendando} onCerrar={() => setAgendando(false)} />
      <OrientacionModal abierto={orientacion} onCerrar={() => setOrientacion(false)} />
    </div>
  )
}

/** Un peludo con su foto (o su huella) y lo que tiene vencido, que abre su ficha. */
export function AccesoPeludo({
  mascota,
  vencidos,
  detalle,
}: {
  mascota: MascotaRead
  /** null mientras no se sabe: sin la línea no se afirma que esté al día. */
  vencidos: number | null
  detalle?: string
}) {
  return (
    <Link className="acceso-peludo" to={`/portal/mascotas/${mascota.id}`}>
      <span className="acceso-peludo-foto" aria-hidden="true">
        {mascota.foto_url ? <img src={mascota.foto_url} alt="" /> : <Icono nombre="huella" size={20} />}
      </span>
      <span className="acceso-peludo-texto">
        <strong>{mascota.nombre}</strong>
        {detalle && <span>{detalle}</span>}
        {vencidos !== null &&
          (vencidos > 0 ? (
            <span className="acceso-peludo-vencidos">
              {vencidos} {vencidos === 1 ? 'vencido' : 'vencidos'}
            </span>
          ) : (
            <span>Al día</span>
          ))}
      </span>
    </Link>
  )
}

function vencidas(estaciones: EstacionRead[], tipo: EstacionRead['tipo']): number {
  return estaciones.filter((e) => e.tipo === tipo && e.estado === 'vencida').length
}
