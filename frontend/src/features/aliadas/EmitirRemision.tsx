import { useId, useState } from 'react'

import { Modal } from '@/components/Modal'
import { useBeneficios, useTiposServicio } from '@/features/catalogos'
import { SelectorFamilia } from '@/features/familias'
import { mensajeError } from '@/lib/errores'
import type { FamiliaRead } from '@/types'

import { useClinicas, useConvenios, useEmitirRemision } from './api'
import { SEGUN_EL_CONVENIO } from './remision'

/** Una solicitud de la familia que se resuelve con una remisión (6.5-03): lo que pidió ya está puesto. */
export interface SolicitudPorRemitir {
  servicioId: string
  mascotaId: string
  mascota: string
  titular: string
  ciudad: string
  tipoCodigo: string
  /** Lo que escribió la familia al pedirla. */
  motivo: string
}

/** Emitir una remisión: desde Aliadas se elige todo; sobre una solicitud, solo la clínica y el motivo. */
export function EmitirRemision({ abierto, onCerrar, solicitud }: { abierto: boolean; onCerrar: () => void; solicitud?: SolicitudPorRemitir }) {
  const emitir = useEmitirRemision()
  const [familia, setFamilia] = useState<FamiliaRead | null>(null)
  const [clinicaId, setClinicaId] = useState('')
  // Qué se remite decide qué gasta del plan y quién lo cubre: no se elige por nadie (unidad 72b).
  const [elegido, setTipoCodigo] = useState('')
  const tipoCodigo = solicitud?.tipoCodigo ?? elegido
  const tipos = useTiposServicio('aliada')
  const beneficios = useBeneficios()
  const deAliada = tipos.data?.filter((t) => t.activo) ?? []
  const tipo = deAliada.find((t) => t.codigo === tipoCodigo)
  const segunConvenio = tipoCodigo === SEGUN_EL_CONVENIO
  const nombreBeneficio = beneficios.data?.find((b) => b.codigo === tipo?.beneficio_codigo)?.nombre
  // La consulta con especialista se remite como lo demás de una aliada, si ese tipo está activo.
  const deEspecialista = solicitud ? undefined : deAliada.find((t) => t.codigo === SEGUN_EL_CONVENIO)
  const id = useId()
  const ciudad = solicitud?.ciudad ?? familia?.ciudad
  const clinicas = useClinicas(ciudad)
  const convenios = useConvenios(clinicaId || null)
  const activas = (familia?.mascotas ?? []).filter((m) => m.activa)
  const gasta = tipo && (
    <p className="campo-ayuda" id={`${id}-gasta`}>
      {/* Sin el catálogo de beneficios no se enseña un código. */}
      {nombreBeneficio ? `Gasta «${nombreBeneficio}» del plan y ` : 'Al emitirla, '}
      {segunConvenio ? 'se cubre según el convenio con la clínica.' : 'se cubre con el porcentaje y el tope del plan.'}
      {!segunConvenio && deEspecialista && ` Si es con especialista, elige «${deEspecialista.nombre}».`}
    </p>
  )

  function cerrar() {
    emitir.reset()
    setFamilia(null)
    setClinicaId('')
    setTipoCodigo('')
    onCerrar()
  }

  return (
    <Modal
      abierto={abierto}
      onCambio={(v) => !v && cerrar()}
      titulo="Emitir remisión"
      descripcion={`${solicitud ? `Para ${solicitud.mascota}, de ${solicitud.titular}. ` : ''}La clínica valida el código y reporta la atención.`}
      pie={
        !emitir.isSuccess && (
          <button className="btn btn-primario" type="submit" form="nueva-remision" disabled={!ciudad || !clinicaId || !tipo || emitir.isPending}>
            Emitir
          </button>
        )
      }
    >
      {emitir.isSuccess ? (
        <p className="aviso-ok" role="status">
          <span>
            Remisión emitida con código <strong className="numero">{emitir.data.codigo}</strong>.{' '}
            {emitir.data.familia_en_portal
              ? 'La familia lo ve en «Tus citas» del portal. La plataforma no le avisa, avísale tú.'
              : 'Dáselo a la familia: la plataforma no se lo envía.'}
          </span>
        </p>
      ) : (
        <form
          id="nueva-remision"
          className="formulario"
          onSubmit={(e) => {
            e.preventDefault()
            const d = new FormData(e.currentTarget)
            emitir.mutate({
              clinica_id: clinicaId,
              mascota_id: solicitud?.mascotaId ?? String(d.get('mascota_id')),
              tipo_codigo: tipoCodigo,
              motivo: String(d.get('motivo')).trim(),
              convenio_id: String(d.get('convenio_id') ?? '') || undefined,
              servicio_id: solicitud?.servicioId,
              indicaciones: String(d.get('indicaciones') ?? '').trim() || undefined,
            })
          }}
        >
          {solicitud ? (
            <div className="campo ancho">
              <span>Qué se remite</span>
              <p>{tipo?.nombre ?? '…'}</p>
              {gasta}
            </div>
          ) : (
            <>
              <div className="ancho">
                <SelectorFamilia valor={familia} onCambio={setFamilia} />
              </div>
              <label className="campo ancho">
                <span>Mascota</span>
                {/* Como la clínica: dice qué falta en vez de quedarse en blanco, y no elige por nadie. */}
                <select className="input" name="mascota_id" required disabled={!familia} defaultValue="" key={familia?.id ?? 'sin-familia'}>
                  <option value="" disabled>
                    {!familia ? 'Elige primero la familia' : activas.length === 0 ? 'La familia no tiene mascotas activas' : 'Elige la mascota'}
                  </option>
                  {activas.map((m) => (
                    <option key={m.id} value={m.id}>{m.nombre}</option>
                  ))}
                </select>
              </label>
              <div className="campo ancho">
                <label htmlFor={`${id}-que`}>Qué se remite</label>
                <select
                  id={`${id}-que`}
                  className="input"
                  value={tipoCodigo}
                  onChange={(e) => setTipoCodigo(e.target.value)}
                  required
                  aria-describedby={tipo ? `${id}-gasta` : undefined}
                >
                  <option value="" disabled>
                    {tipos.isPending ? 'Cargando…' : tipos.isError ? 'No se pudo cargar' : deAliada.length === 0 ? 'No hay ningún tipo activo' : 'Elige qué se remite'}
                  </option>
                  {deAliada.map((t) => (
                    <option key={t.codigo} value={t.codigo}>{t.nombre}</option>
                  ))}
                </select>
                {gasta}
              </div>
            </>
          )}
          <label className={tipo && !segunConvenio ? 'campo ancho' : 'campo'}>
            <span>Clínica{ciudad ? ` en ${ciudad}` : ''}</span>
            <select className="input" value={clinicaId} onChange={(e) => setClinicaId(e.target.value)} required disabled={!ciudad}>
              <option value="" disabled>
                {clinicas.data?.length === 0 ? 'No hay aliadas en la ciudad' : 'Elige la clínica'}
              </option>
              {clinicas.data?.map((c) => (
                <option key={c.id} value={c.id}>{c.nombre}</option>
              ))}
            </select>
          </label>
          {/* En una consulta el convenio no decide la cobertura: el backend toma el vigente que aplique. */}
          {(!tipo || segunConvenio) && (
            <label className="campo">
              <span>Convenio</span>
              <select className="input" name="convenio_id" disabled={!clinicaId}>
                <option value="">El que aplique por plan</option>
                {convenios.data
                  ?.filter((c) => c.activo)
                  .map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.beneficio} · {c.cobertura_pct}%
                    </option>
                  ))}
              </select>
            </label>
          )}
          <label className="campo ancho">
            <span>Motivo de la remisión</span>
            <textarea className="input" name="motivo" rows={2} required minLength={5} defaultValue={solicitud?.motivo} />
          </label>
          <div className="campo ancho">
            <label htmlFor={`${id}-indicaciones`}>Indicaciones para la familia (opcional)</label>
            <textarea id={`${id}-indicaciones`} className="input" name="indicaciones" rows={2} maxLength={300} aria-describedby={`${id}-indicaciones-ayuda`} />
            <p className="campo-ayuda" id={`${id}-indicaciones-ayuda`}>
              Salen en su cita del portal, si la familia tiene acceso. Escribe aquí el día y la hora si la clínica ya se los dio.
            </p>
          </div>
          {emitir.isError && (
            <p className="error ancho" role="alert">
              {mensajeError(emitir.error, 'No fue posible emitir la remisión.')}
            </p>
          )}
        </form>
      )}
    </Modal>
  )
}
