import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/api/client'
import { hoyISO } from '@/lib/formato'
import type {
  AvisoAlCancelarRead,
  AvisoAlReprogramarRead,
  CupoRead,
  ElegibilidadRead,
  EstadoServicio,
  FranjaRead,
  Page,
  PasoRead,
  PendienteRead,
  ServicioListado,
  ServicioRead,
} from '@/types'

export interface FiltrosServicios {
  familia_id?: string
  estado?: EstadoServicio
  /** Solo los que no se completaron ni cancelaron. */
  abiertos?: boolean
  ciudad?: string
  desde?: string
  hasta?: string
  limit?: number
  offset?: number
  orden?: string
}

export interface NuevoServicio {
  familia_id: string
  /** Lo que la familia lee de su cita en el portal (unidad 9b). */
  indicaciones?: string
  mascota_id?: string
  tipo_codigo: string
  inicio: string
  observaciones?: string
  pendiente_id?: string
  /** La familia ya lo autorizó, y por dónde (unidad 7): solo si su tipo la pide. */
  autorizacion_familia?: { medio: MedioDelEquipo }
}

/** 6.5-03 Lo que la familia pide sin fecha, por donde lo pidió (unidad 8b). */
export interface NuevaSolicitud {
  familia_id: string
  mascota_id: string
  tipo_codigo: string
  canal: MedioDelEquipo
  observaciones?: string
  /** El día para el que se pidió, si ese día no se podía agendar: sus motivos son los de ese mes. */
  fecha?: string
}

/** Por dónde dio la familia su respuesta, cuando la registra el equipo (la API: `MedioDelEquipo`). */
export const MEDIOS_DEL_EQUIPO = [
  ['whatsapp', 'Por WhatsApp'],
  ['llamada', 'Por llamada'],
  ['presencial', 'Presencial'],
  ['correo', 'Por correo'],
] as const

export type MedioDelEquipo = (typeof MEDIOS_DEL_EQUIPO)[number][0]

// Todos los medios de la API (`MedioAutorizacion`): también los que llegan del preventivo y del portal.
const MEDIO_EN_PALABRAS: Record<string, string> = {
  whatsapp: 'por WhatsApp',
  llamada: 'por llamada',
  telefono: 'por teléfono',
  presencial: 'en persona',
  correo: 'por correo',
  portal: 'en el portal',
  formulario: 'por formulario',
}

/** «por WhatsApp», «en el portal»: el medio para una frase. */
export function medioEnPalabras(medio: string | null | undefined): string {
  return (medio && MEDIO_EN_PALABRAS[medio]) || 'sin medio registrado'
}

/** Si al servicio le falta alguna de las autorizaciones que pide (unidad 7). A lo de una clínica aliada no:
 * emitir su remisión es la autorización (6.22). */
export function faltaAutorizacion(s: Pick<ServicioRead, 'tipo' | 'requiere_autorizacion' | 'autorizado' | 'pide_autorizacion_familia' | 'familia_autorizo_en'>): boolean {
  if (s.tipo === 'aliada') return false
  return (s.requiere_autorizacion && !s.autorizado) || (s.pide_autorizacion_familia && !s.familia_autorizo_en)
}

/** Grafo de la máquina de estados (backend: servicios/state_machine.py). Sólo para decidir
 * qué botones ofrecer; quien valida la transición es el backend. Autorizar, no autorizar y
 * confirmar no salen aquí: tienen su propia acción, que guarda quién y cuándo (la API no los
 * acepta como cambio de estado suelto). Lo que espera autorización ya no pasa a la agenda sin
 * ella (problema de diseño 9). */
export const TRANSICIONES: Record<EstadoServicio, EstadoServicio[]> = {
  // Una solicitud se programa con su fecha («Programar») o se rechaza («Rechazar»), con su propia
  // acción (unidad 8a); el cambio de estado suelto solo la cancela, si la familia la retira.
  solicitado: ['cancelado'],
  pendiente_autorizacion: ['cancelado'],
  // Se programa con su fecha («Programar»), no con un cambio de estado.
  autorizado: ['cancelado'],
  agendado: ['en_ruta', 'en_atencion', 'reprogramado', 'cancelado'],
  confirmado: ['en_ruta', 'en_atencion', 'reprogramado', 'cancelado'],
  en_ruta: ['en_atencion', 'reprogramado', 'cancelado'],
  en_atencion: ['completado', 'cancelado'],
  reprogramado: ['agendado', 'cancelado'],
  completado: [],
  cancelado: [],
  no_autorizado: [],
}

/** Con `activa` en false no se pide: el listado solo pide los atrasados en la vista de la agenda. */
export function useServicios(filtros: FiltrosServicios, activa = true) {
  return useQuery({
    queryKey: ['servicios', filtros],
    enabled: activa,
    queryFn: async () => (await api.get<Page<ServicioListado>>('/servicios', { params: filtros })).data,
  })
}

