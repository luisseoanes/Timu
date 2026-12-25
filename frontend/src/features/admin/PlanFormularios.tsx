import { useId, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { Modal } from '@/components/Modal'
import { useBeneficios, useCiudades, useEspecies } from '@/features/catalogos'
import { mensajeError } from '@/lib/errores'
import type { ColorPlan, PlanRead } from '@/types'

import {
  useActualizarPlan,
  useCrearPlan,
  useGuardarBeneficios,
  useGuardarCiudades,
  useGuardarTarifas,
  type Beneficio,
  type CondicionesPlan,
  type Tarifas,
} from './api'
import { COLORES, ETIQUETA_PELUDOS, LARGOS, PERIODOS, tarifa, valorLargo } from './planes'

// Las ventanas de crear y editar un plan, con sus campos (R2-PAN-10), separadas del listado y la
// ficha de `Planes.tsx`.

export function NuevoPlan({ abierto, onCerrar }: { abierto: boolean; onCerrar: () => void }) {
  const crear = useCrearPlan()
  const [aviso, setAviso] = useState<string | null>(null)
  const [params, setParams] = useSearchParams()
  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => {
        if (!v) {
          crear.reset()
          setAviso(null)
          onCerrar()
        }
      }}
      titulo="Nuevo plan"
      descripcion="Cada peludo paga la tarifa de su plan según cuántos peludos tiene la afiliación, aunque estén en planes distintos."
      pie={
        <button className="btn btn-primario" type="submit" form="nuevo-plan" disabled={crear.isPending}>
          Crear plan
        </button>
      }
    >
      <form
        id="nuevo-plan"
        className="formulario"
        onSubmit={(e) => {
          e.preventDefault()
          const d = new FormData(e.currentTarget)
          const datos = leerPlan(d)
          if (datos.ciudades.length === 0) {
            setAviso('Elige al menos una ciudad donde se vende el plan.')
            return
          }
          setAviso(null)
          crear.mutate(
            {
              codigo: String(d.get('codigo')).trim(),
              nombre: String(d.get('nombre')).trim(),
              descripcion: String(d.get('descripcion') ?? '').trim() || undefined,
              especies: d.getAll('especies').map(String),
              color: String(d.get('color')) as ColorPlan,
              ...leerCondiciones(d),
              ...datos,
            },
            {
              // Se abre su ficha: lo siguiente es configurar sus beneficios.
              onSuccess: (creado) => {
                const siguiente = new URLSearchParams(params)
                siguiente.set('plan', creado.id)
                setParams(siguiente)
                onCerrar()
              },
            },
          )
        }}
      >
        <label className="campo">
          <span>Código</span>
          <input className="input" name="codigo" required pattern="[a-z0-9_]+" />
        </label>
        <label className="campo">
          <span>Nombre</span>
          <input className="input" name="nombre" required />
        </label>
        <label className="campo ancho">
          <span>Descripción</span>
          <textarea className="input" name="descripcion" rows={2} />
        </label>
        <CampoColor />
        <CampoEspecies />
        <CamposPlan />
        <CamposCondiciones />
        {(aviso || crear.isError) && (
          <p className="error ancho" role="alert">
            {aviso ?? mensajeError(crear.error, 'No fue posible crear el plan.')}
          </p>
        )}
      </form>
    </Modal>
  )
}

/** Lo vacío viaja vacío: la API lo guarda sin valor y el registro no lo muestra. */
function leerCondiciones(d: FormData): CondicionesPlan {
  const texto = (campo: string) => String(d.get(campo) ?? '').trim()
  return { carencia: texto('carencia'), exclusiones: texto('exclusiones'), terminos_url: texto('terminos_url') }
}

/**
 * Lo que el registro en línea dice de frente junto a lo que cubre el plan (manual de marca:
 * «exclusiones y carencias, de frente»). Lo escribe TIMU; sin escribir, el registro no lo muestra.
 */
