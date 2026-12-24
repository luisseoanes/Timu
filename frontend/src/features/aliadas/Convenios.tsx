import * as Menu from '@radix-ui/react-dropdown-menu'
import { useId, useState } from 'react'

import { Consulta } from '@/components/Consulta'
import { Icono } from '@/components/Icono'
import { Modal } from '@/components/Modal'
import { usePlanes } from '@/features/catalogos'
import { mensajeError } from '@/lib/errores'
import { fechaCompacta, hoyISO, moneda } from '@/lib/formato'
import type { ClinicaRead, ConvenioRead } from '@/types'

import { useConvenios, useCorregirConvenio, useCrearConvenio, useTerminarConvenio, type DatosConvenio } from './api'
import { cobertura } from './remision'

/** Una fecha que no se parte entre dos líneas. */
const entera = (dia: string) => fechaCompacta(dia).replaceAll(' ', '\u00a0')

/** Desde cuándo y hasta cuándo, según cómo está. */
function vigencia({ estado, vigente_desde, vigente_hasta }: ConvenioRead): string {
  const desde = entera(vigente_desde)
  const hasta = vigente_hasta && entera(vigente_hasta)
  if (estado === 'vencido') return `Venció el ${hasta}`
  // Uno terminado antes de empezar no tuvo un último día.
  if (estado === 'terminado') return hasta ? `Terminó el ${hasta}` : 'Terminado antes de empezar'
  if (estado === 'futuro') return `Empieza el ${desde}${hasta ? `, hasta el ${hasta}` : ''}`
  return hasta ? `${desde} a ${hasta}` : `Desde el ${desde}`
}

/** Cómo se llama un plan en la tabla y en la ventana. `/planes` solo da los que se venden. */
function useNombrePlan() {
  const planes = usePlanes()
  return (id: string | null) =>
    id ? (planes.data?.find((p) => p.id === id)?.nombre ?? (planes.isSuccess ? 'Un plan que ya no se vende' : '…')) : 'Todos los planes'
}