export function useServicio(id: string) {
  return useQuery({
    queryKey: ['servicios', id],
    queryFn: async () => (await api.get<ServicioRead>(`/servicios/${id}`)).data,
  })
}

export function usePasos(id: string) {
  return useQuery({
    queryKey: ['servicios', id, 'pasos'],
    queryFn: async () => (await api.get<PasoRead[]>(`/servicios/${id}/pasos`)).data,
  })
}

export function usePendientes(filtros: { estado?: string; servicio_id?: string } = {}) {
  return useQuery({
    queryKey: ['pendientes', filtros],
    queryFn: async () => (await api.get<PendienteRead[]>('/pendientes', { params: filtros })).data,
  })
}

/** Lo que se pregunta de un día: con la franja elegida, esa hora (el día en que vuelve la cobertura, antes de
 * ella no cubre); sin ella, el día entero. De un día vacío o pasado no hay nada que preguntar. */
export const paraElPlan = (dia: string, inicio = '') => inicio || (dia >= hoyISO() ? `${dia}T23:59:00` : undefined)

/** Si ya se sabe lo que dice el plan de lo que está puesto, y no de lo que había antes. */
export const respondio = (consulta: { isSuccess: boolean; isPlaceholderData: boolean }) => consulta.isSuccess && !consulta.isPlaceholderData

interface PreguntaElegibilidad {
  familia_id: string
  tipo_codigo: string
  mascota_id?: string
  /** Cuándo sería el servicio (`paraElPlan`): el cupo es el de ese mes o ese año. */
  para?: string
}

/** Si el plan cubre ese servicio y, si no, por qué. Al cambiar de día conserva lo que decía hasta saber lo
 * nuevo (`isPlaceholderData`), para que las franjas no salten; al cambiar de peludo o de servicio, no. */
export function useElegibilidad(params: PreguntaElegibilidad | null) {
  return useQuery({
    queryKey: ['servicios', 'elegibilidad', params],
    enabled: Boolean(params?.familia_id && params.tipo_codigo),
    queryFn: async () => (await api.get<ElegibilidadRead>('/servicios/elegibilidad', { params })).data,
    // Agendar o mover una cita cambia lo que queda: al volver a preguntar no se enseña lo de antes.
    gcTime: 0,
    placeholderData: (previa, consulta) => {
      const antes = consulta?.queryKey[2] as PreguntaElegibilidad | null | undefined
      const igual = antes?.familia_id === params?.familia_id && antes?.mascota_id === params?.mascota_id && antes?.tipo_codigo === params?.tipo_codigo
      return igual ? previa : undefined
    },
  })
}

/** Lo que pasa con el cupo si una cita se mueve a esa fecha, antes de moverla (unidad 13). */
export function useAvisoAlReprogramar(id: string, para: string | undefined) {
  return useQuery({
    queryKey: ['servicios', id, 'aviso-al-reprogramar', para],
    enabled: Boolean(para),
    queryFn: async () => (await api.get<AvisoAlReprogramarRead>(`/servicios/${id}/aviso-al-reprogramar`, { params: { para } })).data,
    gcTime: 0,
    placeholderData: (previa) => (para ? previa : undefined),
  })
}

export function useDisponibilidad(params: { fecha: string; ciudad: string; tipo_codigo: string } | null) {
  return useQuery({
    queryKey: ['agenda', 'disponibilidad', params],
    enabled: Boolean(params?.fecha && params.ciudad && params.tipo_codigo),
    queryFn: async () => (await api.get<CupoRead[]>('/agenda/disponibilidad', { params })).data,
  })
}

export function useFranjas(ciudad?: string) {
  return useQuery({
    queryKey: ['agenda', 'franjas', ciudad ?? null],
    queryFn: async () => (await api.get<FranjaRead[]>('/agenda/franjas', { params: { ciudad } })).data,
  })
}

/** Toda escritura de servicios refresca servicios, pendientes y agenda: se afectan entre sí. */
function useInvalidar() {
  const qc = useQueryClient()
  return () => {
    void qc.invalidateQueries({ queryKey: ['servicios'] })
    void qc.invalidateQueries({ queryKey: ['pendientes'] })
    void qc.invalidateQueries({ queryKey: ['agenda'] })
  }
}

export function useCrearServicio() {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: NuevoServicio) => (await api.post<ServicioRead>('/servicios', datos)).data,
    onSuccess: invalidar,
  })
}

export function useSolicitar() {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: NuevaSolicitud) => (await api.post<ServicioRead>('/servicios/solicitudes', datos)).data,
    onSuccess: invalidar,
  })
}

/** La solicitud que TIMU no cubre: queda No autorizado con su motivo (6.10-09, unidad 8a). */
export function useRechazar(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: { motivo: string }) =>
      (await api.post<ServicioRead>(`/servicios/${id}/rechazar`, datos)).data,
    onSuccess: invalidar,
  })
}