function CamposCondiciones({ plan }: { plan?: PlanRead }) {
  return (
    <fieldset className="ancho formulario">
      <legend className="ancho">Condiciones que ve quien se afilia</legend>
      <div className="campo ancho">
        <label htmlFor="plan-carencia">Carencia</label>
        <textarea id="plan-carencia" className="input" name="carencia" aria-describedby="plan-carencia-ayuda" rows={2} maxLength={2000} defaultValue={plan?.carencia ?? ''} />
        <span className="campo-ayuda" id="plan-carencia-ayuda">Desde cuándo aplica cada beneficio. Vacío: el registro no dice nada de la carencia.</span>
      </div>
      <div className="campo ancho">
        <label htmlFor="plan-exclusiones">Exclusiones</label>
        <textarea id="plan-exclusiones" className="input" name="exclusiones" rows={2} maxLength={2000} defaultValue={plan?.exclusiones ?? ''} />
      </div>
      <div className="campo ancho">
        <label htmlFor="plan-terminos">Enlace a los términos y condiciones</label>
        <input
          id="plan-terminos"
          className="input"
          name="terminos_url"
          aria-describedby="plan-terminos-ayuda"
          type="url"
          pattern="https://.*"
          placeholder="https://"
          defaultValue={plan?.terminos_url ?? ''}
        />
        <span className="campo-ayuda" id="plan-terminos-ayuda">Solo https. Vacío: el registro no enlaza ningún documento.</span>
      </div>
    </fieldset>
  )
}

function leerPlan(d: FormData): { ciudades: string[]; tarifas: Tarifas } {
  const largo = (campo: string) => String(d.get(campo) ?? '').trim() || undefined
  return {
    ciudades: d.getAll('ciudades').map(String),
    tarifas: {
      por_peludos: [1, 2, 3, 4].map((n) => String(d.get(`tarifa_${n}`))) as Tarifas['por_peludos'],
      trimestral: largo('trimestral'),
      semestral: largo('semestral'),
      anual: largo('anual'),
    },
  }
}

/** El color con el que la interfaz reconoce el plan (manual de marca, secciones 4 y 10). */
function CampoColor({ actual = 'verde' }: { actual?: ColorPlan }) {
  const id = useId()
  return (
    <div className="campo">
      <label htmlFor={id}>Color del plan</label>
      <select className="input" id={id} name="color" defaultValue={actual} aria-describedby={`${id}-ayuda`}>
        {(Object.keys(COLORES) as ColorPlan[]).map((c) => (
          <option key={c} value={c}>
            {COLORES[c]}
          </option>
        ))}
      </select>
      <span className="campo-ayuda" id={`${id}-ayuda`}>
        Uno de los colores del logo; así se reconoce el plan en el panel y en el portal.
      </span>
    </div>
  )
}

function CampoEspecies() {
  const especies = useEspecies()
  return (
    <fieldset className="ancho acciones">
      <legend>Especies (ninguna marcada = todas)</legend>
      {especies.data
        ?.filter((e) => e.activa)
        .map((e) => (
          <label key={e.codigo} className="acciones">
            <input type="checkbox" name="especies" value={e.codigo} />
            <span>{e.nombre}</span>
          </label>
        ))}
    </fieldset>
  )
}

