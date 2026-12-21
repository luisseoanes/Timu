import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/api/client'
import type {
  ConexionCorreo,
  ConexionWhatsApp,
  ContratoListado,
  ConversacionRead,
  DatosTimuRead,
  EventoRead,
  Page,
  PlantillaFaltante,
  RecuentosBandeja,
  RecuentosUsuarios,
  ReporteRead,
  ServicioListado,
  TareaRead,
} from '@/types'

/** Respuesta de `GET /dashboard/indicadores` (definiciones en docs/indicadores.md). */
export interface Indicadores {
  periodo: { desde: string; hasta: string; ciudad: string | null }
  indicadores: {
    afiliaciones: number
    retiros: number
    vigentes: number
    recaudo: number
    facturado: number
    recaudo_del_facturado: number | null
    mora: { contratos_en_mora: number; saldo_vencido: number; porcentaje: number | null }
    cumplimiento_rutas: {
      paradas_planeadas: number
      paradas_completadas: number
      cumplimiento: number | null
      puntualidad: number | null
    }
    servicios_por_tipo: Record<string, number>
    reprogramados: number
    satisfaccion: { enviadas: number; respondidas: number; promedio: number | null; tasa_respuesta: number | null }
  }
}

export type ValoresIndicadores = Indicadores['indicadores']

/** Un mes de la serie: los mismos indicadores; `parcial` si el mes aún no termina. */
export interface MesEvolucion {
  periodo: Indicadores['periodo']
  indicadores: Partial<ValoresIndicadores>
  parcial: boolean
}

/** Respuesta de `GET /dashboard/evolucion`: 12 meses y el período con que se compara. */
export interface Evolucion {
  anterior: { periodo: Indicadores['periodo']; indicadores: Partial<ValoresIndicadores> }
  meses: MesEvolucion[]
}

export interface Definicion {
  codigo: string
  nombre: string
  formula: string
  unidad: string
}

export interface FiltrosIndicadores {
  desde: string
  hasta: string
  ciudad?: string
}

export function useIndicadores(filtros: FiltrosIndicadores) {
  return useQuery({
    queryKey: ['dashboard', 'indicadores', filtros],
    // Al cambiar el período, las cifras de antes siguen a la vista mientras llegan las nuevas.
    placeholderData: keepPreviousData,
    queryFn: async () => (await api.get<Indicadores>('/dashboard/indicadores', { params: filtros })).data,
  })
}

/** `codigos`: lo que dibujan las series de las cifras a la vista (`codigosDe`); la API rechaza los
 * que no son del perfil. */
export function useEvolucion(filtros: FiltrosIndicadores, codigos: string[]) {
  return useQuery({
    queryKey: ['dashboard', 'evolucion', filtros, codigos],
    placeholderData: keepPreviousData,
    queryFn: async () =>
      (
        await api.get<Evolucion>('/dashboard/evolucion', {
          params: { ...filtros, codigos },
          paramsSerializer: { indexes: null },
        })
      ).data,
  })
}

/** Con `activa` en false no se piden: el Inicio solo las enseña al abrir una serie. */
export function useDefiniciones(activa = true) {
  return useQuery({
    queryKey: ['dashboard', 'definiciones'],
    enabled: activa,
    staleTime: Infinity,
    queryFn: async () => (await api.get<Definicion[]>('/dashboard/definiciones')).data,
  })
}

/** Servicios programados de hoy en adelante, confirmados o no: lo que viene en la línea del equipo.
 * Veinte bastan para hoy y para agrupar los días siguientes; el total dice cuántos quedan fuera. */
export function useProximosServicios(desde: string, habilitado = true) {
  return useQuery({
    queryKey: ['servicios', { desde, proximos: true }],
    enabled: habilitado,
    queryFn: async () =>
      (
        await api.get<Page<ServicioListado>>('/servicios', {
          params: { abiertos: true, desde, estado: ['agendado', 'confirmado'], limit: 20, orden: 'programado_para' },
          // `estado=a&estado=b`, que es lo que lee FastAPI.
          paramsSerializer: { indexes: null },
        })
      ).data,
  })
}

/** Cuántos hay y el primero de la fila: para contar un grupo de vencidos con su ejemplo. */
export interface Grupo<T> {
  total: number
  primero: T | undefined
}

async function grupo<T>(ruta: string, params: Record<string, unknown>): Promise<Grupo<T>> {
  // Una lista va como `area=a&area=b`, que es lo que lee FastAPI (axios pondría `area[]=`).
  const { items, total } = (await api.get<Page<T>>(ruta, { params: { ...params, limit: 1 }, paramsSerializer: { indexes: null } })).data
  return { total, primero: items[0] }
}

const NADA: Grupo<never> = { total: 0, primero: undefined }

/**
 * Los preventivos por autorizar, contados con la regla de la bandeja a la que lleva «Autorizar»
 * (su ventana la fija el backend). Antes se contaban todos, sin fecha, y el Inicio decía 62 donde
 * la bandeja decía 15 (R4-CIE-02). El primero es el más antiguo, que cae siempre dentro de ella.
 */
async function preventivosPorAutorizar(): Promise<Grupo<EventoRead>> {
  const [recuentos, primero] = await Promise.all([
    api.get<RecuentosBandeja>('/preventivos/bandeja/recuentos'),
    grupo<EventoRead>('/preventivos', { pendientes_autorizacion: true }),
  ])
  const total = recuentos.data.por_autorizar
  return { total, primero: total > 0 ? primero.primero : undefined }
}

