import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/api/client'
import type {
  AliadoNombre,
  AliadoParaRemitir,
  AntesDeEliminar,
  HorarioEnPalabras,
  AtendidasAliada,
  ClinicaRead,
  CoberturaAliada,
  ConvenioRead,
  Eliminado,
  MiClinica,
  RecuentosRemisiones,
  RemisionRead,
  RemisionVistaAliada,
} from '@/types'

import type { DatosAliado } from './aliado'

export interface FilaLiquidacion {
  clinica_id: string
  clinica: string
  nit: string | null
  atenciones: number
  valor_atenciones: string
  valor_cubierto: string
  valor_familias: string
  detalle: { codigo: string; fecha_atencion: string; beneficio: string | null; valor_atencion: string; valor_cubierto: string }[]
}

export function useClinicas(incluirInactivas = false) {
  return useQuery({
    queryKey: ['aliadas', 'clinicas', incluirInactivas],
    queryFn: async () => (await api.get<ClinicaRead[]>('/aliadas', { params: { incluir_inactivas: incluirInactivas || undefined } })).data,
  })
}

/** 6.22-08 A quién se le puede remitir eso para esa mascota, con los convenios que valen para su plan. */
export function useParaRemitir(que: { ciudad?: string; tipo_codigo: string; mascota_id: string }) {
  return useQuery({
    queryKey: ['aliadas', 'para-remitir', que],
    enabled: Boolean(que.ciudad && que.tipo_codigo && que.mascota_id),
    queryFn: async () => (await api.get<AliadoParaRemitir[]>('/aliadas/para-remitir', { params: que })).data,
  })
}

/** Cómo se llama cada una, para darle acceso a su persona: el Administrador de la plataforma no lleva la red. */
export function useNombresDeAliadas(habilitado = true) {
  return useQuery({
    queryKey: ['aliadas', 'nombres'],
    enabled: habilitado,
    queryFn: async () => (await api.get<AliadoNombre[]>('/aliadas/nombres')).data,
  })
}

export function useConvenios(clinicaId: string | null) {
  return useQuery({
    queryKey: ['aliadas', 'convenios', clinicaId],
    enabled: Boolean(clinicaId),
    queryFn: async () => (await api.get<ConvenioRead[]>(`/aliadas/${clinicaId}/convenios`)).data,
  })
}

export function useRemisiones(filtros: { clinica_id?: string; familia_id?: string; servicio_id?: string; estado?: string }, habilitado = true) {
  return useQuery({
    enabled: habilitado,
    queryKey: ['aliadas', 'remisiones', filtros],
    queryFn: async () => (await api.get<RemisionRead[]>('/aliadas/remisiones', { params: filtros })).data,
  })
}

export function useRecuentosRemisiones(clinicaId?: string) {
  return useQuery({
    queryKey: ['aliadas', 'remisiones', 'recuentos', clinicaId ?? null],
    queryFn: async () =>
      (await api.get<RecuentosRemisiones>('/aliadas/remisiones/recuentos', { params: { clinica_id: clinicaId } })).data,
  })
}

export function useLiquidacion(desde: string, hasta: string, habilitado: boolean) {
  return useQuery({
    queryKey: ['aliadas', 'liquidacion', desde, hasta],
    enabled: habilitado,
    queryFn: async () => (await api.get<FilaLiquidacion[]>('/aliadas/liquidacion', { params: { desde, hasta } })).data,
  })
}

// --- Espacio de la clínica aliada (R3-ALI-01) ---

/** En qué clínica está quien ingresa. */
export function useMiClinica() {
  return useQuery({
    queryKey: ['aliada', 'clinica'],
    queryFn: async () => (await api.get<MiClinica>('/aliadas/mi-clinica')).data,
  })
}

/** Lo que la clínica atendió en el período, con lo que cubrió TIMU (la API suma). */
export function useAtendidas(desde: string, hasta: string) {
  return useQuery({
    queryKey: ['aliada', 'atendidas', desde, hasta],
    queryFn: async () =>
      (await api.get<AtendidasAliada>('/aliadas/mi-clinica/atendidas', { params: { desde, hasta } })).data,
  })
}

export function useRemisionAliada(codigo: string | null) {
  return useQuery({
    queryKey: ['aliada', 'remision', codigo],
    enabled: Boolean(codigo),
    retry: false,
    queryFn: async () => (await api.get<RemisionVistaAliada>(`/aliadas/mi-clinica/remisiones/${codigo}`)).data,
  })
}

/** Lo que cubre TIMU de un valor y lo que paga la familia, antes de reportar: lo calcula la API
 * con la misma cuenta del reporte. */
export function useCoberturaAliada(codigo: string, valor: string | null) {
  return useQuery({
    queryKey: ['aliada', 'cobertura', codigo, valor],
    enabled: Boolean(valor),
    retry: false,
    placeholderData: (anterior) => anterior,
    queryFn: async () =>
      (
        await api.get<CoberturaAliada>(`/aliadas/mi-clinica/remisiones/${codigo}/cobertura`, {
          params: { valor_atencion: valor },
        })
      ).data,
  })
}

function useMutacion<T, R>(fn: (datos: T) => Promise<R>, clave: string) {
  const qc = useQueryClient()
  return useMutation({ mutationFn: fn, onSuccess: () => qc.invalidateQueries({ queryKey: [clave] }) })
}

export function useCrearClinica() {
  return useMutacion(async (datos: DatosAliado) => (await api.post<ClinicaRead>('/aliadas', datos)).data, 'aliadas')
}