/** Ciudades donde se vende, las cuatro tarifas por número de peludos y los periodos largos. */
function CamposPlan({ plan }: { plan?: PlanRead }) {
  const ciudades = useCiudades()
  return (
    <>
      <fieldset className="ancho acciones">
        <legend>Ciudades donde se vende</legend>
        {ciudades.data
          ?.filter((c) => c.activa)
          .map((c) => (
            <label key={c.nombre} className="acciones">
              <input type="checkbox" name="ciudades" value={c.nombre} defaultChecked={plan?.ciudades.includes(c.nombre)} />
              <span>{c.nombre}</span>
            </label>
          ))}
      </fieldset>
      <fieldset className="ancho formulario">
        <legend className="ancho">Valor mensual por peludo (COP)</legend>
        {ETIQUETA_PELUDOS.map((etiqueta, i) => (
          <label key={etiqueta} className="campo">
            <span>{etiqueta}</span>
            <input
              className="input"
              name={`tarifa_${i + 1}`}
              type="number"
              min={1}
              required
              defaultValue={plan ? Number(tarifa(plan, i + 1)) : undefined}
            />
          </label>
        ))}
      </fieldset>
      <fieldset className="ancho formulario">
        <legend className="ancho">Pago por periodo con un solo peludo (COP, total; vacío = sin descuento)</legend>
        {LARGOS.map((periodo) => (
          <label key={periodo} className="campo">
            <span>{PERIODOS[periodo]}</span>
            <input
              className="input"
              name={periodo}
              type="number"
              min={1}
              defaultValue={valorLargo(plan, periodo)}
            />
          </label>
        ))}
      </fieldset>
    </>
  )
}

