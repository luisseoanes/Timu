import { useId, useState } from 'react'

import { Modal } from '@/components/Modal'
import { useBeneficios, useTiposServicio } from '@/features/catalogos'
import { SelectorFamilia } from '@/features/familias'
import { esErrorPasajero, mensajeError } from '@/lib/errores'
import type { FamiliaRead } from '@/types'

import { useEmitirRemision, useParaRemitir } from './api'
import { aQuien, cobertura, SEGUN_EL_CONVENIO } from './remision'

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

/** Emitir una remisión: desde Aliadas se elige todo; sobre una solicitud, solo a quién y el motivo. */
export function EmitirRemision({ abierto, onCerrar, solicitud }: { abierto: boolean; onCerrar: () => void; solicitud?: SolicitudPorRemitir }) {
  const emitir = useEmitirRemision()
  const [familia, setFamilia] = useState<FamiliaRead | null>(null)
  const [mascotaElegida, setMascotaId] = useState('')
  const [aliadoId, setAliadoId] = useState('')
  const [convenioId, setConvenioId] = useState('')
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
  const mascotaId = solicitud?.mascotaId ?? mascotaElegida
  const activas = (familia?.mascotas ?? []).filter((m) => m.activa)
  const mascota = solicitud?.mascota ?? activas.find((m) => m.id === mascotaId)?.nombre
  // 6.22-08 Solo a quien atiende eso con un convenio que valga para su plan: lo decide la API.
  const aliados = useParaRemitir({ ciudad, tipo_codigo: tipoCodigo, mascota_id: mascotaId })
  // Al cambiar de mascota o de lo que se remite, el que ya no sirve deja de estar elegido.
  const aliado = aliados.data?.find((a) => a.id === aliadoId)
  // Con uno solo se dice cuál es. Con varios lo elige quien emite: tomar el primero le daba a una hospitalización
  // la cobertura de la radiografía.
  const conCual = segunConvenio && (aliado?.convenios.length ?? 0) > 1
  const convenio = conCual ? aliado?.convenios.find((c) => c.id === convenioId) : aliado?.convenios[0]
  const faltaElegir = !mascotaId || !tipoCodigo
  const aNadie = aliados.data?.length === 0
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
    setMascotaId('')
    setAliadoId('')
    setConvenioId('')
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
          <button className="btn btn-primario" type="submit" form="nueva-remision" disabled={!aliado || !tipo || (segunConvenio && !convenio) || emitir.isPending}>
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
            if (!aliado) return
            const d = new FormData(e.currentTarget)
            emitir.mutate({
              clinica_id: aliado.id,
              mascota_id: mascotaId,
              tipo_codigo: tipoCodigo,
              motivo: String(d.get('motivo')).trim(),
              convenio_id: segunConvenio ? convenio?.id : undefined,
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
                <SelectorFamilia
                  valor={familia}
                  onCambio={(f) => {
                    setFamilia(f)
                    setMascotaId('')
                  }}
                />
              </div>
              <label className="campo ancho">
                <span>Mascota</span>
                {/* Dice qué falta en vez de quedarse en blanco, y no elige por nadie. */}
                <select className="input" value={mascotaId} onChange={(e) => setMascotaId(e.target.value)} required disabled={!familia}>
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
          <div className="campo ancho">
            <label htmlFor={`${id}-a-quien`}>A quién se remite</label>
            <select
              id={`${id}-a-quien`}
              className="input"
              value={aliado?.id ?? ''}
              onChange={(e) => {
                setAliadoId(e.target.value)
                setConvenioId('')
              }}
              required
              disabled={!aliados.data?.length}
              aria-describedby={aNadie ? `${id}-a-nadie` : segunConvenio && !conCual && convenio ? `${id}-convenio` : undefined}
            >
              <option value="" disabled>
                {faltaElegir ? 'Elige antes la mascota y qué se remite' : aliados.isPending ? 'Cargando…' : aliados.isError ? 'No se pudo cargar' : aNadie ? 'No hay a quién remitirla' : 'Elige a quién'}
              </option>
              {aliados.data?.map((a) => (
                <option key={a.id} value={a.id}>{aQuien(a)}</option>
              ))}
            </select>
            {aNadie && (
              <p className="campo-ayuda" id={`${id}-a-nadie`} role="status">
                Ningún aliado cercano atiende esto con un convenio vigente para el plan de {mascota}. Los convenios los registra Administración.
              </p>
            )}
            {aliados.isError && (
              <div className="aviso-error consulta-error" role="alert">
                <p>No fue posible cargar a quién se remite. {mensajeError(aliados.error, 'Intenta de nuevo en un momento.')}</p>
                {esErrorPasajero(aliados.error) && (
                  <button className="btn btn-secundario" type="button" disabled={aliados.isFetching} onClick={() => void aliados.refetch()}>
                    Reintentar
                  </button>
                )}
              </div>
            )}
          </div>
          {/* En una consulta el convenio no decide la cobertura: el backend toma el vigente que aplique. */}
          {conCual && aliado && (
            <label className="campo ancho">
              <span>Convenio</span>
              <select className="input" value={convenio?.id ?? ''} onChange={(e) => setConvenioId(e.target.value)} required>
                <option value="" disabled>
                  Elige con cuál se remite
                </option>
                {aliado.convenios.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.beneficio} · {cobertura(c)}
                  </option>
                ))}
              </select>
            </label>
          )}
          {segunConvenio && !conCual && convenio && (
            <div className="campo ancho">
              <span>Convenio</span>
              <p id={`${id}-convenio`} role="status">
                {convenio.beneficio} · {cobertura(convenio)}
              </p>
            </div>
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