/** Qué grupos de lo vencido pide cada perfil (Sección 12): solo los que puede leer. */
export interface GruposVencidos {
  mora: boolean
  preventivos: boolean
  tareas: boolean
  /** Solo las tareas de estas áreas: en el Inicio por pestañas, las del perfil de la pestaña (12-09). */
  areas?: readonly string[]
}

/** Lo vencido de cada perfil. Cartera lista primero el contrato más atrasado; preventivos y
 * tareas, el más antiguo (las tareas ya llegan solo de su área). */
export function useVencidos(grupos: GruposVencidos = { mora: true, preventivos: true, tareas: true }) {
  return useQuery({
    queryKey: ['dashboard', 'vencidos', grupos],
    queryFn: async () => {
      const [mora, preventivos, tareas] = await Promise.all([
        grupos.mora ? grupo<ContratoListado>('/cartera/contratos', { solo_mora: true }) : NADA,
        grupos.preventivos ? preventivosPorAutorizar() : NADA,
        // Las de una conversación con el asistente no se cuentan aparte: la línea de Comercial ya
        // dice la conversación que espera a un asesor (decidido con el usuario el 2026-11-20).
        grupos.tareas
          ? grupo<TareaRead>('/tareas', {
              vencidas: true,
              orden: 'vence_el',
              excluir_origen: 'conversacion',
              ...(grupos.areas ? { area: grupos.areas } : {}),
            })
          : NADA,
      ])
      return { mora, preventivos, tareas }
    },
  })
}

/** Lo de Comercial para hoy: las conversaciones que esperan a un asesor y los contratos por
 * renovar (6.4, 6.11). */
export function useComercialHoy(habilitado: boolean) {
  return useQuery({
    queryKey: ['dashboard', 'comercial'],
    enabled: habilitado,
    queryFn: async () => {
      const [conversaciones, renovaciones] = await Promise.all([
        api.get<ConversacionRead[]>('/comercial/conversaciones', { params: { estado: 'con_asesor' } }).then((r) => r.data),
        // Por renovar ya vienen con la renovación más cercana primero: la API no admite otro orden aquí.
        grupo<ContratoListado>('/cartera/contratos', { por_renovar: true }),
      ])
      return { conversaciones, renovaciones }
    },
  })
}

/** Lo que falta configurar (el Inicio del administrador): las plantillas que citan las reglas y no
 * están aprobadas, los Datos de TIMU, los usuarios inactivos, los números de WhatsApp con su saldo
 * en 360dialog y el servidor de correo (unidad 8d-3).
 * Mismas claves que Administración. */
export function useLoQueFalta() {
  return useQuery({
    queryKey: ['dashboard', 'configuracion'],
    queryFn: async () => {
      const [plantillas, datos, usuarios, whatsapp, correo] = await Promise.all([
        api.get<PlantillaFaltante[]>('/reglas/plantillas-faltantes').then((r) => r.data),
        api.get<DatosTimuRead>('/institucional').then((r) => r.data),
        api.get<RecuentosUsuarios>('/auth/usuarios/recuentos').then((r) => r.data),
        api.get<ConexionWhatsApp>('/comunicaciones/whatsapp').then((r) => r.data),
        api.get<ConexionCorreo>('/comunicaciones/correo').then((r) => r.data),
      ])
      return { plantillas, datos, usuarios, whatsapp, correo }
    },
  })
}

/** Consulta sin firmar del médico: solo lo que la línea cuenta de ella. */
export interface Borrador {
  id: string
  fecha: string
}

/** Lo pendiente del médico: sus consultas sin firmar y sus tareas vencidas y abiertas. */
/** Las consultas sin firmar y las tareas de quien atiende. El auxiliar veterinario no tiene ni lo
 * uno ni lo otro (unidad 59): no lo pide. */
export function useMisPendientes(activo = true) {
  return useQuery({
    queryKey: ['dashboard', 'mis-pendientes'],
    enabled: activo,
    queryFn: async () => {
      const [borradores, vencidas, abiertas] = await Promise.all([
        api.get<Borrador[]>('/clinica/borradores').then((r) => r.data),
        grupo<TareaRead>('/tareas', { mias: true, vencidas: true, orden: 'vence_el' }),
        api
          .get<Page<TareaRead>>('/tareas', { params: { mias: true, estado: 'abierta', limit: 5, orden: 'vence_el' } })
          .then((r) => r.data),
      ])
      return { borradores, vencidas, abiertas }
    },
  })
}

// --- Reportes programados (Sección 8): los programa Gerencia ---------------------------------

export function useReportes() {
  return useQuery({
    queryKey: ['reportes'],
    queryFn: async () => (await api.get<ReporteRead[]>('/dashboard/reportes')).data,
  })
}

export function useGuardarReporte() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, ...datos }: { id?: string; nombre: string; periodicidad: string; destinatarios: string[]; indicadores: string[]; ciudad?: string; activo: boolean }) =>
      (id ? await api.put<ReporteRead>(`/dashboard/reportes/${id}`, datos) : await api.post<ReporteRead>('/dashboard/reportes', datos)).data,
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['reportes'] }),
  })
}