/** Si al cancelar se le puede avisar a la familia, y si no, por qué (unidad 8b-2, problema 16). */
export function useAvisoAlCancelar(id: string, activo: boolean) {
  return useQuery({
    queryKey: ['servicios', id, 'aviso-al-cancelar'],
    queryFn: async () => (await api.get<AvisoAlCancelarRead>(`/servicios/${id}/aviso-al-cancelar`)).data,
    enabled: activo,
  })
}

export function useCambiarEstadoServicio(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: { estado: EstadoServicio; motivo?: string; avisar_familia?: boolean }) =>
      (await api.post<ServicioRead>(`/servicios/${id}/estado`, datos)).data,
    onSuccess: invalidar,
  })
}

export function useReprogramar(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: { inicio: string; motivo: string; aunque_sin_cupo?: boolean }) =>
      (await api.post<ServicioRead>(`/servicios/${id}/reprogramar`, datos)).data,
    onSuccess: invalidar,
  })
}

export function useAutorizar(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async () => (await api.post<ServicioRead>(`/servicios/${id}/autorizar`)).data,
    onSuccess: invalidar,
  })
}

/** El no del profesional, con su motivo (6.10-09). */
export function useNoAutorizar(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: { motivo: string }) =>
      (await api.post<ServicioRead>(`/servicios/${id}/no-autorizar`, datos)).data,
    onSuccess: invalidar,
  })
}

/** La respuesta de la familia, con su medio; con un no, su motivo (6.5-11, unidad 7). */
export function useAutorizacionFamilia(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: { aprobado: boolean; medio: MedioDelEquipo; motivo?: string }) =>
      (await api.post<ServicioRead>(`/servicios/${id}/autorizacion-familia`, datos)).data,
    onSuccess: invalidar,
  })
}

/**
 * La familia confirmó su cita, y por dónde lo dijo (6.5-13, unidad 9b). Va con la fecha que se tenía
 * delante: si otra persona la movió, la API no confirma la nueva (409) y la ficha se vuelve a pedir.
 */
export function useConfirmar(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: { medio: MedioDelEquipo; programado_para: string | null }) =>
      (await api.post<ServicioRead>(`/servicios/${id}/confirmar`, datos)).data,
    onSettled: invalidar,
  })
}

/** Lo que la familia lee de su cita en el portal; vacío, sin indicaciones. */
export function useIndicaciones(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: { indicaciones: string | null }) =>
      (await api.put<ServicioRead>(`/servicios/${id}/indicaciones`, datos)).data,
    onSuccess: invalidar,
  })
}

/** Lo autorizado cuya fecha propuesta ya no se podía, en otra fecha con cupo. */
export function useProgramar(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: { inicio: string; autorizacion_familia?: { medio: MedioDelEquipo } }) =>
      (await api.post<ServicioRead>(`/servicios/${id}/programar`, datos)).data,
    onSuccess: invalidar,
  })
}

export function useCompletarPaso(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async ({ paso, datos }: { paso: string; datos: Record<string, string> }) =>
      (await api.put<PasoRead>(`/servicios/${id}/pasos/${paso}`, { datos })).data,
    onSuccess: invalidar,
  })
}

export function useCrearPendiente(id: string) {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: { descripcion: string; requiere_autorizacion: boolean }) =>
      (await api.post<PendienteRead>(`/servicios/${id}/pendientes`, datos)).data,
    onSuccess: invalidar,
  })
}

export function useAutorizarPendiente() {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async ({ id, aprobado, medio }: { id: string; aprobado: boolean; medio: string }) =>
      (await api.post<PendienteRead>(`/pendientes/${id}/autorizacion`, { aprobado, medio })).data,
    onSuccess: invalidar,
  })
}

export function useAvancePendiente() {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async ({ id, estado, resolucion }: { id: string; estado: 'en_gestion' | 'resuelto'; resolucion?: string }) =>
      (await api.post<PendienteRead>(`/pendientes/${id}/avance`, { estado, resolucion })).data,
    onSuccess: invalidar,
  })
}

export function useCrearFranja() {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: Omit<FranjaRead, 'id' | 'activa'>) =>
      (await api.post<FranjaRead>('/agenda/franjas', datos)).data,
    onSuccess: invalidar,
  })
}

export function useActualizarFranja() {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async ({ id, ...params }: { id: string; capacidad?: number; activa?: boolean }) =>
      (await api.patch<FranjaRead>(`/agenda/franjas/${id}`, null, { params })).data,
    onSuccess: invalidar,
  })
}

export function useCrearBloqueo() {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: async (datos: { fecha: string; ciudad?: string; modalidad?: string; motivo: string }) =>
      (await api.post('/agenda/bloqueos', datos)).data,
    onSuccess: invalidar,
  })
}
