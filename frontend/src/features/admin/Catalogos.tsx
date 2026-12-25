import { useState } from 'react'

import { Consulta } from '@/components/Consulta'
import { Insignia } from '@/components/Distintivo'
import { Icono } from '@/components/Icono'
import { Modal } from '@/components/Modal'
import { MODO_EN_FRASE, MODOS_ATENCION, NOMBRE_MODO_ATENCION, nombreModalidad, useBeneficios, useEspecies, useTiposServicio } from '@/features/catalogos'
import { mensajeError } from '@/lib/errores'
import type { EsquemaPreventivoRead, ModoAtencion, ModoCambiado, PlanRead, TipoBeneficioRead, TipoServicioRead } from '@/types'

import { useActivarCatalogo, useCambiarBeneficio, useCambiarClinica, useCambiarModoAtencion, useCiudadesTodas, useEsquemas, usePlanesAdmin } from './api'

type Catalogo = 'ciudades' | 'tipos-servicio' | 'esquemas-preventivos'

// Lo que deja de pasar al apagar cada catálogo (catalogos, servicios y preventivos en el backend).
const AL_APAGAR: Record<Catalogo, string> = {
  ciudades: 'La ciudad deja de ofrecerse en afiliaciones y servicios nuevos. Lo que ya existe en ella sigue.',
  'tipos-servicio': 'Ya no se pueden agendar servicios nuevos de este tipo. Los que ya están programados siguen.',
  'esquemas-preventivos': 'Deja de programarse a las mascotas que entran. Lo que ya está programado se conserva.',
}

/** Lo que deja el cambio de modo (D4, decidido el 2026-12-06): lo agendado sigue, y Administración
 * decide si lo reprograma. Donde se va a domicilio no hay nada que decidir. */
function trasCambiarModo({ ciudad, visitas_en_casa_agendadas: n }: ModoCambiado): string {
  const queda = `${ciudad.nombre} queda ${MODO_EN_FRASE[ciudad.modo_atencion]}.`
  if (ciudad.modo_atencion === 'a_domicilio') return queda
  if (n === 0) return `${queda} No hay visitas en casa programadas allí.`
  const visitas = n === 1 ? 'Sigue programada 1 visita en casa' : `Siguen programadas ${n} visitas en casa`
  return `${queda} ${visitas}: Administración decide si ${n === 1 ? 'la reprograma' : 'las reprograma'}.`
}

/** «Colita Feliz y Mi Amigo Fiel»: varios nombres en una frase. */
function enFrase(nombres: string[]): string {
  return nombres.length <= 1 ? (nombres[0] ?? '') : `${nombres.slice(0, -1).join(', ')} y ${nombres[nombres.length - 1]}`
}

/** Lo que cambia si `tipo` pasa a gastar `elegido` (unidad 72b, parte 2, decidido con el usuario el
 * 2026-12-20). El cupo se cuenta por beneficio al consultarlo (`servicios._usos`), así que vale desde
 * ya. Deja de cubrir el tipo el plan que daba el beneficio de antes y no da el nuevo: el que no
 * daba ninguno de los dos ya no lo cubría. Y un tipo apagado sigue gastando, porque lo que tenía
 * programado cuenta en el cupo (revisor de diseño de la 72b, parte 2). */
function efectosDeGastar(
  tipo: TipoServicioRead,
  elegido: string,
  beneficios: TipoBeneficioRead[],
  tipos: TipoServicioRead[],
  planes: PlanRead[],
): { cobertura: string | null; otros: string[] } | null {
  if (elegido === tipo.beneficio_codigo) return null
  const nombre = (codigo: string) => beneficios.find((b) => b.codigo === codigo)?.nombre ?? codigo
  const dan = (p: PlanRead, codigo: string) => p.beneficios.some((b) => b.beneficio_codigo === codigo)
  const actual = tipo.beneficio_codigo
  const otros = ['El cupo se cuenta así desde que guardes, también con lo ya agendado este periodo.']
  // Uno inactivo también se nombra, porque sus familias pierden la cobertura, y se dice que no se vende (2026-12-25).
  const pierden = planes.filter((p) => dan(p, actual) && !dan(p, elegido)).map((p) => (p.activo ? p.nombre : `${p.nombre} (no se vende)`))
  const uno = pierden.length === 1
  const cobertura =
    pierden.length > 0 ? `${enFrase(pierden)} no ${uno ? 'da' : 'dan'} ${nombre(elegido)}, así que ${uno ? 'deja' : 'dejan'} de cubrir ${tipo.nombre}.` : null
  const loGastaOtro = tipos.some((t) => t.codigo !== tipo.codigo && t.beneficio_codigo === actual)
  if (!loGastaOtro && planes.some((p) => dan(p, actual))) {
    otros.push(`Ningún otro tipo gasta ${nombre(actual)}: los planes que lo dan lo siguen mostrando a las familias, pero nada lo usa.`)
  }
  return { cobertura, otros }
}