export function EditarPlan({ plan, onCerrar }: { plan: PlanRead; onCerrar: () => void }) {
  const catalogo = useBeneficios()
  const actualizar = useActualizarPlan()
  const guardarBeneficios = useGuardarBeneficios()
  const guardarTarifas = useGuardarTarifas()
  const guardarCiudades = useGuardarCiudades()
  const [aviso, setAviso] = useState<string | null>(null)
  const [beneficios, setBeneficios] = useState<Beneficio[]>(
    plan.beneficios.map((b) => ({
      beneficio_codigo: b.beneficio_codigo,
      cupo: b.cupo ?? null,
      periodo_cupo: b.periodo_cupo ?? 'anual',
      cobertura_pct: b.cobertura_pct ?? 100,
      copago: String(b.copago ?? '0'),
      tope_episodio: b.tope_episodio ?? null,
      carencia_dias: b.carencia_dias ?? null,
      detalle: b.detalle ?? null,
    })),
  )
  const disponibles = catalogo.data?.filter((c) => !beneficios.some((b) => b.beneficio_codigo === c.codigo)) ?? []
  const error = actualizar.error ?? guardarCiudades.error ?? guardarTarifas.error ?? guardarBeneficios.error
  const guardando = actualizar.isPending || guardarCiudades.isPending || guardarTarifas.isPending || guardarBeneficios.isPending

  function cambiar(i: number, cambio: Partial<Beneficio>) {
    setBeneficios((a) => a.map((b, j) => (j === i ? { ...b, ...cambio } : b)))
  }

  return (
    <Modal
      abierto
      onCambio={(v) => !v && onCerrar()}
      titulo={`Editar ${plan.nombre}`}
      descripcion="Las tarifas nuevas aplican a afiliaciones nuevas y a los recálculos; las cuotas ya emitidas no cambian."
      pie={
        <button className="btn btn-primario" type="submit" form="editar-plan" disabled={guardando}>
          Guardar
        </button>
      }
    >
      <form
        id="editar-plan"
        className="pila"
        onSubmit={async (e) => {
          e.preventDefault()
          const d = new FormData(e.currentTarget)
          const datos = leerPlan(d)
          if (datos.ciudades.length === 0) {
            setAviso('Elige al menos una ciudad donde se vende el plan.')
            return
          }
          // Lo rechaza la API en el último de los cuatro pasos, con los otros tres ya guardados.
          if (plan.activo && beneficios.length === 0) {
            setAviso('Un plan activo necesita al menos un beneficio. Desactívalo antes de quitarle todos.')
            return
          }
          setAviso(null)
          try {
            await actualizar.mutateAsync({
              id: plan.id,
              nombre: String(d.get('nombre')).trim(),
              color: String(d.get('color')) as ColorPlan,
              ...leerCondiciones(d),
            })
            await guardarCiudades.mutateAsync({ id: plan.id, ciudades: datos.ciudades })
            await guardarTarifas.mutateAsync({ id: plan.id, tarifas: datos.tarifas })
            await guardarBeneficios.mutateAsync({ id: plan.id, beneficios })
            onCerrar()
          } catch {
            // El error de cada paso lo muestra el aviso de abajo.
          }
        }}
      >
        <div className="formulario">
          <label className="campo ancho">
            <span>Nombre</span>
            <input className="input" name="nombre" defaultValue={plan.nombre} required />
          </label>
          <CampoColor actual={plan.color} />
          <CamposPlan plan={plan} />
          <CamposCondiciones plan={plan} />
        </div>
        <h4 className="subtitulo">Beneficios</h4>
        {beneficios.map((b, i) => (
          <fieldset key={b.beneficio_codigo} className="formulario">
            <legend className="ancho">{catalogo.data?.find((c) => c.codigo === b.beneficio_codigo)?.nombre ?? b.beneficio_codigo}</legend>
            <label className="campo">
              <span>Cupo (vacío = sin tope de usos)</span>
              <input
                className="input"
                type="number"
                min={0}
                value={b.cupo ?? ''}
                onChange={(e) => cambiar(i, { cupo: e.target.value ? Number(e.target.value) : null })}
              />
            </label>
            <label className="campo">
              <span>Periodo</span>
              <select className="input" value={b.periodo_cupo} onChange={(e) => cambiar(i, { periodo_cupo: e.target.value as 'mensual' | 'anual' })}>
                <option value="anual">Anual</option>
                <option value="mensual">Mensual</option>
              </select>
            </label>
            <label className="campo">
              <span>Cobertura (%)</span>
              <input className="input" type="number" min={0} max={100} value={b.cobertura_pct} onChange={(e) => cambiar(i, { cobertura_pct: Number(e.target.value) })} />
            </label>
            <label className="campo">
              <span>Copago (COP)</span>
              <input className="input" type="number" min={0} value={b.copago} onChange={(e) => cambiar(i, { copago: e.target.value })} />
            </label>
            <label className="campo">
              <span>Tope por episodio (COP, vacío = sin tope)</span>
              <input
                className="input"
                type="number"
                min={1}
                value={b.tope_episodio ?? ''}
                onChange={(e) => cambiar(i, { tope_episodio: e.target.value || null })}
              />
            </label>
            <label className="campo">
              <span>Aplica desde (días de afiliada)</span>
              <input
                className="input"
                type="number"
                min={0}
                value={b.carencia_dias ?? ''}
                onChange={(e) => cambiar(i, { carencia_dias: e.target.value === '' ? null : Number(e.target.value) })}
              />
            </label>
            <label className="campo ancho">
              <span>Detalle (lo que la familia lee debajo)</span>
              <textarea className="input" rows={2} maxLength={2000} value={b.detalle ?? ''} onChange={(e) => cambiar(i, { detalle: e.target.value || null })} />
            </label>
            <button className="btn btn-plano" type="button" onClick={() => setBeneficios((a) => a.filter((_, j) => j !== i))}>
              Quitar beneficio
            </button>
          </fieldset>
        ))}
        {disponibles.length > 0 && (
          <select
            className="input"
            value=""
            aria-label="Agregar beneficio"
            onChange={(e) =>
              e.target.value &&
              setBeneficios((a) => [
                ...a,
                { beneficio_codigo: e.target.value, cupo: null, periodo_cupo: 'anual', cobertura_pct: 100, copago: '0', tope_episodio: null, carencia_dias: null, detalle: null },
              ])
            }
          >
            <option value="">Agregar beneficio…</option>
            {disponibles.map((c) => (
              <option key={c.codigo} value={c.codigo}>{c.nombre}</option>
            ))}
          </select>
        )}
        {(aviso || error) && (
          <p className="error" role="alert">
            {aviso ?? mensajeError(error, 'No fue posible guardar el plan.')}
          </p>
        )}
      </form>
    </Modal>
  )
}