export function useActualizarClinica() {
  return useMutacion(
    async ({ id, ...datos }: { id: string; activa?: boolean } & Partial<DatosAliado>) => (await api.patch<ClinicaRead>(`/aliadas/${id}`, datos)).data,
    'aliadas',
  )
}

/** Cómo se leerá el horario que se está escribiendo (aliadas/horario.py), sin guardarlo. */
export function useHorarioEnPalabras(horario: DatosAliado['horario_semanal']) {
  return useQuery({
    queryKey: ['horario-aliado', horario],
    queryFn: async () => (await api.post<HorarioEnPalabras>('/aliadas/horario/describir', horario)).data,
    enabled: horario !== null,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useSubirLogo() {
  return useMutacion(async ({ id, logo }: { id: string; logo: File }) => {
    const forma = new FormData()
    forma.append('logo', logo)
    return (await api.put<ClinicaRead>(`/aliadas/${id}/logo`, forma)).data
  }, 'aliadas')
}

export function useQuitarLogo() {
  return useMutacion(async (id: string) => (await api.delete<ClinicaRead>(`/aliadas/${id}/logo`)).data, 'aliadas')
}

/** Lo que pasaría al eliminarlo. Sin guardar en caché: decide si se ofrece, y otra persona puede remitirle. */
export function useAntesDeEliminar(id: string) {
  return useQuery({
    queryKey: ['aliadas', 'eliminacion', id],
    gcTime: 0,
    staleTime: 0,
    queryFn: async () => (await api.get<AntesDeEliminar>(`/aliadas/${id}/eliminacion`)).data,
  })
}

/** `alEliminar` corre antes de recargar la red: con la ficha aún abierta, diría que el aliado ya no existe. */
export function useEliminarAliado(id: string, alEliminar: () => void) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async () => (await api.post<Eliminado>(`/aliadas/${id}/eliminacion`)).data,
    onSuccess: () => {
      alEliminar()
      // Lo suyo ya no se pide: respondería 404.
      return qc.invalidateQueries({ queryKey: ['aliadas'], predicate: (q) => q.queryKey[2] !== id })
    },
    // Puede ser que alguien le acabe de remitir: la ventana dice cuántas.
    onError: () => qc.invalidateQueries({ queryKey: ['aliadas', 'eliminacion', id] }),
  })
}

export interface DatosConvenio {
  beneficio: string
  plan_id: string | null
  cobertura_pct: number
  tarifa: string | null
  tope_cubierto: string | null
  vigente_desde: string
  vigente_hasta: string | null
}

export function useCrearConvenio(aliadoId: string) {
  return useMutacion(async (datos: DatosConvenio) => (await api.post<ConvenioRead>(`/aliadas/${aliadoId}/convenios`, datos)).data, 'aliadas')
}

export function useCorregirConvenio(aliadoId: string) {
  return useMutacion(
    async ({ id, ...cambios }: { id: string } & Partial<DatosConvenio>) =>
      (await api.patch<ConvenioRead>(`/aliadas/${aliadoId}/convenios/${id}`, cambios)).data,
    'aliadas',
  )
}

export function useTerminarConvenio(aliadoId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (id: string) => (await api.post<ConvenioRead>(`/aliadas/${aliadoId}/convenios/${id}/terminacion`)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['aliadas'] }),
    // También si falla: otra persona pudo terminarlo antes, y la lista lo enseña. Sin esperarla para decir el error.
    onError: () => void qc.invalidateQueries({ queryKey: ['aliadas', 'convenios', aliadoId] }),
  })
}

export interface NuevaRemision {
  clinica_id: string
  mascota_id: string
  tipo_codigo: string
  motivo: string
  convenio_id?: string
  /** La solicitud que se resuelve con ella (6.5-03); sin ella nace un servicio nuevo. */
  servicio_id?: string
  /** Lo que la familia lee en su cita del portal. */
  indicaciones?: string
}

export function useEmitirRemision() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (datos: NuevaRemision) => (await api.post<RemisionRead>('/aliadas/remisiones', datos)).data,
    // El servicio que se remite cambia con ella, y su tarea se cierra. También si falla: si otra persona ya
    // la remitió o la familia la canceló, la ficha enseña cómo quedó.
    onSettled: () => Promise.all(['aliadas', 'servicios', 'tareas'].map((clave) => qc.invalidateQueries({ queryKey: [clave] }))),
  })
}

export function useAnularRemision() {
  return useMutacion(
    async ({ id, motivo }: { id: string; motivo: string }) =>
      (await api.post<RemisionRead>(`/aliadas/remisiones/${id}/anulacion`, { motivo })).data,
    'aliadas',
  )
}

/** `alReportar` corre en el `onSuccess` del hook: el formulario que reporta se desmonta en cuanto la
 * remisión pasa a atendida, y el `onSuccess` de su `mutate` ya no llegaría. */
export function useReportarAtencion(codigo: string, alReportar?: () => void) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (datos: { fecha: string; valor_atencion: string; resumen: string }) =>
      (await api.post<RemisionVistaAliada>(`/aliadas/mi-clinica/remisiones/${codigo}/atencion`, datos)).data,
    // La remisión abierta pasa a «Atendida» con lo que devuelve el reporte, y lo atendido del mes
    // se recarga para sumarla.
    onSuccess: (vista) => {
      alReportar?.()
      qc.setQueryData(['aliada', 'remision', codigo], vista)
      return qc.invalidateQueries({ queryKey: ['aliada', 'atendidas'] })
    },
  })
}
