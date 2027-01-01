import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/api/client'
import { hoyISO } from '@/lib/formato'
import type {
  CambioPortal,
  ElegibilidadPortal,
  AltaIniciada,
  AltaPeludoRead,
  ColorPlan,
  CotizacionAltaRead,
  CupoRead,
  DatosTimuRead,
  DocumentoRead,
  EstadoCuenta,
  FamiliaRead,
  InicioPago,
  LineaFamiliaRead,
  MascotaRead,
  ModoAtencion,
  PagoPortalRead,
  PeludoNuevoIn,
  Periodicidad,
  PlanPublico,
  PreventivoPorAgendar,
  ServicioPortalRead,
} from '@/types'

import type { Carnet } from '@/features/preventivos'

export interface BeneficioPortal {
  beneficio_codigo: string
  nombre: string
  cupo: number | null
  periodo: string
  usados: number
  disponibles: number | null
  cobertura_pct: number
  /** El primer día que lo cubre, mientras está en carencia; null si ya lo cubre. */
  empieza?: string | null
}

/** La afiliación vigente: cada peludo con su plan, lo que paga y sus beneficios. */
export interface PlanPortal {
  estado: string
  periodicidad: Periodicidad
  valor_periodo: string
  valor_mensual: string
  fecha_inicio: string
  fecha_renovacion: string
  mascotas: { mascota_id: string; mascota: string; plan: string; color: ColorPlan; valor_mensual: string; afiliado_desde?: string; beneficios: BeneficioPortal[] }[]
  /** Por qué la familia no puede agendar sola ahora, en sus palabras; null si puede. Lo decide el backend. */
  motivo_sin_agendar: string | null
  /** Por qué no puede agregar un peludo ahora; null si puede. El mismo texto con que la cotización lo
   * rechaza (R4-CIE-02). */
  motivo_sin_alta: string | null
  /** Con cuotas vencidas, qué sigue disponible y qué no, en palabras; null con el plan al día. Tras
   * pagar, la hora en que vuelve la cobertura (24 horas hábiles, respuestas 48 y 59 de TIMU). */
  aviso_pausa: string | null
  /** Por qué no puede hablar con un veterinario por el plan ahora (sin cobertura); null si puede. */
  motivo_sin_orientacion: string | null
  /** En la espera para reactivar, cuándo vuelve la cobertura (un instante); null si cubre o si sigue en pausa. */
  cobertura_vuelve: string | null
  /** Dónde va TIMU a casa en su municipio (6.5, unidad 70). */
  modo_atencion: ModoAtencion
  /** Cómo es la atención en casa en su municipio, en sus palabras; null donde se va a domicilio. Lo dice el backend. */
  atencion_en_casa: string | null
  /** Donde la consulta en clínica es en una aliada (Bogotá), cómo se pide; null donde no. Lo dice el backend. */
  consulta_en_aliada: string | null
  /** Si su contrato tiene el PDF para abrirlo: uno creado por fuera de la afiliación no lo tiene. */
  contrato_en_pdf: boolean
  /** Lo que la familia puede agendar sola: en casa, preventivos y en la clínica. Sin domicilio, solo la clínica.
   * La consulta en una aliada (modalidad `aliada`) se pide, sin fecha. */
  tipos_agendables: { codigo: string; nombre: string; modalidad: string }[]
}

/** Historia en la vista de la familia: todo lo clínico menos las notas internas. */
export interface EntradaPortal {
  id: string
  fecha: string
  tipo: string
  motivo: string
  diagnostico: string | null
  tratamiento: string | null
  examen_fisico: string | null
  estado: string
}

export function useMiFamilia() {
  return useQuery({
    queryKey: ['portal', 'familia'],
    queryFn: async () => (await api.get<FamiliaRead>('/portal/mi-familia')).data,
  })
}

/** Sin contrato vigente la familia aún no tiene plan: 404 no es un error aquí. */
/** Cómo se llega a TIMU (Configuración → Datos de TIMU): el WhatsApp y los teléfonos. Es público. */
export function useContactoTimu() {
  return useQuery({
    queryKey: ['institucional'],
    staleTime: 10 * 60 * 1000,
    queryFn: async () => (await api.get<DatosTimuRead>('/institucional')).data,
  })
}

export function useMiPlan() {
  return useQuery({
    queryKey: ['portal', 'plan'],
    queryFn: async () => {
      const r = await api.get<PlanPortal>('/portal/plan', { validateStatus: (s) => s === 200 || s === 404 })
      return r.status === 404 ? null : r.data
    },
  })
}

export function useMiCuenta() {
  return useQuery({
    queryKey: ['portal', 'cuenta'],
    queryFn: async () => {
      const r = await api.get<EstadoCuenta>('/portal/estado-cuenta', { validateStatus: (s) => s === 200 || s === 404 })
      return r.status === 404 ? null : r.data
    },
  })
}