/** Los convenios de un aliado: con los vigentes se remite (6.22). Los que ya no valen, plegados. */
export function Convenios({ aliado, gestiona }: { aliado: ClinicaRead; gestiona: boolean }) {
  const convenios = useConvenios(aliado.id)
  const [corrigiendo, setCorrigiendo] = useState<ConvenioRead | null>(null)
  const [terminando, setTerminando] = useState<ConvenioRead | null>(null)
  const nombrePlan = useNombrePlan()
  const vigentes = convenios.data?.filter((c) => c.estado === 'vigente') ?? []
  const hayFuturo = convenios.data?.some((c) => c.estado === 'futuro') ?? false
  const seLeRemite = aliado.activa && aliado.recibe_remisiones
  /** «Radiografía», y si hay otro del mismo beneficio, cuál: terminar no se deshace. */
  function cual(c: ConvenioRead): string {
    // Se mira si hay otro, sin contar con este: la lista se recarga con la ventana abierta y puede salir ya terminado.
    const hayOtro = convenios.data?.some((x) => x.id !== c.id && x.estado !== 'terminado' && x.beneficio.trim().toLowerCase() === c.beneficio.trim().toLowerCase())
    if (!hayOtro) return c.beneficio
    const cuando = vigencia(c).replaceAll('\u00a0', ' ')
    return `${c.beneficio} (${nombrePlan(c.plan_id)}, ${cuando.charAt(0).toLowerCase()}${cuando.slice(1)})`
  }
  const tabla = (filas: ConvenioRead[], nombre: string) => (
    <TablaConvenios filas={filas} nombre={nombre} cual={cual} acciones={gestiona ? { onCorregir: setCorrigiendo, onTerminar: setTerminando } : undefined} />
  )

  return (
    <section className="bloque" aria-labelledby="clinica-convenios">
      <h3 id="clinica-convenios">Convenios</h3>
      <Consulta
        consulta={convenios}
        cargando="Cargando los convenios…"
        error="No fue posible cargar los convenios."
        vacio={
          !aliado.recibe_remisiones
            ? 'Sin convenios. Solo se le remite a una clínica o a un especialista.'
            : gestiona
              ? 'Sin convenios: no se le puede remitir hasta registrar uno.'
              : 'Sin convenios: no se le puede remitir.'
        }
        estaVacio={(d) => d.length === 0}
      >
        {(d) => {
          const sirven = [...vigentes, ...d.filter((c) => c.estado === 'futuro')]
          const pasados = d.filter((c) => c.estado === 'vencido' || c.estado === 'terminado')
          return (
            <>
              {vigentes.length === 0 && aliado.recibe_remisiones && (
                <p className="apagado">
                  {!aliado.activa
                    ? 'Ningún convenio vigente.'
                    : hayFuturo
                      ? 'Ningún convenio vigente: no se le puede remitir hasta que empiece el siguiente.'
                      : 'Ningún convenio vigente: no se le puede remitir hasta registrar uno.'}
                </p>
              )}
              {sirven.length > 0 && tabla(sirven, 'Convenios vigentes y por empezar')}
              {pasados.length > 0 && (
                <details className="convenios-pasados">
                  <summary>Ya no valen ({pasados.length})</summary>
                  {tabla(pasados, 'Convenios que ya no valen')}
                </details>
              )}
            </>
          )
        }}
      </Consulta>
      {corrigiendo && <EditorConvenio aliado={aliado} convenio={corrigiendo} cual={cual(corrigiendo)} onCerrar={() => setCorrigiendo(null)} />}
      {terminando && (
        <TerminarConvenio
          convenio={terminando}
          cual={cual(terminando)}
          sinOtro={
            !seLeRemite || terminando.estado !== 'vigente' || vigentes.some((c) => c.id !== terminando.id)
              ? null
              : hayFuturo
                ? 'Es el único vigente, así que no se le podrá remitir hasta que empiece el siguiente.'
                : 'Es el único vigente, así que no se le podrá remitir hasta registrar otro.'
          }
          onCerrar={() => setTerminando(null)}
        />
      )}
    </section>
  )
}