interface Apagando {
  catalogo: Catalogo
  codigo: string
  nombre: string
}

/** Catálogos maestros: no se borran (hay registros que los referencian), se apagan. Apagar dice qué
 * deja de pasar y se confirma; encender es directo. */
export function Catalogos() {
  const ciudades = useCiudadesTodas()
  const tipos = useTiposServicio()
  const esquemas = useEsquemas()
  const especies = useEspecies()
  const activar = useActivarCatalogo()
  const cambiarModo = useCambiarModoAtencion()
  const cambiarClinica = useCambiarClinica()
  const beneficios = useBeneficios()
  const [gastando, setGastando] = useState<TipoServicioRead | null>(null)
  const [gastaAhora, setGastaAhora] = useState<string | null>(null)
  const nombreBeneficio = (codigo: string) => beneficios.data?.find((b) => b.codigo === codigo)?.nombre ?? codigo
  const [apagando, setApagando] = useState<Apagando | null>(null)
  const nombreEspecie = (codigo: string) => especies.data?.find((e) => e.codigo === codigo)?.nombre ?? codigo

  return (
    <div className="pila">
      {(activar.isError || cambiarModo.isError || cambiarClinica.isError) && (
        <p className="error" role="alert">
          {mensajeError(activar.error ?? cambiarModo.error ?? cambiarClinica.error, 'No fue posible actualizar el catálogo.')}
        </p>
      )}
      <div className="dos-columnas">
        <section className="tarjeta">
          <div className="tarjeta-cabeza">
            <h2>
              Ciudades con cobertura{' '}
              {ciudades.data && (
                <span className="apagado numero">
                  {ciudades.data.filter((c) => c.activa).length} de {ciudades.data.length}
                </span>
              )}
            </h2>
          </div>
          <p className="admin-nota">
            {AL_APAGAR.ciudades} La atención en casa dice dónde va TIMU a domicilio: sin domicilio no se agendan visitas
            en casa, y en la zona céntrica se avisa a quien agenda. «Clínica» marca si sus familias agendan la consulta en
            la clínica de TIMU.
          </p>
          <Consulta consulta={ciudades} cargando="Cargando las ciudades…" error="No fue posible cargar las ciudades.">
            {(d) =>
              d.map((c) => (
                <div key={c.codigo} className="fila catalogo-ciudad">
                  <span className="fila-cuerpo">
                    <strong>{c.nombre}</strong>
                    <span>{c.departamento}</span>
                  </span>
                  {/* Solo donde se opera: en una ciudad apagada no se agenda nada. */}
                  {c.activa && (
                    <select
                      className="input catalogo-modo"
                      aria-label={`Atención en casa en ${c.nombre}`}
                      value={c.modo_atencion}
                      disabled={cambiarModo.isPending}
                      onChange={(e) => cambiarModo.mutate({ codigo: c.codigo, modo_atencion: e.target.value as ModoAtencion })}
                    >
                      {MODOS_ATENCION.map((m) => (
                        <option key={m} value={m}>
                          {NOMBRE_MODO_ATENCION[m]}
                        </option>
                      ))}
                    </select>
                  )}
                  {c.activa && (
                    <label className="catalogo-clinica">
                      <input
                        type="checkbox"
                        checked={c.a_la_clinica}
                        disabled={cambiarClinica.isPending}
                        onChange={(e) => cambiarClinica.mutate({ codigo: c.codigo, a_la_clinica: e.target.checked })}
                        aria-label={`Las familias de ${c.nombre} van a la clínica`}
                      />
                      Clínica
                    </label>
                  )}
                  <Interruptor nombre={c.nombre} activo={c.activa} pendiente={activar.isPending} onApagar={() => setApagando({ catalogo: 'ciudades', codigo: c.codigo, nombre: c.nombre })} onEncender={() => activar.mutate({ catalogo: 'ciudades', codigo: c.codigo, activo: true })} />
                </div>
              ))
            }
          </Consulta>
          {cambiarModo.data && (
            <p className="aviso-ok" role="status">
              {trasCambiarModo(cambiarModo.data)}
            </p>
          )}
        </section>
        <div className="pila">
          <section className="tarjeta">
            <div className="tarjeta-cabeza">
              <h2>Tipos de servicio</h2>
            </div>
            <p className="admin-nota">{AL_APAGAR['tipos-servicio']}</p>
            <Consulta consulta={tipos} cargando="Cargando los tipos…" error="No fue posible cargar los tipos.">
              {(d) =>
                d.map((t) => (
                  <div key={t.codigo} className="fila">
                    <span className="fila-cuerpo">
                      <strong>{t.nombre}</strong>
                      {/* Un solo texto: dentro de .fila-cuerpo cada span es un bloque y partía la línea. */}
                      <span>
                        {`${nombreModalidad(t.modalidad)} · ${t.duracion_min} min${t.requiere_autorizacion ? ' · requiere autorización' : ''} · gasta ${nombreBeneficio(t.beneficio_codigo)} `}
                        {/* El «·» y «Cambiar» van juntos: si no caben, bajan los dos. */}
                        <span className="catalogo-gasta-accion">
                          ·{' '}
                          <button
                            className="btn btn-plano btn-accion catalogo-gasta"
                            type="button"
                            onClick={() => {
                              setGastaAhora(null)
                              setGastando(t)
                            }}
                            aria-label={`Cambiar lo que gasta ${t.nombre}`}
                          >
                            Cambiar
                          </button>
                        </span>
                      </span>
                    </span>
                    <Interruptor nombre={t.nombre} activo={t.activo} pendiente={activar.isPending} onApagar={() => setApagando({ catalogo: 'tipos-servicio', codigo: t.codigo, nombre: t.nombre })} onEncender={() => activar.mutate({ catalogo: 'tipos-servicio', codigo: t.codigo, activo: true })} />
                  </div>
                ))
              }
            </Consulta>
            {gastaAhora && (
              <p className="aviso-ok" role="status">
                {gastaAhora}
              </p>
            )}
          </section>
          <section className="tarjeta">
            <div className="tarjeta-cabeza">
              <h2>Esquemas preventivos</h2>
            </div>
            <p className="admin-nota">{AL_APAGAR['esquemas-preventivos']}</p>
            <Consulta consulta={esquemas} cargando="Cargando los esquemas…" error="No fue posible cargar los esquemas.">
              {(d) =>
                d.map((e) => (
                  <div key={e.codigo} className="fila">
                    <span className="fila-cuerpo">
                      <strong>{e.nombre}</strong>
                      <span>{`${nombreEspecie(e.especie_codigo)} · ${pauta(e)}`}</span>
                    </span>
                    <Interruptor nombre={e.nombre} activo={e.activo} pendiente={activar.isPending} onApagar={() => setApagando({ catalogo: 'esquemas-preventivos', codigo: e.codigo, nombre: e.nombre })} onEncender={() => activar.mutate({ catalogo: 'esquemas-preventivos', codigo: e.codigo, activo: true })} />
                  </div>
                ))
              }
            </Consulta>
          </section>
        </div>
      </div>
      {apagando && (
        <Modal
          abierto
          onCambio={(v) => !v && setApagando(null)}
          titulo={`Apagar ${apagando.nombre}`}
          descripcion={`${AL_APAGAR[apagando.catalogo]} Se puede volver a encender.`}
          pie={
            <>
              <button className="btn btn-secundario" type="button" onClick={() => setApagando(null)}>
                Dejarlo activo
              </button>
              <button
                className="btn btn-peligro"
                type="button"
                disabled={activar.isPending}
                onClick={() => activar.mutate({ catalogo: apagando.catalogo, codigo: apagando.codigo, activo: false }, { onSuccess: () => setApagando(null) })}
              >
                Apagar
              </button>
            </>
          }
        />
      )}
      {gastando && (
        <QueGasta
          tipo={gastando}
          tipos={tipos.data ?? []}
          beneficios={beneficios.data ?? []}
          onCerrar={() => setGastando(null)}
          onGuardado={(t) => {
            setGastando(null)
            setGastaAhora(`${t.nombre} gasta ahora ${nombreBeneficio(t.beneficio_codigo)}.`)
          }}
        />
      )}
    </div>
  )
}