/** R3-POR-01 La línea de la familia (cuotas, preventivos y visitas): el inicio la abre en «hoy». */
export function useMiLinea() {
  return useQuery({
    queryKey: ['portal', 'linea'],
    queryFn: async () => (await api.get<LineaFamiliaRead>('/portal/linea')).data,
  })
}

export function useMisServicios(incluirPasados = false) {
  return useQuery({
    queryKey: ['portal', 'servicios', incluirPasados],
    queryFn: async () =>
      (await api.get<ServicioPortalRead[]>('/portal/servicios', { params: { incluir_pasados: incluirPasados || undefined } })).data,
  })
}

export function useDisponibilidadPortal(fecha: string, tipo: string) {
  return useQuery({
    queryKey: ['portal', 'disponibilidad', fecha, tipo],
    enabled: Boolean(fecha && tipo),
    queryFn: async () => (await api.get<CupoRead[]>('/portal/disponibilidad', { params: { fecha, tipo_codigo: tipo } })).data,
  })
}

export function useHistoriaPortal(mascotaId: string) {
  return useQuery({
    queryKey: ['portal', 'historia', mascotaId],
    queryFn: async () => (await api.get<EntradaPortal[]>(`/portal/mascotas/${mascotaId}/historia`)).data,
  })
}

export function useCarnetPortal(mascotaId: string) {
  return useQuery({
    queryKey: ['portal', 'carnet', mascotaId],
    queryFn: async () => (await api.get<Carnet>(`/portal/mascotas/${mascotaId}/carnet`)).data,
  })
}

/** 6.1 Sus contratos, sus carnets y los documentos que el equipo marcó visibles. */
export function useMisDocumentos() {
  return useQuery({
    queryKey: ['portal', 'documentos'],
    queryFn: async () => (await api.get<DocumentoRead[]>('/portal/documentos')).data,
  })
}

/** 6.1 Lo único de sus mascotas que la familia cambia: la foto. */
export function useFotoMascotaPortal(mascotaId: string) {
  const qc = useQueryClient()
  const recargar = () => qc.invalidateQueries({ queryKey: ['portal', 'familia'] })
  const url = `/portal/mascotas/${mascotaId}/foto`
  const subir = useMutation({
    mutationFn: async (foto: File) => {
      const forma = new FormData()
      forma.append('foto', foto)
      return (await api.put<MascotaRead>(url, forma)).data
    },
    onSuccess: recargar,
  })
  const quitar = useMutation({
    mutationFn: async () => (await api.delete<MascotaRead>(url)).data,
    onSuccess: recargar,
  })
  return { subir, quitar }
}

/** `esperando`: el pago con el que la familia vuelve de la pasarela. Mientras siga pendiente,
 * se vuelve a preguntar cada pocos segundos (el estado real llega por webhook). */
export function useMisPagos(esperando?: string) {
  return useQuery({
    queryKey: ['portal', 'pagos'],
    refetchInterval: (consulta) =>
      esperando && consulta.state.data?.find((p) => p.id === esperando)?.estado === 'pendiente' ? 5000 : false,
    queryFn: async () => (await api.get<PagoPortalRead[]>('/portal/pagos')).data,
  })
}

function useMutacion<T, R>(fn: (datos: T) => Promise<R>) {
  const qc = useQueryClient()
  return useMutation({ mutationFn: fn, onSuccess: () => qc.invalidateQueries({ queryKey: ['portal'] }) })
}

export function useActualizarMisDatos() {
  return useMutacion(
    async (datos: {
      email?: string
      telefono?: string
      barrio?: string
      direccion?: string
      complemento?: string
      ciudad?: string
    }) =>
      (await api.patch<FamiliaRead>('/portal/mi-familia', datos)).data,
  )
}

/** Los preventivos de la familia que esperan su visita (DEU-3): uno por visita. */
export function usePreventivosPorAgendar(activo = true) {
  return useQuery({
    queryKey: ['portal', 'preventivos'],
    enabled: activo,
    queryFn: async () => (await api.get<PreventivoPorAgendar[]>('/portal/preventivos')).data,
  })
}

/** Agenda una cita; con `preventivo_id`, la visita de ese preventivo (al completarse, lo aplica). */
export function useAgendarPortal() {
  return useMutacion(
    async ({
      preventivo_id,
      ...datos
    }: {
      mascota_id: string
      tipo_codigo: string
      inicio: string
      observaciones?: string
      preventivo_id?: string
    }) =>
      (preventivo_id
        ? await api.post<ServicioPortalRead>(`/portal/preventivos/${preventivo_id}/visita`, {
            inicio: datos.inicio,
            observaciones: datos.observaciones,
          })
        : await api.post<ServicioPortalRead>('/portal/servicios', datos)
      ).data,
  )
}

/** Unidad 8c: si puede agendar ese servicio para ese peludo y, si no, por qué (antes de la fecha). */
export function useElegibilidadPortal(mascotaId: string, tipo: string, fecha: string, activo: boolean) {
  return useQuery({
    queryKey: ['portal', 'elegibilidad', mascotaId, tipo, fecha],
    enabled: activo && Boolean(mascotaId && tipo && fecha),
    // Agendar o cambiar una cita cambia lo que queda: al volver a preguntar no se enseña lo de antes.
    gcTime: 0,
    queryFn: async () =>
      (await api.get<ElegibilidadPortal>('/portal/elegibilidad', { params: { mascota_id: mascotaId, tipo_codigo: tipo, fecha } })).data,
  })
}