function TablaConvenios({
  filas,
  nombre,
  cual,
  acciones,
}: {
  filas: ConvenioRead[]
  nombre: string
  cual: (c: ConvenioRead) => string
  acciones?: { onCorregir: (c: ConvenioRead) => void; onTerminar: (c: ConvenioRead) => void }
}) {
  const nombrePlan = useNombrePlan()
  return (
    <div className="scroll-x">
      <table className="tabla tabla-apilable bandeja-tabla convenios-tabla" aria-label={nombre}>
        <thead>
          <tr>
            <th>Beneficio</th>
            <th>Cubre</th>
            <th>Tarifa</th>
            <th>Vigencia</th>
            {acciones && (
              <th>
                <span className="sr-only">Acciones</span>
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {filas.map((c) => (
            <tr key={c.id}>
              <td className="principal" data-etiqueta="Beneficio">
                {c.beneficio}
                <div className="bandeja-detalle">
                  <span>{nombrePlan(c.plan_id)}</span>
                </div>
              </td>
              <td data-etiqueta="Cubre">
                <span className="numero sin-cortes">{cobertura(c)}</span>
              </td>
              <td data-etiqueta="Tarifa">
                <span className="numero sin-cortes">{c.tarifa ? moneda(c.tarifa) : '—'}</span>
              </td>
              <td data-etiqueta="Vigencia">
                <span className="numero">{vigencia(c)}</span>
              </td>
              {acciones && (
                <td className="tabla-acciones">
                  {c.estado !== 'terminado' && (
                    <Menu.Root modal={false}>
                      <Menu.Trigger className="btn btn-plano btn-icono" aria-label={`Más acciones con el convenio de ${cual(c)}`}>
                        <Icono nombre="puntos" size={18} />
                      </Menu.Trigger>
                      <Menu.Portal>
                        <Menu.Content className="menu" align="end" sideOffset={6}>
                          <Menu.Item className="menu-item" onSelect={() => acciones.onCorregir(c)}>
                            Corregir
                          </Menu.Item>
                          {c.estado !== 'vencido' && (
                            <>
                              <Menu.Separator className="menu-separador" />
                              <Menu.Item className="menu-item menu-item-peligro" onSelect={() => acciones.onTerminar(c)}>
                                Terminar
                              </Menu.Item>
                            </>
                          )}
                        </Menu.Content>
                      </Menu.Portal>
                    </Menu.Root>
                  )}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Un importe como lo escribe un campo numérico: «120000.00» de la API es «120000». */
const numero = (valor: string | number | null | undefined) => (valor == null || valor === '' ? '' : String(Number(valor)))

/** Crear o corregir un convenio. Al corregir se manda solo lo que cambia. */
export function EditorConvenio({ aliado, convenio, cual, onCerrar }: { aliado: ClinicaRead; convenio?: ConvenioRead; cual?: string; onCerrar: () => void }) {
  const crear = useCrearConvenio(aliado.id)
  const corregir = useCorregirConvenio(aliado.id)
  const planes = usePlanes()
  const id = useId()
  const guardar = convenio ? corregir : crear
  const antes: Record<keyof DatosConvenio, string> = {
    beneficio: convenio?.beneficio ?? '',
    plan_id: convenio?.plan_id ?? '',
    cobertura_pct: numero(convenio?.cobertura_pct ?? 100),
    tarifa: numero(convenio?.tarifa),
    tope_cubierto: numero(convenio?.tope_cubierto),
    vigente_desde: convenio?.vigente_desde ?? hoyISO(),
    vigente_hasta: convenio?.vigente_hasta ?? '',
  }

  function enviar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const d = new FormData(e.currentTarget)
    const texto = (campo: keyof DatosConvenio) => String(d.get(campo) ?? '').trim()
    const opcional = (campo: keyof DatosConvenio) => texto(campo) || null
    const datos: DatosConvenio = {
      beneficio: texto('beneficio'),
      plan_id: opcional('plan_id'),
      cobertura_pct: Number(texto('cobertura_pct')),
      tarifa: opcional('tarifa'),
      tope_cubierto: opcional('tope_cubierto'),
      vigente_desde: texto('vigente_desde'),
      vigente_hasta: opcional('vigente_hasta'),
    }
    if (!convenio) {
      // Lo que se deja vacío no se manda.
      crear.mutate(Object.fromEntries(Object.entries(datos).filter(([, v]) => v !== null)) as unknown as DatosConvenio, { onSuccess: onCerrar })
      return
    }
    const cambios = Object.fromEntries(Object.entries(datos).filter(([campo, v]) => String(v ?? '') !== antes[campo as keyof DatosConvenio]))
    if (Object.keys(cambios).length === 0) return onCerrar()
    corregir.mutate({ id: convenio.id, ...cambios }, { onSuccess: onCerrar })
  }

  return (
    <Modal
      abierto
      onCambio={(v) => !v && onCerrar()}
      titulo={convenio ? `Corregir el convenio de ${cual ?? convenio.beneficio}` : `Convenio con ${aliado.nombre}`}
      descripcion={convenio?.con_remisiones ? 'Las remisiones ya emitidas conservan la cobertura con que salieron.' : undefined}
      pie={
        <button className="btn btn-primario" type="submit" form={`${id}-convenio`} disabled={guardar.isPending}>
          {guardar.isPending ? 'Guardando…' : 'Guardar convenio'}
        </button>
      }
    >
      <form id={`${id}-convenio`} className="formulario" onSubmit={enviar}>
        <label className="campo ancho">
          <span>Beneficio</span>
          <input className="input" name="beneficio" required minLength={3} maxLength={160} defaultValue={antes.beneficio} placeholder="Ej.: Radiografía, hospitalización" />
        </label>
        <div className="campo">
          <label htmlFor={`${id}-plan`}>Plan</label>
          {/* Con los planes cargados: antes, el suyo no estaría entre las opciones. */}
          <select id={`${id}-plan`} className="input" name="plan_id" defaultValue={antes.plan_id} key={planes.isSuccess ? 'con-planes' : 'sin-planes'}>
            <option value="">Todos los planes</option>
            {planes.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nombre}
              </option>
            ))}
            {antes.plan_id && !planes.data?.some((p) => p.id === antes.plan_id) && (
              <option value={antes.plan_id}>{planes.isSuccess ? 'Un plan que ya no se vende' : '…'}</option>
            )}
          </select>
        </div>
        <div className="campo">
          <label htmlFor={`${id}-cobertura`}>Cobertura (%)</label>
          <input id={`${id}-cobertura`} className="input" name="cobertura_pct" type="number" min={0} max={100} defaultValue={antes.cobertura_pct} required aria-describedby={`${id}-cobertura-ayuda`} />
          <p className="campo-ayuda" id={`${id}-cobertura-ayuda`}>
            En una consulta no se usa, manda el plan de la familia.
          </p>
        </div>
        <div className="campo">
          <label htmlFor={`${id}-tarifa`}>Tarifa acordada (COP, opcional)</label>
          <input id={`${id}-tarifa`} className="input" name="tarifa" type="number" min={1} step="any" defaultValue={antes.tarifa} aria-describedby={`${id}-tarifa-ayuda`} />
          <p className="campo-ayuda" id={`${id}-tarifa-ayuda`}>
            Solo informativa. No limita lo que cobra la clínica.
          </p>
        </div>
        <label className="campo">
          <span>Tope cubierto (COP, opcional)</span>
          <input className="input" name="tope_cubierto" type="number" min={1} step="any" defaultValue={antes.tope_cubierto} />
        </label>
        <label className="campo">
          <span>Vigente desde</span>
          <input className="input" name="vigente_desde" type="date" defaultValue={antes.vigente_desde} required />
        </label>
        <label className="campo">
          <span>Vigente hasta (opcional)</span>
          <input className="input" name="vigente_hasta" type="date" defaultValue={antes.vigente_hasta} />
        </label>
        {guardar.isError && (
          <p className="error ancho" role="alert">
            {mensajeError(guardar.error, 'No fue posible guardar el convenio.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

/** Terminar es inmediato y no se deshace. Un fin futuro se escribe en «Vigente hasta». */
function TerminarConvenio({ convenio, cual, sinOtro, onCerrar }: { convenio: ConvenioRead; cual: string; sinOtro: string | null; onCerrar: () => void }) {
  const terminar = useTerminarConvenio(convenio.clinica_id)
  // Cerrarla a mitad parecería que se mantuvo.
  const cerrar = () => !terminar.isPending && onCerrar()
  return (
    <Modal
      abierto
      onCambio={(v) => !v && cerrar()}
      titulo={`Terminar el convenio de ${cual}`}
      descripcion={
        convenio.estado === 'futuro'
          ? 'No llegará a servir para remitir. No se puede deshacer.'
          : `Deja de servir desde ahora para remitir. Las remisiones ya emitidas siguen valiendo. No se puede deshacer.${sinOtro ? ` ${sinOtro}` : ''}`
      }
      pie={
        <>
          <button className="btn btn-secundario" type="button" disabled={terminar.isPending} onClick={cerrar}>
            Mantenerlo
          </button>
          {/* Sin `disabled`: perdería el foco, y si falla hay que repetirlo desde aquí. */}
          <button
            className="btn btn-peligro"
            type="button"
            aria-disabled={terminar.isPending || undefined}
            onClick={() => !terminar.isPending && terminar.mutate(convenio.id, { onSuccess: onCerrar })}
          >
            {terminar.isPending ? 'Terminando…' : 'Terminar convenio'}
          </button>
        </>
      }
    >
      {/* Sin error no hay cuerpo: uno vacío dejaría un hueco sobre el pie. */}
      {terminar.isError ? (
        <p className="error" role="alert">
          {mensajeError(terminar.error, 'No fue posible terminarlo. Intenta de nuevo.')}
        </p>
      ) : undefined}
    </Modal>
  )
}