/** Qué beneficio del plan gasta un tipo (unidad 72b, parte 2, decidido con el usuario el 2026-12-20):
 * dice antes de guardar qué cambia para los planes, porque el cupo se recuenta desde ya. */
function QueGasta({
  tipo,
  tipos,
  beneficios,
  onCerrar,
  onGuardado,
}: {
  tipo: TipoServicioRead
  tipos: TipoServicioRead[]
  beneficios: TipoBeneficioRead[]
  onCerrar: () => void
  onGuardado: (tipo: TipoServicioRead) => void
}) {
  const planes = usePlanesAdmin()
  const cambiar = useCambiarBeneficio()
  const [elegido, setElegido] = useState(tipo.beneficio_codigo)
  const efectos = efectosDeGastar(tipo, elegido, beneficios, tipos, planes.data ?? [])
  return (
    <Modal
      abierto
      onCambio={(v) => !v && onCerrar()}
      titulo={`Qué gasta ${tipo.nombre}`}
      descripcion="Cada servicio de este tipo descuenta del cupo de este beneficio del plan."
      pie={
        <>
          <button className="btn btn-secundario" type="button" onClick={onCerrar}>
            Cancelar
          </button>
          <button
            className="btn btn-primario"
            type="button"
            disabled={elegido === tipo.beneficio_codigo || planes.isPending || cambiar.isPending}
            onClick={() => cambiar.mutate({ codigo: tipo.codigo, beneficio_codigo: elegido }, { onSuccess: onGuardado })}
          >
            Guardar
          </button>
        </>
      }
    >
      <div className="pila">
        <label className="campo">
          <span>Beneficio del plan</span>
          <select className="input" value={elegido} onChange={(e) => setElegido(e.target.value)}>
            {beneficios.map((b) => (
              <option key={b.codigo} value={b.codigo}>
                {b.nombre}
              </option>
            ))}
          </select>
        </label>
        {planes.isError && (
          <p className="error" role="alert">
            {mensajeError(planes.error, 'No fue posible leer los planes para decir qué cambia.')}
          </p>
        )}
        {/* Lo único que cambia lo que reciben las familias va destacado; lo demás, en lista. */}
        {efectos?.cobertura && (
          <p className="aviso-alerta" role="status">
            <Icono nombre="alerta" size={16} /> <span>{efectos.cobertura}</span>
          </p>
        )}
        {efectos && (
          <ul className="catalogo-efectos" aria-label="Qué más cambia al guardar">
            {efectos.otros.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        )}
        {cambiar.isError && (
          <p className="error" role="alert">
            {mensajeError(cambiar.error, 'No fue posible guardar lo que gasta este tipo.')}
          </p>
        )}
      </div>
    </Modal>
  )
}

/** El estado escrito y lo que se puede hacer: apagar pide confirmación (quien lo llama abre la
 * ventana); encender es directo. */
function Interruptor({
  nombre,
  activo,
  pendiente,
  onApagar,
  onEncender,
}: {
  nombre: string
  activo: boolean
  pendiente: boolean
  onApagar: () => void
  onEncender: () => void
}) {
  return (
    <span className="catalogo-estado">
      {activo ? <Insignia tono="ok">Activo</Insignia> : <Insignia tono="neutro">Apagado</Insignia>}
      {activo ? (
        <button className="btn btn-plano" type="button" onClick={onApagar} aria-label={`Apagar ${nombre}`}>
          Apagar
        </button>
      ) : (
        <button className="btn btn-suave" type="button" disabled={pendiente} onClick={onEncender} aria-label={`Encender ${nombre}`}>
          Encender
        </button>
      )}
    </span>
  )
}

/** «3 dosis cada 21 días · refuerzo cada 365 días»; una sola dosis no tiene intervalo inicial. */
function pauta(e: EsquemaPreventivoRead): string {
  const iniciales = e.dosis_iniciales === 1 ? '1 dosis' : `${e.dosis_iniciales} dosis cada ${e.intervalo_inicial_dias} días`
  return e.intervalo_refuerzo_dias ? `${iniciales} · refuerzo cada ${e.intervalo_refuerzo_dias} días` : iniciales
}