/** Si su cita se puede cambiar a ese día y, si no, por qué y desde cuál sí (unidad 13). */
export function useAlReprogramarPortal(id: string, fecha: string) {
  return useQuery({
    queryKey: ['portal', 'reprogramacion', id, fecha],
    enabled: fecha >= hoyISO(),
    gcTime: 0,
    queryFn: async () => (await api.get<CambioPortal>(`/portal/servicios/${id}/reprogramacion`, { params: { fecha } })).data,
  })
}

/** «Pedir que TIMU lo revise»: la solicitud sin fecha (problema de diseño 14). */
export function useSolicitarPortal() {
  return useMutacion(
    async (datos: { mascota_id: string; tipo_codigo: string; observaciones?: string; fecha?: string }) =>
      (await api.post<ServicioPortalRead>('/portal/solicitudes', datos)).data,
  )
}

export function useReprogramarPortal() {
  return useMutacion(
    async ({ id, ...datos }: { id: string; inicio: string; motivo: string }) =>
      (await api.post<ServicioPortalRead>(`/portal/servicios/${id}/reprogramacion`, datos)).data,
  )
}

/**
 * «Confirmar cita» con la fecha que vio la familia (unidad 9b): si TIMU la movió con la página abierta,
 * la API no confirma la otra (409) y la lista se vuelve a pedir para que la vea.
 */
export function useConfirmarPortal() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, programado_para }: { id: string; programado_para: string }) =>
      (await api.post<ServicioPortalRead>(`/portal/servicios/${id}/confirmacion`, { programado_para })).data,
    onSettled: () => qc.invalidateQueries({ queryKey: ['portal'] }),
  })
}

/**
 * Cancela con el estado que vio la familia: si TIMU agendó su solicitud con el modal abierto, la API
 * no cancela la cita (409) y la lista se vuelve a pedir para que vea cómo quedó (unidad 8d-3, IF-6).
 */
export function useCancelarPortal() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, motivo, estado }: { id: string; motivo: string; estado: string }) =>
      (await api.post<ServicioPortalRead>(`/portal/servicios/${id}/cancelacion`, { motivo, estado })).data,
    onSettled: () => qc.invalidateQueries({ queryKey: ['portal'] }),
  })
}

export function useOrientacionVirtual() {
  return useMutacion(
    async (datos: { mascota_id: string; motivo: string }) =>
      (await api.post<{ id: string; estado: string }>('/portal/orientacion-virtual', datos)).data,
  )
}

export function usePagarPortal() {
  return useMutacion(async (cuotaId?: string) => (await api.post<InicioPago>('/portal/pagos', { cuota_id: cuotaId })).data)
}

export function useCarnetPdfPortal() {
  return useMutacion(
    async (mascotaId: string) => (await api.post<{ codigo: string; url: string }>(`/portal/mascotas/${mascotaId}/carnet/pdf`)).data,
  )
}

export async function urlContrato(): Promise<string> {
  return (await api.get<{ url: string }>('/portal/contrato')).data.url
}

export async function urlAdjuntoPortal(id: string): Promise<string> {
  return (await api.get<{ url: string }>(`/portal/adjuntos/${id}/url`)).data.url
}

/** 6.1 Los planes que se venden en la ciudad de la familia, para el peludo nuevo. */
export function usePlanesAlta() {
  return useQuery({
    queryKey: ['portal', 'peludos', 'planes'],
    queryFn: async () => (await api.get<PlanPublico[]>('/portal/peludos/planes')).data,
  })
}

/** El valor nuevo del contrato y lo que se paga hoy: lo calcula el backend. */
export function useCotizacionAlta(especie: string, planId: string) {
  return useQuery({
    queryKey: ['portal', 'peludos', 'cotizacion', especie, planId],
    enabled: Boolean(especie && planId),
    retry: false,
    queryFn: async () =>
      (await api.post<CotizacionAltaRead>('/portal/peludos/cotizacion', { especie, plan_id: planId })).data,
  })
}

/** Mientras un pago espera a la pasarela, se vuelve a preguntar cada pocos segundos. */
export function useAltasPeludo() {
  return useQuery({
    queryKey: ['portal', 'peludos', 'altas'],
    refetchInterval: (consulta) =>
      consulta.state.data?.some((a) => a.estado === 'pendiente_pago' && a.estado_pago === 'pendiente') ? 5000 : false,
    queryFn: async () => (await api.get<AltaPeludoRead[]>('/portal/peludos/altas')).data,
  })
}

export function useAgregarPeludo() {
  return useMutacion(async (datos: PeludoNuevoIn) => (await api.post<AltaIniciada>('/portal/peludos', datos)).data)
}
